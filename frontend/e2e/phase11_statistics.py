import json,sys
from uuid import UUID
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,login,get
sys.path.insert(0,str(ROOT/'backend'))
from sqlalchemy import text
from app.db.session import transaction
s=state();out=ROOT/'docs/verification/v2-phase11';checks={}
with sync_playwright() as p:
 b=p.chromium.launch()
 for role,who in [('teacher',s['teachers']['history']),('student',s['students']['first'])]:
  c=b.new_context();page=c.new_page();login(page,who)
  with transaction() as db:
   if role=='teacher':
    expected={'classroom_count':db.scalar(text("SELECT count(DISTINCT classroom_id) FROM teaching_assignments WHERE teacher_id=:id AND status='approved' AND is_active"),{'id':UUID(who['id'])}),'student_count':db.scalar(text("SELECT count(DISTINCT e.student_id) FROM enrollments e JOIN teaching_assignments t ON t.classroom_id=e.classroom_id WHERE t.teacher_id=:id AND t.status='approved' AND t.is_active AND e.status='approved'"),{'id':UUID(who['id'])}),'pending_enrollments':db.scalar(text("SELECT count(*) FROM enrollments e JOIN classrooms c ON c.id=e.classroom_id WHERE c.owner_id=:id AND e.status='pending'"),{'id':UUID(who['id'])}),'active_count':db.scalar(text("SELECT count(*) FROM quiz_sessions s JOIN quizzes q ON q.id=s.quiz_id JOIN teaching_assignments t ON t.id=q.assignment_id WHERE t.teacher_id=:id AND s.status='scheduled' AND s.opens_at<=now() AND s.closes_at>now()"),{'id':UUID(who['id'])})};actual=get(page,'/teacher/dashboard');labels={'classroom_count':'Classrooms','student_count':'Students','pending_enrollments':'Pending requests','active_count':'Active assessments'}
   else:
    expected={'classroom_count':db.scalar(text("SELECT count(DISTINCT classroom_id) FROM enrollments WHERE student_id=:id AND status='approved'"),{'id':UUID(who['id'])}),'subject_count':db.scalar(text("SELECT count(DISTINCT t.subject_id) FROM teaching_assignments t JOIN enrollments e ON e.classroom_id=t.classroom_id JOIN subjects u ON u.id=t.subject_id JOIN classrooms c ON c.id=t.classroom_id JOIN academic_years y ON y.id=t.academic_year_id JOIN semesters m ON m.id=t.semester_id WHERE e.student_id=:id AND e.status='approved' AND t.status='approved' AND t.is_active AND u.is_active AND c.is_active AND y.is_active AND m.is_active"),{'id':UUID(who['id'])})};actual=get(page,'/student/workspace');labels={'classroom_count':'Classrooms','subject_count':'Assigned subjects'}
  for key,value in expected.items():
   assert actual[key]==value,(role,key,value,actual[key]);card=page.locator('.panel').filter(has=page.get_by_role('heading',name=labels[key],exact=True));assert card.locator('strong').inner_text()==str(value);checks[role+'_'+key]={'status':'PASS','database_and_display_value':value}
  c.close()
 b.close()
(out/'dashboard-statistics.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks))
