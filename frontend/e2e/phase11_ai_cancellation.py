import json,time
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,login,get
s=state();out=ROOT/'docs/verification/v2-phase11'
with sync_playwright() as p:
 b=p.chromium.launch();c=b.new_context();page=c.new_page();login(page,s['teachers']['history']);page.on('dialog',lambda d:d.accept());page.goto('http://localhost:5173/quizzes/'+s['ai_quiz_id']);before=get(page,'/quizzes/'+s['ai_quiz_id'])['questions'][0]
 with page.expect_response(lambda r:r.url.endswith('/generation') and r.request.method=='POST') as queued:page.get_by_role('button',name='Regenerate question',exact=True).click()
 assert queued.value.status==202;identifier=queued.value.json()['id'];started=time.monotonic()
 while time.monotonic()-started<20:
  initial=get(page,'/quizzes/'+s['ai_quiz_id']+'/generation')[0]
  if initial['status'] in ['loading','generating'] and initial['attempts']==1:break
  page.wait_for_timeout(100)
 assert initial['attempts']==1
 with page.expect_response(lambda r:r.url.endswith('/cancel') and r.request.method=='POST') as cancelled_response:page.get_by_role('button',name='Cancel generation',exact=True).click()
 cancelled=cancelled_response.value.json();assert cancelled['status']=='cancelled';assert get(page,'/quizzes/'+s['ai_quiz_id'])['questions'][0]==before
 with page.expect_response(lambda r:r.url.endswith('/retry') and r.request.method=='POST') as retried_response:page.get_by_role('button',name='Retry saved generation job',exact=True).click()
 retried=retried_response.value.json();assert retried['status']=='queued';started=time.monotonic();observed=[]
 while time.monotonic()-started<240:
  job=get(page,'/quizzes/'+s['ai_quiz_id']+'/generation')[0];observed.append({'status':job['status'],'attempts':job['attempts']})
  if job['status'] in ['completed','failed']:break
  page.wait_for_timeout(1000)
 record={'cancelled_run':cancelled,'retry_acknowledgement':retried,'final_job':job,'observed_states':[dict(t) for t in dict.fromkeys(tuple(r.items()) for r in observed)],'elapsed_seconds':round(time.monotonic()-started,2),'original_question_preserved_until_retry':'PASS'};(out/'ai-cancellation-regression.json').write_text(json.dumps(record,indent=2)+'\n');assert job['status']=='completed' and job['attempts']==2,(job['status'],job['attempts'],job['failure_code']);after=get(page,'/quizzes/'+s['ai_quiz_id'])['questions'][0];assert not after['approved'];b.close();print('PASS: cancelled run preserved content; fast retry claimed run 2 and completed with unapproved output.')
