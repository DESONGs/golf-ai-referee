// Check both the human-only and the machine routes without submitting any data.
const { chromium } = require("playwright");
const path = require("node:path");
const {pathToFileURL}=require("node:url");
const assert=require("node:assert/strict");
const files=process.argv.slice(2);
if(!files.length) throw Error("Supply at least one audit-portable.html");
(async()=>{
  const browser=await chromium.launch({headless:true,channel:"chrome",
    args:["--disable-background-networking","--disable-sync","--no-first-run"]});
  try {
    for(const file of files){
      const page=await browser.newPage({viewport:{width:1440,height:900},locale:"zh-CN"});
      const errors=[];
      page.on("pageerror",e=>errors.push(e.message));
      page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push("outbound");});
      page.setDefaultTimeout(4000);
      await page.goto(pathToFileURL(path.resolve(file)).href);
      const info=await page.evaluate(()=>{
        const p=JSON.parse(document.getElementById("project").textContent);
        return {title:p.title,hasGuide:!!p.guide,stats:p.audit.stats,sam:p.audit.sam,
          ids:p.clips.map(c=>c.frames.map(f=>f.id)),results:p.audit.frames};
      });
      const selector=page.locator("#scope");
      assert.equal(info.hasGuide,false);
      assert.equal(await selector.inputValue(),info.stats.human?"human":"auto");
      await page.locator("#bill summary").click();
      assert((await page.textContent("#batchUsage")).includes("qwen3-vl-plus"));
      await page.locator("#bill summary").click();
      const dir=path.dirname(file);
      const prefix=info.sam?"sam":"audit";
      await page.screenshot({path:path.join(dir,prefix+"-desktop.png")});
      for(const filter of ["human","auto","all"]){
        if(filter!=="all" && !info.stats[filter])continue;
        await selector.selectOption(filter);
        for(const [n,ids] of info.ids.entries()){
          const expected=ids.filter(k=>filter==="all" || info.results[k].route===filter);
          if(!expected.length)continue;
          if(info.ids.length>1)await page.selectOption("#clips",String(n));
          assert.equal(await page.locator("nav button:visible").count(),expected.length);
          for(const id of expected){
            const r=info.results[id];
            await page.locator("#q"+id).click();
            const samTab=page.locator('[data-mode="sam"]');
            assert.equal(await samTab.isVisible(),!!r.sam?.length);
            if(r.sam?.length && filter==="human"){
              await samTab.click();
              assert(await page.isDisabled("#approve"));
              assert.equal(await page.locator("#geometry polygon").count(),r.sam.length);
              await page.click("#compare");
              assert((await page.textContent("#triptych")).includes("SAM 描边"));
              await page.locator("#compareView .close").first().click();
              const candidate=r.sam[0];
              const pre=await page.evaluate(id=>JSON.parse(document.getElementById("project").textContent)
                .clips.flatMap(c=>c.frames).find(f=>f.id===id).auto,id);
              const expected=pre.map(s=>s.points);
              expected[candidate.sourceId?candidate.sourceId-1:expected.length]=candidate.points;
              await page.click("#useSam");
              const points=()=>page.locator("#geometry polygon").evaluateAll(nodes=>nodes
                .map(s=>s.getAttribute("points").split(" ").map(p=>p.split(",").map(Number))).sort());
              assert.deepEqual(await points(),expected.sort());
              assert((await page.textContent("#status")).includes("待确认"));
              await samTab.click();
              assert(await page.isDisabled("#useSam"));
              await page.click('[data-mode="edit"]');
              await page.click("#undo");
              assert.deepEqual(await points(),pre.map(s=>s.points).sort());
            }
            const proposed=page.locator('[data-mode="example"]');
            assert.equal(await proposed.isVisible(),r.status==="ok");
            if(r.status!=="ok"){
              assert.equal(await page.locator("#adopt").isVisible(),false);
              continue;
            }
            await proposed.click();
            assert.equal(await page.locator("#geometry polygon").count(),r.shapes.length);
            assert(await page.isDisabled("#approve"));
            await page.click("#compare");
            assert((await page.textContent("#triptych")).includes("模型建议"));
            await page.locator("#compareView .close").first().click();
            if(filter==="human"){
              await page.click("#adopt");await page.click("#accept");
              assert((await page.textContent("#status")).includes("待确认"));
              await page.click("#undo");
            }
          }
        }
      }
      for(const width of [1024,768,390]){
        await page.setViewportSize({width,height:850});
        assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth+1));
      }
      await page.screenshot({path:path.join(dir,prefix+"-mobile.png"),fullPage:true});
      assert.deepEqual(errors,[]);
      console.log("OK",info.title,JSON.stringify(info.stats));
      await page.close();
    }
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
