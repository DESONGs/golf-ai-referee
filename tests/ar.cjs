require('node:fs').mkdirSync('work/ar5',{recursive:true});
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking','--disable-sync','--no-first-run','--disable-features=Translate']});
 try{
 for(const [width,height] of [[1360,980],[390,844],[320,710]]){
  const p=await browser.newPage({viewport:{width,height},locale:'zh-CN'});
  const errs=[],ext=[];
  await p.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();ext.push(u);return r.abort()})
  p.on('pageerror',e=>errs.push(e.toString()));
  await p.goto(pathToFileURL(path.resolve('prototype/ar.html')).href);await p.evaluate(()=>document.fonts.ready);
  const shot=async (id)=>{if(width===320)return;await p.locator(id).first().evaluate(e=>e.scrollIntoView());await p.screenshot({path:'work/ar5/'+id.replace('#','')+width+'.png'})};
  const chk=async()=>{let res=await p.evaluate(()=>({w:document.body.scrollWidth,docw:document.documentElement.scrollWidth,anchors:[...document.querySelectorAll('a[href^="#"]')].filter(a=>!document.querySelector(a.getAttribute('href'))).length}));assert.deepEqual(res,{w:width,docw:width,anchors:0})};
  await chk();await shot('#top');await shot('#geometry');
  const txt=async sel=>await p.locator(sel).innerText();
  assert.equal(await txt('#rangeText'),'离洞距离变化 −20.8 至 +34.0 厘米');
  const center=await p.locator('#curve').getAttribute('d');
  const pts=center.slice(1).split('L').map(p=>p.split(',').map(Number));for(const [u,v] of pts){const x=(u-85)/128,y=(182-v)/128;assert.ok(Math.abs(Math.hypot(x,y-30)-30)<1e-5)}
  for(const [y,s] of [[-40,'支持不更近洞'],[40,'更近洞，应排除此点'],[0,'暂不能判定']]){
   await p.locator('[data-y="'+y+'"]').click();assert.equal(await txt('#state'),s);await chk()
  }
  const change=async(k,n)=>p.locator('#'+k).evaluate((e,n)=>{e.value=n;e.dispatchEvent(new Event('input',{bubbles:true}))},n);
  await change('a',0);await change('e',0);assert.equal(await txt('#state'),'支持不更近洞');await change('d',100);assert.match(await txt('#rangeText'),/\+2.0/);
  await change('d',10);await change('a',12);await change('e',30);await change('y',-80);await chk();
  for(const k of ['vision','sim','old']){
   await p.locator('[data-p="'+k+'"]').click();
   const obj=JSON.parse(await txt('#sample'));if(k==='sim'){assert.equal(obj.illustration_only,true);assert.deepEqual(obj.distance_delta_cm,[-20.78,34])}
   if(k==='vision')assert.equal(obj.detection_score,.3741);if(k==='old')assert.equal(obj.closer_to_hole,null);await chk();
  }
  if(width>320)await shot('#payload');
  for(const e of await p.locator('details').all())if(!await e.evaluate(x=>x.open))await e.locator('summary').click();await chk();
  assert.deepEqual(errs,[]);assert.deepEqual(ext,[]);console.log(width,await p.evaluate(()=>document.body.scrollHeight),'OK');await p.close()
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
