"""Start serve_browser.py first. UI/export verification uses a test tone."""
import sys,json
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent.parent;BASE='http://127.0.0.1:8877'
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,args=['--no-sandbox','--autoplay-policy=no-user-gesture-required'])
 context=browser.new_context(viewport={'width':1360,'height':1000});page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(BASE);page.wait_for_selector('#authPanel:not([hidden])');page.screenshot(path=str(ROOT/'docs/login.png'),full_page=True)
 page.locator('#loginUsername').fill('alice');page.locator('#loginPassword').fill('browser-test-password-123');page.locator('#loginButton').click();page.wait_for_selector('#workspace:not([hidden])')
 page.locator('#newProject').click();page.locator('#title').fill('Active Recall Test');page.locator('#notes').fill('# Definitions\nPlanning: Setting goals.');page.locator('#saveNotes').click()
 page.locator('#mode').select_option('recall');page.locator('#recall_pause').fill('3');page.locator('#generateScript').click();page.wait_for_selector('.editor textarea')
 page.locator('#toAudio').click();page.locator('#generateAudio').click();page.wait_for_function('() => !document.querySelector("#progress").hidden');page.reload()
 page.wait_for_function('() => !document.querySelector("#step4").hidden && document.querySelector("#exports a") !== null',timeout=120000)
 assert page.locator('#audioVersions option').count()==1
 url=page.locator('#exports a[download="episode.mp3"]').get_attribute('href')
 page.locator('#play').click();page.wait_for_timeout(700);assert page.locator('#player').evaluate('(a)=>!a.paused && a.currentTime>0')
 page.locator('#repeat').select_option('one');page.locator('#player').evaluate('(a)=>{a.currentTime=a.duration-.15;a.play()}');page.wait_for_timeout(1000);assert page.locator('#player').evaluate('(a)=>a.currentTime<3 && !a.paused')
 page.locator('#player').evaluate('(a)=>a.pause()');page.locator('#steps button').first.click();page.locator('#saveNotes').click();page.locator('#steps button').nth(3).click()
 assert page.locator('#exports a[download="episode.mp3"]').get_attribute('href')==url
 page.reload();page.wait_for_selector('#step4:not([hidden])');assert page.locator('#exports a[download="episode.mp3"]').get_attribute('href')==url
 page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(ROOT/'docs/mobile.png'),full_page=True);assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1')
 assert context.request.get(BASE+url).status==200
 page.locator('#logoutButton').click();page.wait_for_selector('#authPanel:not([hidden])');assert page.locator('#notes').input_value()==''
 page.locator('#loginUsername').fill('bobby');page.locator('#loginPassword').fill('browser-test-password-123');page.locator('#loginButton').click();page.wait_for_selector('#workspace:not([hidden])')
 assert page.locator('#library button').count()==0;assert context.request.get(BASE+url).status==404;assert not errors,errors
 report={'passed':True,'browser':'Chromium headless; desktop and 390px mobile emulation','audio':'synthetic PCM test tone substituted for TTS','checks':['login','script generation','render rejoin after refresh','single output revision','MP3 playback','native repeat boundary','back/save retains audio','reload restores result','mobile no horizontal overflow','logout clears visible notes','second account cannot access library/download'],'page_errors':errors,'physical_iPhone_tested':False}
 (ROOT/'docs/browser-results.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));browser.close()
