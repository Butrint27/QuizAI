import json
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,save,login,get
s=state();out=ROOT/'docs/verification/v2-phase8'
with sync_playwright() as p:
 b=p.chromium.launch();c=b.new_context();page=c.new_page();login(page,s['teachers']['history']);page.on('dialog',lambda d:d.accept());page.goto('http://localhost:5173/quizzes/'+s['ai_quiz_id']);original=get(page,'/quizzes/'+s['ai_quiz_id'])['questions'][0]
 with page.expect_response(lambda r:r.url.endswith('/generation') and r.request.method=='POST') as queued:page.get_by_role('button',name='Regenerate question',exact=True).click()
 assert queued.value.status==202;s['failed_job_id']=queued.value.json()['id'];save(s);page.get_by_text('Ollama is not reachable.',exact=False).wait_for(timeout=15000);jobs=get(page,'/quizzes/'+s['ai_quiz_id']+'/generation');assert jobs[0]['status']=='failed' and jobs[0]['failure_code']=='ollama_unreachable';assert get(page,'/quizzes/'+s['ai_quiz_id'])['questions'][0]==original;page.get_by_role('button',name='Retry saved generation job',exact=True).wait_for();page.screenshot(path=str(out/'recoverable-failure.png'),full_page=True);b.close()
(out/'failure-results.json').write_text(json.dumps({'controlled_dependency':'real HTTP connection to unused local port; temporary process environment only','durable_failed_state':'PASS','existing_question_unchanged':'PASS','retry_and_manual_controls_visible':'PASS'},indent=2)+'\n');print('PASS: durable recoverable unreachable-Ollama failure; existing question preserved.')
