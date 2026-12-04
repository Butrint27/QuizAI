import json
from datetime import datetime,timedelta
from helpers import ROOT,state
from native_firefox import firefox
s=state();out=ROOT/'docs/verification/v2-phase10';out.mkdir(parents=True,exist_ok=True)
with firefox() as f:
 f.command('WebDriver:SetWindowRect',{'width':1366,'height':900});f.login(s['teachers']['history']);checks=[]
 for path,title in [('/classrooms','Classrooms'),('/students','Students'),('/subjects','Subjects'),('/quizzes','Quizzes'),('/gradebook','Gradebook'),('/settings/academics','Academic settings'),('/settings/grading','Grading policies')]:
  f.command('WebDriver:Navigate',{'url':'http://localhost:5173'+path});f.wait('return !!document.querySelector("main h1") && !document.body.innerText.includes("Loading…");');actual=f.script('return document.querySelector("main h1").innerText');assert title.lower() in actual.lower(),(path,actual);checks.append({'path':path,'status':'PASS'})
 f.command('WebDriver:Navigate',{'url':'http://localhost:5173/sessions/'+s['session_id']});f.wait('return [...document.querySelectorAll("button")].some(b=>b.textContent==="Reopen assessment");')
 def click(text):
  f.script('const b=[...document.querySelectorAll("button")].find(b=>b.textContent===arguments[0]);if(!b)throw Error("Missing button");b.click();',[text])
 click('Reopen assessment');f.wait('return !!document.querySelector("dialog[open]");')
 f.script('document.querySelector("dialog input[type=checkbox]").checked=false;const a=[...document.querySelectorAll("dialog label")].find(l=>l.textContent.includes("I understand"));a.querySelector("input").click();const l=[...document.querySelectorAll("dialog label")].find(l=>l.textContent.includes("Schedule for later"));l.querySelector("input").click();')
 f.wait('return !!document.querySelector("input[type=date]");');assert f.script('return [...document.querySelectorAll("button")].find(b=>b.textContent==="Confirm reopening").disabled')
 date=(datetime.now()+timedelta(days=1)).strftime('%Y-%m-%d')
 f.script('const el=document.querySelector("input[type=date]");Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value").set.call(el,arguments[0]);el.dispatchEvent(new Event("input",{bubbles:true}));',[date])
 for label,value in [('Hour (00–23)','23'),('Minute (00–59)','55')]:f.script('const el=[...document.querySelectorAll("select")].find(e=>e.getAttribute("aria-label")===arguments[0]);el.value=arguments[1];el.dispatchEvent(new Event("change",{bubbles:true}));',[label,value])
 f.script('const el=document.querySelector("input[type=number]");Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value").set.call(el,"20");el.dispatchEvent(new Event("input",{bubbles:true}));')
 f.wait('return ![...document.querySelectorAll("button")].find(b=>b.textContent==="Confirm reopening").disabled;');summary=f.script('return [...document.querySelectorAll("section")].find(e=>e.getAttribute("aria-label")==="Publication summary").innerText');assert '00:15' in summary and '23:55' in summary,summary;f.screenshot(out/'firefox-midnight-summary.png');click('Confirm reopening');f.wait('return !document.querySelector("dialog[open]") && location.pathname.startsWith("/sessions/");');session=f.script('return location.pathname.split("/").pop()');s['firefox_scheduled_session_id']=session
 from helpers import save
 save(s)
 f.command('WebDriver:DeleteAllCookies');f.login(s['students']['first'])
 for width in [1366,768,390,320]:
  f.command('WebDriver:SetWindowRect',{'width':width,'height':900});f.command('WebDriver:Navigate',{'url':'http://localhost:5173/grades'});f.wait('return !!document.querySelector("main h1") && document.body.innerText.includes("Subject progress");');measure=f.script('return {width:innerWidth,scroll:document.documentElement.scrollWidth,body:document.body.innerText.includes("Environment")};');assert measure['scroll']<=measure['width']+1 and not measure['body'],measure;checks.append({'requested_window_width':width,'actual_viewport_width':measure['width'],'status':'PASS'});f.screenshot(out/f'firefox-grades-{width}.png')
(out/'firefox-results.json').write_text(json.dumps({'route_checks':checks,'future_schedule_midnight_summary_and_publication':'PASS','disabled_incomplete_schedule':'PASS','scheduled_session_id':session,'summary':summary},indent=2)+'\n');print('PASS: installed Firefox routes, accessible scheduling, midnight rollover and mobile grade reporting.')
