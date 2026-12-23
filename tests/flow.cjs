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
// Verify interactive evidence lightbox and 3-step referee pre-sign checklist.
await page.locator('[data-plate="ball"]').first().click()
assert.equal(await page.locator('#plateModal').isVisible(),true)
await page.locator('#plateModal [data-pm="toggle"]').click()
assert.equal(await page.locator('#plateModal .pm-stage.hide-svg').count(),1)
await page.locator('#plateModal [data-pm="close"]').click()
assert.equal(await page.locator('#plateModal').isVisible(),false)
await page.locator('[data-verify="site"]').first().click()
assert.match(await page.locator('.verification .eyeline span').first().innerText(),/已核 1\/3/)
await page.locator('[data-verify="site"]').first().click()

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
