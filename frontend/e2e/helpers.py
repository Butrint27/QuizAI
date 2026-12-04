import json,sys
from pathlib import Path
from playwright.sync_api import Error as BrowserError
ROOT=Path(__file__).resolve().parents[2]
STATE=ROOT/'backend/.env.v2-verification'
BASE='http://localhost:8000/api/v1'


def safe_error(kind,error,traceback):
    if isinstance(error,BrowserError):
        import traceback as traces
        frames=traces.extract_tb(traceback);own=[f for f in frames if '/frontend/e2e/' in f.filename]
        sys.stderr.write('Browser verification failed at '+str([(Path(f.filename).name,f.lineno) for f in own])+': '+str(error).splitlines()[0]+'; cookie/form diagnostics withheld.\n')
    else:sys.__excepthook__(kind,error,traceback)


sys.excepthook=safe_error


def state():return json.loads(STATE.read_text())
def save(data):STATE.write_text(json.dumps(data,indent=2));STATE.chmod(0o600)
def headers(context):return {'Origin':'http://localhost:5173','X-CSRF-Token':next(c['value'] for c in context.cookies() if c['name']=='quizai_csrf')}
def get(page,path,status=200):
    response=page.request.get(BASE+path);assert response.status==status,(path,response.status);return response.json()
def post(page,context,path,body=None,status=200):
    response=page.request.post(BASE+path,headers=headers(context),**({'data':body} if body is not None else {}));assert response.status==status,(path,response.status);return response.json()
def login(page,who):
    page.goto('http://localhost:5173/login');page.get_by_label('Email',exact=True).fill(who['email']);page.get_by_label('Password',exact=True).fill(who['password']);page.get_by_role('button',name='Sign in',exact=True).click();page.wait_for_url('**/dashboard');page.get_by_role('heading',name='My classroom' if 'classroom_id' in who else 'Get your classroom ready',exact=True).wait_for()
def form(page,title,values,path,method='POST'):
    dialog=page.get_by_role('dialog',name=title)
    for label,value in values.items():
        field=dialog.get_by_label(label,exact=True)
        if field.evaluate('el=>el.tagName')=='SELECT':field.select_option(str(value))
        else:field.fill(str(value))
    with page.expect_response(lambda r:r.url.endswith('/api/v1'+path) and r.request.method==method) as saved:dialog.get_by_role('button',name='Save',exact=True).click()
    assert saved.value.status in (200,201),(path,saved.value.status)
    dialog.wait_for(state='hidden');return saved.value.json()
