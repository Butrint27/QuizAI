"""Website registration/login with real PostgreSQL, safe private fixture state."""
import json,secrets,sys
from pathlib import Path
from playwright.sync_api import sync_playwright,Error as BrowserError
from dotenv import dotenv_values
ROOT=Path(__file__).resolve().parents[2]
STATE=ROOT/'backend/.env.v2-verification';OUT=ROOT/'docs/verification/v2-phase2';OUT.mkdir(parents=True,exist_ok=True)
if STATE.exists():state=json.loads(STATE.read_text())
else:
    run=secrets.token_hex(4);state={'run':run,'teachers':{name:{'first_name':'QuizAI V2 Dev','last_name':name+' '+run,'email':f'quizai.v2.{name}.{run}@example.com','password':secrets.token_urlsafe(24)+'A7!'} for name in ['history','mathematics']}}
    STATE.write_text(json.dumps(state));STATE.chmod(0o600)
code=dotenv_values(ROOT/'backend/.env')['SCHOOL_ACCESS_CODE']
checks={}
try:
 with sync_playwright() as p:
    b=p.chromium.launch()
    for key,teacher in state['teachers'].items():
        context=b.new_context();page=context.new_page()
        if not teacher.get('registered'):
            page.goto('http://localhost:5173/register/teacher')
            for label,field in [('First name','first_name'),('Last name','last_name'),('Email','email'),('Password','password')]:page.get_by_label(label,exact=True).fill(teacher[field])
            page.get_by_label('Confirm password',exact=True).fill(teacher['password']);page.get_by_label('School access code',exact=True).fill(code)
            page.get_by_role('button',name='Create account',exact=True).click();page.get_by_text('Teacher account created.',exact=True).wait_for()
            teacher['registered']=True;STATE.write_text(json.dumps(state));STATE.chmod(0o600)
        page.goto('http://localhost:5173/login');page.get_by_label('Email',exact=True).fill(teacher['email']);page.get_by_label('Password',exact=True).fill(teacher['password']);page.get_by_role('button',name='Sign in',exact=True).click();page.wait_for_url('**/dashboard')
        me=page.request.get('http://localhost:8000/api/v1/auth/me');assert me.status==200 and me.json()['role']=='teacher';assert not {'password','password_hash','school_access_code'} & me.json().keys()
        teacher['id']=me.json()['id'];STATE.write_text(json.dumps(state));STATE.chmod(0o600)
        page.screenshot(path=str(OUT/(key+'-registered.png')),full_page=True)
        page.get_by_role('button',name='Sign out',exact=True).click();page.wait_for_url('**/login');assert page.request.get('http://localhost:8000/api/v1/auth/me').status==401
        checks[key+'_website_registration_login_logout']='PASS';context.close()
    b.close()
 (OUT/'results.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks))
except BrowserError:raise RuntimeError('Authentication browser check failed; credential-bearing diagnostics withheld.') from None
