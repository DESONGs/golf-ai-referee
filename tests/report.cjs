require('node:fs').mkdirSync('work/ar5',{recursive:true});
const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url');
(async()=>{
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking','--disable-sync','--no-first-run','--disable-features=Translate']});
try{
  for (const [width,height] of [[1360,950],[390,844],[320,700]]){
    const p=await browser.newPage({viewport:{width,height},locale:'zh-CN'}); const errs=[],ext=[];
    await p.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();ext.push(u);return r.abort()})
    p.on('pageerror',e=>errs.push(e.toString()));
    await p.goto(pathToFileURL(path.resolve('research/report.html')).href);
    await p.evaluate(()=>document.fonts.ready);
    const stats=await p.evaluate(()=>({w:document.body.scrollWidth,h:document.body.scrollHeight,links:[...document.links].length,head:document.querySelector('#phTitle').innerText,times:[document.querySelector('#sumA').innerText,document.querySelector('#sumB').innerText],txt:[...document.querySelectorAll('section')].length,anchors:[...document.querySelectorAll('a[href^="#"]')].filter(a=>!document.querySelector(a.getAttribute('href'))).length}));
    console.log(width,stats,errs,ext);assert.equal(stats.w,width);assert.equal(stats.anchors,0);assert.equal(stats.times[0],'28.1 秒');assert.equal(stats.times[1],'40.0 秒');
    if(width!==320)await p.screenshot({path:'work/hero-'+width+'.png'});
    for (const [n,v] of [[1,7],[2,14],[6,25],[10,29],[15,29]]){await p.locator('[data-f="'+n+'"]').click();assert.equal(await p.locator('#phTitle').innerText(),v+' / 29 种起点能找到球')}
    if(width===1360){await p.locator('#space').evaluate(e=>e.scrollIntoView());await p.screenshot({path:'work/space.png'})}
    for (const k of ['73','2','4','off','1']){await p.locator('[data-m="'+k+'"]').click();assert.equal(Boolean(await p.locator('#maskPath').getAttribute('d')),k!=='off')}
    const move=async(id,i)=>p.locator('#'+id).evaluate((x,i)=>{x.value=i;x.dispatchEvent(new Event('input',{bubbles:true}))},i);
    await move('rate',1);assert.equal(await p.locator('#sumA').innerText(),'64.5 秒');await move('rate',4);assert.equal(await p.locator('#sumA').innerText(),'32.1 秒');
    if(width!==320){await p.locator('#calc').evaluate(e=>e.scrollIntoView());await p.screenshot({path:'work/calc-'+width+'.png'})}
    await p.locator('#record').check();assert.equal(await p.locator('#sumA').innerText(),'44.2 秒');await move('llm',45);await move('edge',35);await move('misc',20);await move('rate',10);assert.match(await p.locator('#advice').innerText(),/用尽 60/);
    assert.equal(await p.evaluate(()=>document.body.scrollWidth),width);
    for(const summary of await p.locator('summary').all())await summary.click();
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width);
    assert.deepEqual(errs,[]);assert.deepEqual(ext,[]);await p.close()
  }
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
