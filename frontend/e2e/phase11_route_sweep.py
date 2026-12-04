import json
from playwright.sync_api import sync_playwright
from helpers import ROOT,state,login
s=state();out=ROOT/'docs/verification/v2-phase11';rows=[];errors=[];failures=[]
with sync_playwright() as p:
 b=p.chromium.launch()
 for role,who,paths in [('teacher',s['teachers']['history'],['/dashboard','/classrooms','/classrooms/'+s['A1_id'],'/students','/subjects','/subjects/'+s['history_assignment_id']+'/curriculum','/quizzes','/quizzes/new','/quizzes/'+s['quiz_id'],'/sessions/'+s['session_id'],'/gradebook','/settings','/settings/academics','/settings/grading']),('student',s['students']['first'],['/dashboard','/subjects','/quizzes','/grades','/profile','/attempts/'+s['first_attempt_id']+'/results'])]:
  c=b.new_context();page=c.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda r:failures.append({'path':r.url.split('/api/v1')[-1],'status':r.status}) if '/api/v1/' in r.url and r.status>=500 else None);login(page,who)
  for width in [1366,768,390,320]:
   page.set_viewport_size({'width':width,'height':900})
   for path in paths:
    page.goto('http://localhost:5173'+path);page.locator('main h1').wait_for();page.wait_for_timeout(200);page.get_by_text('Loading…',exact=True).wait_for(state='hidden');measure=page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth,environment:[...document.querySelectorAll("aside a")].some(e=>/environment/i.test(e.textContent)),alerts:[...document.querySelectorAll("[role=alert]")].map(e=>e.textContent)})');assert measure['scroll']<=measure['width']+1,(role,width,path,measure);assert not measure['environment'] and not measure['alerts'],(role,path,measure['alerts']);rows.append({'role':role,'width':width,'route':path,'status':'PASS'})
   if width==390:
    page.goto('http://localhost:5173/dashboard');page.get_by_role('button',name='Menu',exact=True).click();page.get_by_role('button',name='Close navigation',exact=True).wait_for();page.get_by_role('button',name='Close navigation',exact=True).click();assert not page.locator('aside').is_visible();page.screenshot(path=str(out/(role+'-dashboard-mobile.png')),full_page=True)
  c.close()
 b.close()
assert not errors and not failures,(errors,failures)
(out/'route-sweep.json').write_text(json.dumps({'checks':rows,'javascript_errors':errors,'server_errors':failures},indent=2)+'\n');print('PASS:',len(rows),'actual Chromium route/viewport checks; no JavaScript or HTTP 5xx errors.')
