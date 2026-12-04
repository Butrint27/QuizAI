import json
from helpers import ROOT,state,save
from native_firefox import firefox
s=state();out=ROOT/'docs/verification/v2-phase11'
def click(f,text):f.script('const el=[...document.querySelectorAll("button")].find(e=>e.textContent.trim()===arguments[0]);if(!el)throw Error("Missing button");el.click();',[text])
with firefox() as f:
 f.login(s['teachers']['history']);f.command('WebDriver:Navigate',{'url':'http://localhost:5173/sessions/'+s['session_id']});f.wait('return [...document.querySelectorAll("button")].some(b=>b.textContent==="Reopen assessment");');click(f,'Reopen assessment');f.wait('return !!document.querySelector("dialog[open]");');f.script('const l=[...document.querySelectorAll("dialog label")].find(e=>e.textContent.includes("I understand"));l.querySelector("input").click();');click(f,'Confirm reopening');f.wait('return !document.querySelector("dialog[open]") && location.pathname.startsWith("/sessions/");');identifier=f.script('return location.pathname.split("/").pop()');s['firefox_attempt_session_id']=identifier;save(s)
with firefox() as f:
 f.login(s['students']['second']);f.script('const a=document.querySelector(`[data-session-id="${arguments[0]}"]`);a.querySelector("button").click();',[identifier]);f.wait('return location.pathname.startsWith("/attempts/") && !!document.querySelector("fieldset input[type=radio]");');attempt=f.script('return location.pathname.split("/").pop()')
 for index,choice in enumerate([0,0,1]):
  f.script('document.querySelectorAll("fieldset input[type=radio]")[arguments[0]].click();',[choice]);f.wait('return document.body.innerText.includes(arguments[0]);'.replace('arguments[0]',json.dumps(str(index+1)+' of 3 answers saved')))
  if index==0:
   f.command('WebDriver:Refresh');f.wait('return !!document.querySelector("fieldset input[type=radio]");');assert f.script('return document.querySelector("fieldset input[type=radio]").checked')
  if index<2:click(f,'Next question')
 click(f,'Submit assessment');f.wait('return !!document.querySelector("dialog[open]");');click(f,'Confirm submission');f.wait('return location.pathname.endsWith("/results") && document.body.innerText.includes("Your assessment grade");');body=f.script('return document.querySelector("main").innerText');assert '2.00 / 3.00' in body and '66.67%' in body and 'Correct answer' in body and 'Incorrect' in body,body[:300];f.screenshot(out/'firefox-immediate-result.png')
(out/'firefox-attempt-results.json').write_text(json.dumps({'browser':'installed Firefox','session_id':identifier,'attempt_id':attempt,'autosave_refresh':'PASS','submission_immediate_grade':'PASS','correct_incorrect_answer_review':'PASS'},indent=2)+'\n');print('PASS: Firefox student entry, autosave, refresh and immediate grading with answer review.')
