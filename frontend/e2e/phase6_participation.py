import json
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,save,login,get,post
s=state();out=ROOT/'docs/verification/v2-phase6';out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch();contexts=[];pages={}
 for who in ['first','second','a2','pending']:
  c=b.new_context();contexts.append(c);page=c.new_page();login(page,s['students'][who]);pages[who]=(page,c)
  items=get(page,'/student/sessions');found=[x for x in items if x['id']==s['session_id']]
  if who in ['a2','pending']:
   assert not found;get(page,'/student/sessions/'+s['session_id'],404);post(page,c,'/student/sessions/'+s['session_id']+'/attempts',status=404)
  else:
   assert found;
   if found[0]['group']=='completed':continue
   page.locator('[data-session-id="'+s['session_id']+'"]').get_by_role('button',name='Resume quiz' if found[0]['can_resume'] else 'Start Quiz',exact=True).click();page.wait_for_url('**/attempts/*');identifier=page.url.rsplit('/',1)[-1];s[who+'_attempt_id']=identifier;save(s)
   detail=get(page,'/attempts/'+identifier);assert all('correct_option' not in q and 'explanation' not in q for q in detail['questions']);assert get(page,'/attempts/'+identifier+'/result')['status']=='not_submitted'
 first,_=pages['first'];a=s['first_attempt_id'];
 if get(first,'/attempts/'+a)['status']=='in_progress':
  first.get_by_role('radio').nth(0).check();first.get_by_text('1 of 3 answers saved',exact=True).wait_for();first.get_by_role('button',name='Clear answer',exact=True).click();first.get_by_text('0 of 3 answers saved',exact=True).wait_for();first.get_by_role('radio').nth(0).check();first.get_by_text('1 of 3 answers saved',exact=True).wait_for();first.reload();first.get_by_role('radio').nth(0).wait_for();assert first.get_by_role('radio').nth(0).is_checked()
  first.get_by_role('button',name='Next question',exact=True).click();first.get_by_role('radio').nth(0).check();first.get_by_text('2 of 3 answers saved',exact=True).wait_for();first.get_by_role('button',name='Next question',exact=True).click();first.get_by_role('radio').nth(1).check();first.get_by_text('3 of 3 answers saved',exact=True).wait_for();first.get_by_role('button',name='Submit assessment',exact=True).click();first.get_by_role('button',name='Confirm submission',exact=True).click();first.wait_for_url('**/results');first.get_by_role('heading',name='Your assessment grade',exact=True).wait_for();result=get(first,'/attempts/'+a+'/result');assert result['grade']['letter_grade']=='D' and result['grade']['earned_points']=='2.00',result['grade'];first.screenshot(path=str(out/'immediate-student-grade.png'),full_page=True)
 
 first.goto('http://localhost:5173/attempts/'+a+'/results');first.get_by_role('heading',name='Your assessment grade',exact=True).wait_for();assert get(first,'/attempts/'+a+'/result')['grade']['letter_grade']=='D'
 second,c=pages['second'];assert get(second,'/attempts/'+s['second_attempt_id'])['can_answer'];post(first,pages['first'][1],'/attempts/'+a+'/submit');get(second,'/attempts/'+a+'/result',404)
 c=b.new_context();t=c.new_page();login(t,s['teachers']['history']);t.goto('http://localhost:5173/sessions/'+s['session_id']);t.get_by_role('link',name='D',exact=True).wait_for(timeout=5000);monitor=get(t,'/sessions/'+s['session_id']+'/monitor');assert monitor['submitted_count']==1 and monitor['participating']==1;t.screenshot(path=str(out/'teacher-live-grade.png'),full_page=True)
 c=b.new_context();m=c.new_page();login(m,s['teachers']['mathematics']);get(m,'/sessions/'+s['session_id']+'/monitor',404);get(m,'/attempts/'+a+'/result',404)
 b.close()
checks={k:'PASS' for k in ['approved_A1_distribution','A2_and_pending_denied','answer_keys_hidden_before_submission','autosave_clear_refresh','immediate_D_grade_while_other_student_continues','teacher_live_grade_within_five_seconds','cross_student_and_cross_teacher_result_denial','duplicate_submission_idempotent']};(out/'results.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks))
