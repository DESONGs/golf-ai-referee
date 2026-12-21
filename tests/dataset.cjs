// Run against an actual build. Saves examples outside the production approval path.
const { chromium } = require("playwright");
const fs = require("node:fs"), path = require("node:path"), assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const out = "work/review-test";
fs.mkdirSync(out, {recursive:true});
const file = process.argv[2] || "work/hole05/portable.html";
(async()=>{
  const browser = await chromium.launch({channel:"chrome",headless:true,
    args:["--disable-background-networking","--disable-sync","--no-first-run"]});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:900},locale:"zh-CN"});
    page.setDefaultTimeout(5000);
    const errors=[];
    page.on("pageerror",e=>{console.error(e);errors.push(e.message);});
    page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push(r.url());});
    await page.goto(pathToFileURL(path.resolve(file)).href);
    const click=id=>page.locator("#"+id).click();
    const mode=m=>page.locator('[data-mode="'+m+'"]').click();
    const capture=async name=>{
      await page.waitForFunction(()=>document.getElementById("photo").naturalWidth>0);
      await page.screenshot({path:out+"/"+name+".png"});
    };
    const open=async sid=>{await click("q"+sid);await page.locator("#photo").evaluate(im=>im.decode());};
    const save=async()=>{
      const downloaded=page.waitForEvent("download");
      await click("save");
      const d=await downloaded;
      return JSON.parse(fs.readFileSync(await d.path(),"utf8"));
    };
    await capture("review");
    const data=await page.evaluate(()=>{
      const p=JSON.parse(document.getElementById("project").textContent);
      return {id:p.id,guide:p.guide,preview:!!p.clips[0].preview,
        frames:p.clips[0].frames.map(({id,index,auto})=>({id,index,auto}))};
    });
    assert.equal(await page.locator("nav button").count(),data.frames.length);
    if(data.preview){
      await click("movie");
      await page.locator("video").evaluate(async v=>{await v.play();});
      await page.waitForFunction(()=>document.getElementById("video").currentTime>0.2);
      await page.fill("#corrected","语音校正测试");
      await page.locator("#preview .close").click();
    }
    await mode("raw");assert.equal(await page.locator("#geometry polygon").count(),0);
    await mode("auto");
    const guides=data.guide?.frames;
    const missed=data.frames.find(f=>!f.auto.some(s=>s.label==="ball") &&
      guides?.[f.id]?.example?.some(s=>s.label==="ball") && guides[f.id].focus);
    if(missed){
      for(const f of data.frames){
        await open(f.id);await click("compare");
        await page.locator("#compareView").screenshot({path:out+"/compare-"+f.index+".png"});
        await page.locator("#compareView .close").first().click();
      }
      await open(missed.id);
      const goal=guides[missed.id].example.find(s=>s.label==="ball");
      const pos=async(x,y)=>page.locator("#geometry").evaluate((svg,[x,y])=>{
        const p=new DOMPoint(x,y).matrixTransform(svg.getScreenCTM());return [p.x,p.y];
      },[x,y]);
      const center=[0,1].map(k=>goal.points.reduce((a,b)=>a+b[k],0)/goal.points.length);
      await click("locate");await click("add");
      await page.mouse.click(...await pos(...center));
      await page.mouse.click(...await pos(...goal.points[0]));
      assert.equal(await page.locator("#objects button").count(),missed.auto.length+1);
      await page.selectOption("#relabel","stake");
      await click("undo");
      const vertex=page.locator("#geometry .vertex").first();
      const rect=await vertex.boundingBox();
      await page.mouse.move(rect.x+rect.width/2,rect.y+rect.height/2);
      await page.mouse.down();await page.mouse.move(rect.x+9,rect.y+11,{steps:5});await page.mouse.up();
      await click("remove");assert.equal(await page.locator("#objects button").count(),missed.auto.length);
      await click("undo");assert.equal(await page.locator("#objects button").count(),missed.auto.length+1);
      await mode("auto");assert(await page.isDisabled("#approve"));
      assert.equal(await page.locator("#geometry polygon").count(),missed.auto.length);
      await mode("edit");await click("reset");
      await page.fill("#comment","测试草稿，不入训练");
      const draft=await save();assert.equal(draft.frames[missed.id].status,"edited");
      assert.equal(draft.frames[missed.id].shapes.at(-1).label,"ball");
      assert.notDeepEqual(draft.frames[missed.id].shapes.at(-1).points[0],goal.points[0]);
      await click("skip");
      await page.setInputFiles("#file",{name:"draft.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(draft))});
      await click("accept");await open(missed.id);
      assert.equal(await page.inputValue("#comment"),"测试草稿，不入训练");
      await mode("example");assert(await page.isDisabled("#approve"));
      await click("adopt");await click("accept");
      assert.equal(await page.locator("#objects button").count(),guides[missed.id].example.length);
      await click("approve");await click("accept");
      const start=data.guide.start;
      if(start!==missed.id){
        await open(start);await mode("example");await click("adopt");await click("accept");
        await click("approve");await click("accept");
      }
      const saved=await save();
      assert.equal(saved.frames[missed.id].status,"approved");
      assert.deepEqual(saved.frames[missed.id].shapes,guides[missed.id].example);
      assert.equal(saved.project,data.id);
      saved.purpose="example";
      fs.writeFileSync(out+"/example.json",JSON.stringify(saved,null,2));
      console.log("Example only",Object.keys(saved.frames),saved.purpose);
      await page.reload();await open(missed.id);
      assert.equal(await page.inputValue("#comment"),"测试草稿，不入训练");
      await click("remove");
      assert.equal((await save()).frames[missed.id].status,"edited");
    }
    if(await page.locator("#clips option").count()>1){
      await page.selectOption("#clips","1");
      assert.equal(await page.locator("#clips").inputValue(),"1");
      await click("add");await page.selectOption("#category","grass");
      const bounds=await page.locator("#photo").boundingBox();
      for(const [u,v] of [[.3,.2],[.6,.3],[.6,.5],[.35,.6]]) {
        await page.mouse.click(bounds.x+bounds.width*u,bounds.y+bounds.height*v);
      }
      await click("finish");
      const record=Object.values((await save()).frames).find(f=>f.status==="edited");
      assert.equal(record.shapes.at(-1).points.length,4);
      assert.equal(record.shapes.at(-1).label,"grass");
      await page.selectOption("#clips","0");
      assert.equal(await page.locator("nav button").count(),data.frames.length);
    }
    for(const width of [1280,1024,768,390,360]){
      await page.setViewportSize({width,height:850});
      assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1));
    }
    assert.deepEqual(errors,[]);
    console.log("PASS",data.id.slice(0,8),data.frames.length);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
