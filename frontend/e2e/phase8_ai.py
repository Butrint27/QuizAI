import json,time
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,save,login,get
s=state();out=ROOT/'docs/verification/v2-phase8';out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch();c=b.new_context();page=c.new_page();login(page,s['teachers']['history']);page.on('dialog',lambda d:d.accept())
 if not s.get('ai_quiz_id'):
  page.goto('http://localhost:5173/quizzes/'+s['quiz_id']);page.get_by_role('button',name='Duplicate as draft',exact=True).click();page.wait_for_url(lambda u:'/quizzes/' in u and not u.endswith(s['quiz_id']));s['ai_quiz_id']=page.url.rsplit('/',1)[-1];save(s)
 else:page.goto('http://localhost:5173/quizzes/'+s['ai_quiz_id'])
 detail=get(page,'/quizzes/'+s['ai_quiz_id'])
 if not s.get('ai_started'):
  for q in detail['questions']:
   with page.expect_response(lambda r:r.request.method=='DELETE' and '/questions/' in r.url) as deleted:page.get_by_role('button',name='Remove question',exact=True).first.click()
   assert deleted.value.status==204;page.wait_for_timeout(150)
  page.get_by_role('button',name='Edit configuration',exact=True).click();d=page.get_by_role('dialog',name='Edit assessment configuration');d.get_by_label('Number of questions',exact=True).fill('1');d.get_by_role('button',name='Save',exact=True).click();d.wait_for(state='hidden');page.get_by_role('button',name='Generate remaining questions',exact=True).click();s['ai_started']=True;save(s)
 if not get(page,'/quizzes/'+s['ai_quiz_id']+'/generation'):
  with page.expect_response(lambda r:r.url.endswith('/generation') and r.request.method=='POST') as queued:page.get_by_role('button',name='Generate remaining questions',exact=True).click()
  assert queued.value.status==202
 started=time.monotonic();observed=[]
 while time.monotonic()-started<240:
  jobs=get(page,'/quizzes/'+s['ai_quiz_id']+'/generation');job=jobs[0];observed.append(job['status'])
  if job['status'] in ['completed','failed','cancelled']:break
  page.wait_for_timeout(1000)
 detail=get(page,'/quizzes/'+s['ai_quiz_id']);record={'job':job,'observed_states':list(dict.fromkeys(observed)),'elapsed_seconds':round(time.monotonic()-started,2),'question':detail['questions'][0] if detail['questions'] else None};(out/'live-generation.json').write_text(json.dumps(record,indent=2)+'\n');page.screenshot(path=str(out/'live-generation.png'),full_page=True);assert job['status']=='completed',(job['status'],job['failure_code']);assert len(detail['questions'])==1 and not detail['questions'][0]['approved'];b.close();print('PASS: real installed Ollama model generated one persisted unapproved English question for teacher review.')
