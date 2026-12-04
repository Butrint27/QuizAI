import json
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,save,login,get
s=state();OUT=ROOT/'docs/verification/v2-phase4';OUT.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch();hc=b.new_context();mc=b.new_context();page=hc.new_page();other=mc.new_page();login(page,s['teachers']['history']);login(other,s['teachers']['mathematics'])
    page.goto('http://localhost:5173/subjects/'+s['history_assignment_id']+'/curriculum')
    if not s.get('chapter_id'):
        page.get_by_role('button',name='Add chapter',exact=True).click();d=page.get_by_role('dialog',name='Add chapter');d.get_by_label('Title',exact=True).fill('World War II');d.get_by_label('Covered in class',exact=True).check()
        with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/chapters')) as r:d.get_by_role('button',name='Save curriculum',exact=True).click()
        assert r.value.status==201;s['chapter_id']=r.value.json()['id'];save(s)
    if not s.get('topic_id'):
        page.get_by_role('button',name='Add topic',exact=True).click();d=page.get_by_role('dialog',name='Add learning topic');d.get_by_label('Title',exact=True).fill('Causes and major events');d.get_by_label('Covered in class',exact=True).check()
        with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/topics')) as r:d.get_by_role('button',name='Save curriculum',exact=True).click()
        assert r.value.status==201;s['topic_id']=r.value.json()['id'];save(s)
    page.get_by_role('button',name='Edit topic',exact=True).click();d=page.get_by_role('dialog',name='Edit learning topic');d.get_by_label('Title',exact=True).fill('Major events and consequences');d.get_by_role('button',name='Save curriculum',exact=True).click();d.wait_for(state='hidden');page.get_by_text('Major events and consequences',exact=False).wait_for()
    page.get_by_role('button',name='Archive topic',exact=True).click();page.get_by_role('button',name='Confirm archive topic',exact=True).click();page.get_by_role('button',name='Restore topic',exact=True).wait_for();page.get_by_role('button',name='Restore topic',exact=True).click();page.get_by_role('button',name='Confirm restore topic',exact=True).click();page.get_by_role('button',name='Archive topic',exact=True).wait_for()
    data=get(page,'/curriculum/'+s['history_assignment_id']);assert data['chapters'][0]['covered'] and data['chapters'][0]['topics'][0]['is_active'];get(other,'/curriculum/'+s['history_assignment_id'],404)
    page.screenshot(path=str(OUT/'covered-curriculum.png'),full_page=True);b.close()
checks={'covered_chapter_and_topic_frontend_crud':'PASS','archive_and_restore_preserves_curriculum':'PASS','other_teacher_cannot_manage_history_curriculum':'PASS'}
(OUT/'results.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks))
