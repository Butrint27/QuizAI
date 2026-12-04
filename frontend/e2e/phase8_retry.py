import json,time
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,login,get
s=state();out=ROOT/'docs/verification/v2-phase8'
with sync_playwright() as p:
 b=p.chromium.launch();c=b.new_context();page=c.new_page();login(page,s['teachers']['history']);page.goto('http://localhost:5173/quizzes/'+s['ai_quiz_id']);page.get_by_role('button',name='Retry saved generation job',exact=True).click();page.get_by_role('button',name='Cancel generation',exact=True).click();page.get_by_text('cancelled',exact=True).wait_for(timeout=10000);cancelled=get(page,'/quizzes/'+s['ai_quiz_id']+'/generation')[0];assert cancelled['status']=='cancelled';page.get_by_role('button',name='Retry saved generation job',exact=True).click();started=time.monotonic()
 while time.monotonic()-started<220:
  job=get(page,'/quizzes/'+s['ai_quiz_id']+'/generation')[0]
  if job['status'] in ['completed','failed'] and job['attempts']>cancelled['attempts']:break
  page.wait_for_timeout(1000)
 (out/'retry-results.json').write_text(json.dumps({'cancel_state':cancelled,'retry_state':job,'elapsed_seconds':round(time.monotonic()-started,2)},indent=2)+'\n');assert job['status']=='completed',(job['status'],job['failure_code']);b.close();print('PASS: actual cancellation and bounded retry completed using restored installed model.')
