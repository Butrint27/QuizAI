import json
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,login,get
s=state();out=ROOT/'docs/verification/v2-phase7'
with sync_playwright() as p:
 b=p.chromium.launch();c=b.new_context();t=c.new_page();login(t,s['teachers']['history']);monitor=get(t,'/sessions/'+s['retake_session_id']+'/monitor');assert monitor['status']=='closed' and monitor['submitted_count']==1
 c=b.new_context();student=c.new_page();login(student,s['students']['first']);student.goto('http://localhost:5173/attempts/'+s['retake_attempt_id']+'/results');student.get_by_role('heading',name='Your assessment grade',exact=True).wait_for();result=get(student,'/attempts/'+s['retake_attempt_id']+'/result');assert result['grade']['correct_count']==1 and result['grade']['unanswered_count']==2 and result['grade']['earned_points']=='1.00';report=get(student,'/student/grades');assert report['courses'][0]['earned_points']=='2.50' and report['courses'][0]['excluded_practice']==1
 c=b.new_context();second=c.new_page();login(second,s['students']['second']);items=get(second,'/student/sessions');missing=next(x for x in items if x['id']==s['retake_session_id']);assert missing['group']=='missing' and missing['grade'] is None and missing['attempt_id'] is None;b.close()
checks={k:'PASS' for k in ['natural_deadline_closes_without_extra_terminal','saved_answers_auto_scored_on_expiry','never_started_missing_without_zero','practice_retake_excluded_from_course_totals','original_corrected_grade_preserved']};(out/'expiry-results.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks))
