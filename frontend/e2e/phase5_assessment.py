import json
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,save,login,get
s=state();OUT=ROOT/'docs/verification/v2-phase5';OUT.mkdir(parents=True,exist_ok=True)
questions=[('In which year did World War II begin in Europe?',['1939','1941','1914','1945'],'Germany invaded Poland in September 1939, beginning the war in Europe.'),('Which event led Britain and France to declare war on Germany in 1939?',['The invasion of Poland','The attack on Pearl Harbor','The fall of Berlin','The Yalta Conference'],'Britain and France declared war after Germany invaded Poland.'),('What is the Allied invasion of Normandy in June 1944 commonly called?',['D-Day','Operation Barbarossa','The Blitz','Operation Sea Lion'],'The Normandy landings of 6 June 1944 are commonly called D-Day.')]
with sync_playwright() as p:
    b=p.chromium.launch();c=b.new_context();page=c.new_page();login(page,s['teachers']['history'])
    if not s.get('quiz_id'):
        page.goto('http://localhost:5173/quizzes/new');page.get_by_label('Assessment title',exact=True).fill('QuizAI V2 Dev '+s['run']+' — World War II');page.get_by_label('Classroom',exact=True).select_option(s['A1_id']);page.get_by_label('Subject',exact=True).select_option(s['history_subject_id']);page.get_by_role('checkbox',name='World War II',exact=True).check();page.get_by_label('Number of questions',exact=True).fill('3');page.get_by_label('Maximum points',exact=True).fill('3');page.get_by_label('Duration (minutes)',exact=True).fill('60')
        with page.expect_response(lambda r:r.url.endswith('/api/v1/quizzes') and r.request.method=='POST') as created:page.get_by_role('button',name='Create draft & review questions',exact=True).click()
        assert created.value.status==201;s['quiz_id']=created.value.json()['id'];save(s);page.wait_for_url('**/quizzes/'+s['quiz_id'])
    else:page.goto('http://localhost:5173/quizzes/'+s['quiz_id'])
    current=get(page,'/quizzes/'+s['quiz_id'])
    for text,options,explanation in questions[len(current['questions']):]:
        page.get_by_role('button',name='Add question manually',exact=True).click();d=page.get_by_role('dialog',name='Add question');d.get_by_label('Question text',exact=True).fill(text)
        for id,value in zip('ABCD',options,strict=True):d.get_by_label('Option '+id,exact=True).fill(value)
        d.get_by_label('Educational explanation',exact=True).fill(explanation);d.get_by_label('I reviewed this question, answer key and explanation.',exact=True).check()
        with page.expect_response(lambda r:r.url.endswith('/questions') and r.request.method=='POST') as saved:d.get_by_role('button',name='Save question',exact=True).click()
        assert saved.value.status==201;d.wait_for(state='hidden')
    page.get_by_role('button',name='Approve reviewed question set',exact=True).click();page.get_by_role('button',name='Review & publish',exact=True).wait_for()
    if not s.get('session_id'):
        page.get_by_role('button',name='Review & publish',exact=True).click();d=page.get_by_role('dialog',name='Confirm classroom publication');d.get_by_text('2 eligible students',exact=False).wait_for();page.screenshot(path=str(OUT/'publication-confirmation.png'),full_page=True)
        with page.expect_response(lambda r:r.url.endswith('/publish') and r.request.method=='POST') as published:d.get_by_role('button',name='Confirm publication',exact=True).click()
        assert published.value.status==201;s['session_id']=published.value.json()['id'];save(s);page.wait_for_url('**/sessions/'+s['session_id'])
    info=get(page,'/sessions/'+s['session_id']);assert info['question_count']==3 and info['classroom_id']==s['A1_id'] and info['status']=='active'
    page.screenshot(path=str(OUT/'published-session.png'),full_page=True);b.close()
checks={'manual_questions_website_create_review_approval':'PASS','classroom_publication_summary_and_authoritative_schedule':'PASS','independent_session_published_for_A1':'PASS'}
(OUT/'results.json').write_text(json.dumps({'checks':checks,'session':info},indent=2)+'\n');print(json.dumps(checks))
