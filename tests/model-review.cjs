// Exercise local portable pages in an isolated browser, using their real embedded geometry.
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const files=process.argv.slice(2);
if(!files.length)throw Error("Supply a generated audit or SAM portable page");

async function check(browser,file){
  const url=pathToFileURL(path.resolve(file)).href;
  const page=await browser.newPage({viewport:{width:1440,height:900},locale:"zh-CN",hasTouch:true});
  const errors=[];
  page.on("pageerror",e=>{console.error(e);errors.push(e.message);});
  page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push("outbound");});
  page.setDefaultTimeout(4500);
  await page.goto(url);
  const info=await page.evaluate(()=>{
    const p=JSON.parse(document.getElementById("project").textContent);
    return {title:p.title,hasGuide:!!p.guide,stats:p.audit.stats,sam:p.audit.sam,
      clips:p.clips.map(c=>c.frames.map(({id,index,auto})=>({id,index,auto}))),results:p.audit.frames};
  });
  const dir=path.dirname(file),prefix=info.sam?"sam":"audit";
  const capture=async name=>{
    await page.locator("#photo").evaluate(im=>im.decode());
    await page.screenshot({path:path.join(dir,prefix+"-"+name+".png")});
  };
  const click=id=>page.locator("#"+id).click();
  const open=async f=>{await click("q"+f.id);await page.locator("#photo").evaluate(im=>im.decode());};
  const points=()=>page.locator('#geometry polygon[data-shape]:not([data-shape="-1"])')
    .evaluateAll(nodes=>nodes.sort((a,b)=>+a.dataset.shape-+b.dataset.shape)
    .map(s=>s.getAttribute("points").split(" ").map(p=>p.split(",").map(Number))));
  const drag=async([x,y],dx,dy)=>{
    await page.mouse.move(x,y);await page.mouse.down();
    await page.mouse.move(x+dx,y+dy,{steps:4});await page.mouse.up();
  };
  const center=async selector=>{
    const b=await page.locator(selector).last().boundingBox();
    assert(b,"Missing control "+selector);return [b.x+b.width/2,b.y+b.height/2];
  };
  const download=async()=>{
    const event=page.waitForEvent("download");await click("save");
    const d=await event;return JSON.parse(fs.readFileSync(await d.path(),"utf8"));
  };
  const scope=page.locator("#scope");
  assert.equal(info.hasGuide,false);
  assert.equal(await scope.inputValue(),info.stats.human?"human":"auto");
  await capture("desktop");
  await page.setViewportSize({width:390,height:844});await capture("mobile");
  await page.setViewportSize({width:1440,height:900});
  await click("details");await page.locator("#bill summary").click();
  assert.match(await page.textContent("#batchUsage"),/qwen3-vl-plus/);
  await page.locator("#insights .close").click();
  const frames=info.clips.flat(),res=f=>info.results[f.id];
  const missed=frames.find(f=>res(f).sam?.some(s=>!s.sourceId && s.label==="ball"));
  if(missed){
    assert.equal(await page.getAttribute("#q"+missed.id,"aria-current"),"true");
    assert(await page.isVisible("#window"));
    assert.match(await page.textContent("#action"),/补标高尔夫球/);
    const original=missed.auto.map(s=>s.points);
    const ball=res(missed).sam.find(s=>s.label==="ball" && !s.sourceId);
    await page.keyboard.down("Space");
    assert.equal(await page.locator("#geometry > *").count(),0);
    await page.keyboard.up("Space");assert(await page.isVisible("#marker"));
    await click("apply");
    await capture("ball-draft");
    assert.deepEqual(await points(),original.concat([ball.points]));
    await drag(await center(".ball"),12,8);
    const moved=await points();
    assert.notDeepEqual(moved.at(-1),ball.points);
    assert.deepEqual(moved.slice(0,-1),original);
    await drag(await center(".radius"),9,0);
    const resized=await points();
    assert.notDeepEqual(moved.at(-1),resized.at(-1));
    await click("undo");assert.deepEqual(await points(),moved);
    await click("redo");assert.deepEqual(await points(),resized);
    if(await page.isVisible("#resume")){
      await click("resume");await click("ignore");
      assert.deepEqual(await points(),resized);
    }
    await click("approve");
    assert(!await page.isVisible("#decision"));
    assert.equal(await page.getAttribute("#q"+missed.id,"data-status"),"approved");
    assert.equal(await page.getAttribute("#q"+missed.id,"aria-current"),"false");
    const saved=await download();
    assert.deepEqual(saved.frames[missed.id].shapes.map(s=>s.points),resized);
    const nextId=(await page.locator('nav [aria-current="true"]').getAttribute("id")).slice(1);
    const next=frames.find(f=>f.id===nextId);
    if(next.auto.length){
      await click("approve");
      assert.equal(await page.getAttribute("#q"+nextId,"data-status"),"approved");
      // A visible, unaccepted proposal must never be included in a confirmed draft.
      assert.deepEqual((await download()).frames[nextId].shapes,next.auto);
      await click("undo");
      assert.equal(await page.getAttribute("#q"+nextId,"aria-current"),"true");
    }
    assert.equal(saved.frames[missed.id].status,"approved");
    assert.equal(saved.purpose,"review");
    // Test records are never accepted as a real review file.
    fs.writeFileSync(path.join(dir,"interaction-example.json"),JSON.stringify({...saved,purpose:"example"}));
    await click("undo");
    assert.equal(await page.getAttribute("#q"+missed.id,"aria-current"),"true");
    assert.equal(await page.getAttribute("#q"+missed.id,"data-status"),"edited");
    assert.deepEqual(await points(),resized);
    await click("revert");
    assert.deepEqual(await points(),original);
    await drag(await center(".ball"),10,-6);
    assert.equal((await points()).length,original.length+1);
    await click("undo");assert.deepEqual(await points(),original);
    // Verify single-key annotator hotkeys (A accept, undo, X ignore, undo, 0 fit, F locate).
    await page.keyboard.press("a");
    assert.deepEqual(await points(),original.concat([ball.points]));
    await click("undo");assert.deepEqual(await points(),original);
    await page.keyboard.press("x");
    assert.deepEqual(await points(),original);
    await click("undo");
    await page.keyboard.press("0");
    assert.equal(await page.isVisible("#window"),false);
    await page.keyboard.press("f");
    assert.equal(await page.isVisible("#window"),true);
    await click("ignore");
    assert.deepEqual(await points(),original);
    await click("undo");
    // Verify a second confirmation is needed only for a truly empty draft.
    while(await page.locator("#objects button").count()){
      await page.locator("#objects button").first().click();await click("remove");
    }
    await click("approve");assert(await page.isVisible("#decision"));
    await page.locator("#decision .close").click();
    assert.equal(await page.getAttribute("#q"+missed.id,"data-status"),"edited");
    await click("approve");await click("accept");
    assert.equal(await page.getAttribute("#q"+missed.id,"data-status"),"negative");
    await click("undo");await click("revert");
  }
  let checked=0;
  for(const filter of ["human","auto","all"]){
    if(filter!=="all" && !info.stats[filter])continue;
    await scope.selectOption(filter);
    for(const [n,clip] of info.clips.entries()){
      const expected=clip.filter(f=>filter==="all" || res(f).route===filter);
      if(!expected.length)continue;
      if(info.clips.length>1)await page.selectOption("#clips",String(n));
      assert.equal(await page.locator("nav button:visible").count(),expected.length);
      for(const f of expected){
        await open(f);
        const r=res(f),pre=f.auto.map(s=>s.points);
        assert.deepEqual(await points(),pre);
        if(r.status!=="ok"){
          assert.equal(await page.isVisible("#apply"),false);continue;
        }
        if(filter!=="human")continue;
        if(!r.sam?.length){
          if(await page.isVisible("#apply")){
            await click("apply");assert.match(await page.textContent("#status"),/待确认/);
            await click("undo");assert.deepEqual(await points(),pre);
          }
          continue;
        }
        await click("compare");assert.match(await page.textContent("#triptych"),/SAM 描边/);
        await page.locator("#compareView .close").first().click();
        const revised=pre.slice();
        for(const [i,c] of r.sam.entries()){
          if(i)await click("resume");
          revised[c.sourceId?c.sourceId-1:revised.length]=c.points;
          await click("apply");
          assert.deepEqual(await points(),revised);
          assert.match(await page.textContent("#status"),/待确认/);checked++;
        }
        for(const c of r.sam)await click("undo");
        assert.deepEqual(await points(),pre);
      }
    }
  }
  if(info.sam)assert.equal(checked,info.sam.proposals);
  const curb=frames.find(f=>res(f).sam?.[0]?.label==="curb");
  if(curb){
    await open(curb);await capture("curb");
    await click("apply");
    const before=await points(),idx=res(curb).sam[0].sourceId-1;
    // Use a visible, long edge, far enough from any vertex to exercise the edge hit area.
    const edge=await page.locator("#geometry .edge").evaluate(poly=>{
      const pts=Array.from(poly.points,p=>p.matrixTransform(poly.getScreenCTM()));
      const r=document.getElementById("stage").getBoundingClientRect();
      return pts.map((a,i)=>{
        const b=pts[(i+1)%pts.length];
        return {i,x:(a.x+b.x)/2,y:(a.y+b.y)/2,length:Math.hypot(a.x-b.x,a.y-b.y)};
      }).filter(p=>p.x>r.left+15 && p.x<r.right-15 && p.y>r.top+15 && p.y<r.bottom-15 &&
        document.elementFromPoint(p.x,p.y)===poly).sort((a,b)=>b.length-a.length)[0];
    });
    assert(edge);
    await drag([edge.x,edge.y],0,5);
    const shifted=await points();
    assert.equal(shifted[idx].filter((p,i)=>p.join()!==before[idx][i].join()).length,2);
    await click("undo");assert.deepEqual(await points(),before);
    await page.mouse.dblclick(edge.x,edge.y);
    assert.equal((await points())[idx].length,before[idx].length+1);
    await page.mouse.dblclick(edge.x,edge.y);
    assert.equal((await points())[idx].length,before[idx].length);
    await click("redraw");await click("cancel");assert.deepEqual(await points(),before);
    await click("redraw");
    for(const [dx,dy] of [[-15,-12],[35,-10],[32,12],[-15,10]])await page.mouse.click(edge.x+dx,edge.y+dy);
    await click("finish");
    const redrawn=await points();
    assert.equal(redrawn.length,before.length);assert.equal(redrawn[idx].length,4);
    await click("undo");assert.deepEqual(await points(),before);
    await click("revert");
  }
  if(missed)await open(missed);
  for(const width of [1280,1024,768,390,360]){
    await page.setViewportSize({width,height:width===360?740:844});
    assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1));
  }
  if(missed){
    await page.locator("#apply").tap();
    assert.equal((await points()).length,missed.auto.length+1);
    await page.locator("#approve").tap();
    assert.equal(await page.getAttribute("#q"+missed.id,"data-status"),"approved");
    await page.locator("#undo").tap();
    assert.equal(await page.getAttribute("#q"+missed.id,"aria-current"),"true");
  }
  assert.deepEqual(errors,[]);
  console.log("PASS",file,"frames",frames.length,"SAM candidates",checked,"outbound 0");
  await page.close();
}
(async()=>{
  const browser=await chromium.launch({headless:true,channel:"chrome",args:["--disable-background-networking","--disable-sync","--no-first-run"]});
  try{for(const file of files)await check(browser,file);}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
