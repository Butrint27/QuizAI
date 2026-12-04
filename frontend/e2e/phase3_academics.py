import secrets,json
from pathlib import Path
from playwright.sync_api import sync_playwright
from helpers import ROOT,BASE,state,save,login,get,post,headers,form
s=state();OUT=ROOT/'docs/verification/v2-phase3';OUT.mkdir(parents=True,exist_ok=True);checks={};network=[]
with sync_playwright() as p:
    b=p.chromium.launch();hc=b.new_context();mc=b.new_context();history=hc.new_page();math=mc.new_page();login(history,s['teachers']['history']);login(math,s['teachers']['mathematics'])
    for name,page in [('history',history),('math',math)]:page.on('response',lambda r,name=name:network.append({'actor':name,'path':r.url.split('/api/v1')[-1],'status':r.status}) if '/api/v1/' in r.url else None)
    if not s.get('year_id'):
        history.goto('http://localhost:5173/settings/academics');history.get_by_role('button',name='Create academic year',exact=True).click()
        y=form(history,'Create academic year',{'Academic year name':'QuizAI V2 Dev '+s['run']+' 2026–2027','Start date':'2026-08-01','End date':'2027-07-31'},'/academics/years');s['year_id']=y['id'];save(s)
    catalog=get(history,'/academics/catalog');s['semester_id']=next(t['id'] for t in catalog['semesters'] if t['academic_year_id']==s['year_id'] and t['number']==1);save(s)
    for name in ['A1','A2']:
        if not s.get(name+'_id'):
            history.goto('http://localhost:5173/classrooms');history.get_by_role('button',name='Create classroom',exact=True).click();room=form(history,'Create classroom',{'Classroom name':name,'Grade level':'10','Academic year':s['year_id']},'/academics/classrooms');s[name+'_id']=room['id'];save(s)
    for key,title,page in [('history','History',history),('mathematics','Mathematics',math)]:
        if not s.get(key+'_subject_id'):
            page.goto('http://localhost:5173/settings/academics');page.get_by_role('button',name='Create subject',exact=True).click();row=form(page,'Create subject',{'Subject name':title},'/academics/subjects');s[key+'_subject_id']=row['id'];save(s)
        if not s.get(key+'_assignment_id'):
            page.goto('http://localhost:5173/subjects');page.get_by_role('button',name='Request teaching assignment',exact=True).click();row=form(page,'Request teaching assignment',{'Classroom':s['A1_id'],'Subject':s[key+'_subject_id'],'Semester':s['semester_id']},'/academics/assignments');s[key+'_assignment_id']=row['id'];save(s)
    history.goto('http://localhost:5173/classrooms/'+s['A1_id'])
    if not s.get('math_approved'):
        history.get_by_role('button',name='Approve teaching request',exact=True).click();s['math_approved']=True;save(s)
    catalogue=get(history,'/academics/catalog');assert len([c for c in catalogue['classrooms'] if c['name']=='A1' and c['academic_year_id']==s['year_id']])==1
    assignments=[a for a in catalogue['assignments'] if a['classroom_id']==s['A1_id'] and a['status']=='approved'];assert len(assignments)==2
    checks['one_shared_A1_two_approved_subject_teachers']='PASS';history.screenshot(path=str(OUT/'shared-classroom.png'),full_page=True)
    if not s.get('students'):
        s['students']={name:{'first_name':'QuizAI V2 Student','last_name':name+' '+s['run'],'email':f'quizai.v2.student.{name}.{s["run"]}@example.com','password':secrets.token_urlsafe(24)+'A7!','classroom_id':s['A2_id'] if name=='a2' else s['A1_id']} for name in ['first','second','a2','pending']};save(s)
    for name,who in s['students'].items():
        context=b.new_context();page=context.new_page()
        if not who.get('registered'):
            page.goto('http://localhost:5173/register/student')
            for label,key in [('First name','first_name'),('Last name','last_name'),('Email','email'),('Password','password')]:page.get_by_label(label,exact=True).fill(who[key])
            page.get_by_label('Confirm password',exact=True).fill(who['password']);page.get_by_label('Classroom',exact=True).select_option(who['classroom_id']);page.get_by_role('button',name='Create account',exact=True).click();page.get_by_text('Account created. Your classroom enrollment is pending approval.',exact=True).wait_for();who['registered']=True;save(s)
        login(page,who);me=get(page,'/auth/me');who['id']=me['id'];save(s)
        if name!='pending' and not who.get('approved'):
            history.goto('http://localhost:5173/students?classroom='+who['classroom_id']);row=history.locator('tbody tr').filter(has_text=who['email']);row.get_by_role('button',name='Approve',exact=True).wait_for(timeout=15000);row.get_by_role('button',name='Approve',exact=True).click();who['approved']=True;save(s)
        if who.get('approved') and name!='a2':
            page.get_by_text('Mathematics ·',exact=False).wait_for(timeout=15000)
            data=get(page,'/student/workspace');assert data['classroom_count']==1 and data['subject_count']==2
        if name=='pending':
            data=get(page,'/student/workspace');assert not data['subjects'] and data['memberships'][0]['status']=='pending'
            pending=data['memberships'][0]['id'];post(math,mc,'/academics/enrollments/'+pending+'/decision',{'approve':True},404)
            page.screenshot(path=str(OUT/'pending-enrollment.png'),full_page=True)
        context.close()
    checks['student_website_registration_and_owner_approvals']='PASS';checks['one_classroom_inherits_two_subjects']='PASS';checks['non_owner_cannot_approve_pending_student']='PASS'
    b.close()
(OUT/'results.json').write_text(json.dumps({'checks':checks,'network':network},indent=2)+'\n');print(json.dumps(checks))
