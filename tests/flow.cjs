require('node:fs').mkdirSync('work/ar5',{recursive:true});
const {chromium}=require('playwright');
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const launch=()=>chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking','--disable-sync','--no-first-run','--disable-features=Translate']});

const text=require("../src/text.json")
const tmp='work'
const isFinal=true
const file=isFinal?'prototype/GolfRef-05.html':'work/main.html';
const url=process.argv.find(x=>x.startsWith('http:'))||require('url').pathToFileURL(path.resolve(file)).href;
const errors=[], checkpts={}, stats={};
(async()=>{
const b=await launch()
try{
const page=await b.newPage({viewport:{width:1400,height:1030},locale:"zh-CN",colorScheme:'light'})
page.on("pageerror",e=>{console.error(e.message);errors.push(e.message)})
page.on("request",r=>{if(r.url().startsWith("https://"))errors.push(r.url())})
page.setDefaultTimeout(4200)
await page.goto(url+'#start',{waitUntil:"load"})
const btn=(a,v)=>page.locator('[data-action="'+a+'"]'+(v?'[data-val="'+v+'"]':'')).first()
const tap=async(a,v)=>{await btn(a,v).click();await page.waitForTimeout(135)}
const log=async(key,shot=true)=>{
  await page.waitForTimeout(360)
  if(shot)await page.screenshot({path:'work/'+(isFinal?'qa-':'stage-')+key+'.png'})
  const s=await page.evaluate(()=>{const {toast,toastTimer,...rest}=state;return rest})
  if(key!=='start')checkpts[key]=s;
  let c=s.cases.find(c=>c.hole==='5 号洞');
  const data=await page.evaluate(()=>({stage:document.querySelector('[aria-current="step"]')?.dataset.step,width:document.body.scrollWidth,height:document.documentElement.scrollHeight,inputs:[...document.querySelectorAll('textarea')].map(t=>[t.id,t.clientHeight,t.scrollHeight]),media:[...document.querySelectorAll("video")].map(v=>[v.videoWidth,v.videoHeight,v.duration,v.error?.message]),css:[...document.querySelectorAll('style')].map(m=>m.textContent.length)}))
  console.log(key,c&&[c.id,c.status,c.decision,c.caddieConfirmed,c.distilled,c.messages.length],data)
  assert.equal(data.stage,key)
  assert.equal(data.width,1400)
  return c
}
await page.waitForTimeout(480)
await log('start')
await page.locator('[data-cut="5.631"]').first().click()
await page.waitForTimeout(190)
const video=page.locator('video').first()
const info=await video.evaluate(async v=>{v.muted=true;await v.play();let pos=v.currentTime;await new Promise(r=>setTimeout(r,590));v.pause();return {from:pos,to:v.currentTime,height:v.videoHeight,width:v.videoWidth,duration:v.duration}})
assert.equal(info.width,720);assert.ok(info.to>info.from+.15);assert.ok(Math.abs(info.from-5.62)<.15)
stats.playback=info
await tap('caddie-submit')
const c=await log('queue')
assert.equal(c.scenarioKey,'hole5');assert.equal(c.messages[0].text,text.ask)
await page.locator('[data-action=mobile-open-case][data-id="'+c.id+'"]').click()
assert.ok((await page.locator('.ts-device-surface').first().innerText()).includes(text.ask))
await tap('set-cart-mode','1')
assert.ok((await page.locator('.ts-device-surface').first().innerText()).includes('5 号洞'))
await tap('set-cart-mode','0')
await tap('switch-view','desktop')
await log('desk')
assert.equal(await page.locator('.initial05 .headline h3').innerText(),'建议免罚补救')
assert.equal(await page.locator('.initial05 .headline b').innerText(),'0 杆')
assert.equal(await page.locator('.report figure img').count(),2)
assert.equal(await page.locator('aside').last().innerText().then(t=>t.includes('97%')),false)
await page.waitForTimeout(620)
await page.screenshot({path:'work/decision-desktop.png'})
// Verify active cue highlight color (#FD7106), checklist in-place update (no video reset), lightbox tab switch & desktop jump (0 errors).
await page.locator('[data-cut="5.631"]').first().click()
await page.waitForTimeout(150)
const cueBorder=await page.locator('#app .gridCase .cuts button.is-cue').first().evaluate(el=>getComputedStyle(el).borderLeftColor)
assert.match(cueBorder,/^rgba?\(253, 113, 6/)
const beforeCheckTime=await page.locator('#app .gridCase video').first().evaluate(v=>v.currentTime)
assert.ok(Math.abs(beforeCheckTime-5.631)<0.3)
await page.locator('[data-verify="site"]').first().click()
assert.match(await page.locator('.verification [data-verify-count]').first().innerText(),/已核 1\/3/)
const afterCheckTime=await page.locator('#app .gridCase video').first().evaluate(v=>v.currentTime)
assert.ok(Math.abs(afterCheckTime-beforeCheckTime)<0.2,'Checklist toggle must not reset video time')
await page.locator('[data-plate="ball"]').first().click()
assert.equal(await page.locator('#plateModal').isVisible(),true)
await page.locator('#plateModal [data-pm-tab="cart"]').click()
await page.locator('#plateModal [data-pm="toggle"]').click()
assert.equal(await page.locator('#plateModal .pm-stage.hide-svg').count(),1)
await page.locator('#plateModal [data-pm="jump"]').click()
await page.waitForTimeout(180)
assert.equal(await page.locator('#plateModal').isVisible(),false)
const jumpedTime=await page.locator('#app .gridCase video').first().evaluate(v=>v.currentTime)
assert.ok(Math.abs(jumpedTime-12.037)<0.35,'Lightbox jump must seek video cleanly without errors')
// Verify 1280x720 laptop ergonomics: pinned decision dock visible + lightbox buttons unclipped.
await page.setViewportSize({width:1280,height:720})
await page.waitForTimeout(220)
const dockBox=await page.locator('.ai-dock [data-action="approve-case"]').first().boundingBox()
assert.ok(dockBox && dockBox.y+dockBox.height<=720.5,'Approve button must stay visible inside 1280x720')
await page.screenshot({path:'work/qa-1280x720-desk.png'})
await page.locator('[data-plate="cart"]').first().click()
await page.waitForTimeout(180)
const modalCheck=await page.evaluate(()=>{
  const dlg=document.getElementById('plateModal').getBoundingClientRect();
  const stage=document.querySelector('#plateModal .pm-stage').getBoundingClientRect();
  const jump=document.querySelector('#plateModal [data-pm="jump"]').getBoundingClientRect();
  const tog=document.querySelector('#plateModal [data-pm="toggle"]').getBoundingClientRect();
  return {dlgBottom:dlg.bottom,stageW:stage.width,stageH:stage.height,jumpBottom:jump.bottom,togBottom:tog.bottom,vh:window.innerHeight};
})
assert.ok(modalCheck.stageH>=320 && modalCheck.stageW>=450,'1280x720 lightbox image stage must render at full size')
assert.ok(modalCheck.jumpBottom<=modalCheck.dlgBottom+1 && modalCheck.jumpBottom<=modalCheck.vh,'1280x720 lightbox jump button must not clip')
assert.ok(modalCheck.togBottom<=modalCheck.dlgBottom+1 && modalCheck.togBottom<=modalCheck.vh,'1280x720 lightbox toggle button must not clip')
await page.screenshot({path:'work/qa-1280x720-modal.png'})
await page.locator('#plateModal [data-pm="close"]').click()
// Verify per-case checklist isolation (CASE-98 must not inherit CASE-97 checked items).
await page.setViewportSize({width:1400,height:1030})
await tap('switch-view','mobile')
await page.locator('[data-action="toggle-caddie-composer"]').first().click()
await tap('caddie-submit')
await tap('switch-view','desktop')
const newCaseCount=await page.locator('.verification [data-verify-count]').first().innerText()
assert.equal(newCaseCount,'确认后再签发','New case must start with 0/3 checks')
// Switch back to CASE-97 (which still remembers 1/3) and clean up temp CASE-98 so downstream steps run on CASE-97.
await page.evaluate(()=>{state.cases.shift();state.selectedCaseId=state.cases[0].id;state.caddieActiveCaseId=state.cases[0].id;render();})
assert.match(await page.locator('.verification [data-verify-count]').first().innerText(),/已核 1\/3/)
await page.locator('[data-verify="site"]').first().click()
// Verify 390x844 mobile lightbox jump automatically switches from AI pane to Chat/Video pane and seeks cleanly.
await page.setViewportSize({width:390,height:844})
await page.evaluate(()=>{state.desktopMobilePane='ai';render();})
await page.waitForTimeout(160)
await page.screenshot({path:'work/qa-390-desk-ai.png'})
await page.locator('.mobileplate [data-plate="cart"]').first().click()
await page.waitForTimeout(150)
await page.locator('#plateModal [data-pm="jump"]').click()
await page.waitForTimeout(220)
const mobJump=await page.evaluate(()=>{
  const v=document.querySelector('#app .gridCase video');
  return {pane:state.desktopMobilePane,vw:v?v.offsetWidth:0,t:v?v.currentTime:0,sw:document.body.scrollWidth};
})
assert.equal(mobJump.pane,'chat')
assert.ok(mobJump.vw>100 && Math.abs(mobJump.t-12.037)<0.35,'Mobile jump must reveal visible video at target timestamp')
assert.ok(mobJump.sw<=391)
await page.setViewportSize({width:1400,height:1030})
await page.waitForTimeout(160)

await tap('open-drawer','delay');await tap('set-delay-cat','要求球童补拍')
await page.fill('#delay-note-input',text.delay)
await tap('confirm-delay')
await page.fill('#desktop-chat-input',text.note);await tap('send-chat')
await tap('switch-view','mobile')
const delay=await log('delay')
assert.equal(delay.status,'delay');assert.ok((await page.locator('.ts-device-surface').last().innerText()).includes(text.delay))
await tap('switch-view','desktop')
await tap('approve-case')
const r=await log('signed');assert.equal(r.decision,'approved');assert.equal(r.needsDistillation,false)
const ai=require('../src/decision.json')
assert.equal(r.messages.at(-1).body,ai.ruling)
await tap('switch-view','mobile')
assert.ok((await page.locator('.ts-device-surface').last().innerText()).includes(ai.ruling))
await tap('caddie-confirm')
const recv=await log('received');assert.equal(recv.caddieConfirmed,true)
stats.approved=recv;
await page.locator('[data-step=start]').click()
await tap('caddie-submit')
await tap('switch-view','desktop')
await tap('open-drawer','reject')
await tap('set-reject-tag',text.tag)
await page.fill('#reject-text-input',text.ruling)
await tap('confirm-reject')
assert.ok(await page.evaluate(()=>state.cases[0].needsDistillation))
await btn('goto-distill').click()
await page.fill('#distill-summary-input',text.summary)
await page.fill('#distill-trigger-input',text.labels)
await log('summary')
await tap('confirm-distill')
const done=await log('done');assert.equal(done.distilled,true)
const e=checkpts.done.distilledDb[0]
assert.equal(e.refereeStandard,text.summary);assert.ok(e.sourceHole.includes("5 号洞"));assert.equal(e.triggers.length,4)
assert.ok((await page.locator('article').first().innerText()).includes(text.summary))
stats.newEntry=e.id
stats.status=done;
if(!isFinal) {
const css=await page.evaluate(()=>[...document.querySelectorAll('style')].map(t=>t.textContent).find(t=>t.includes('--tw-border-spacing-x')))
assert(css);fs.writeFileSync(tmp+'/utilities.css',css)
fs.writeFileSync(tmp+'/ai-states.json',JSON.stringify(checkpts,null,2))
}
assert.equal(errors.length,0)
console.log('OK',stats.playback,stats.newEntry)
fs.writeFileSync(tmp+'/'+(isFinal?'tested':'ran')+'.json',JSON.stringify(stats,null,2))
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
