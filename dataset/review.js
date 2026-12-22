"use strict";
const $ = id => document.getElementById(id);
const all = q => [...document.querySelectorAll(q)];
const make = (tag, text) => {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  return el;
};
const symbols = {
  plus:"M12 5v14M5 12h14", minus:"M5 12h14", check:"m4 12 5 5L20 6",
  close:"m6 6 12 12M6 18 18 6", left:"m15 5-7 7 7 7", play:"M6 4v16l13-8z",
  zoom:"M16 16l5 5M10 17a7 7 0 1 0 0-14 7 7 0 1 0 0 14M7 10h6M10 7v6",
  upload:"M12 15V3m-5 5 5-5 5 5M4 15v5h16v-5", save:"M12 3v12l5-5m-5 5-5-5M4 15v5h16v-5",
  trash:"M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
  columns:"M3 4h18v16H3zM12 4v16", fit:"M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5",
  edit:"m16 4 4 4L8 20H4v-4ZM13 7l4 4", undo:"M9 4 3 10l6 6M3 10h12a6 6 0 0 1 0 12"
};
for (const b of all("[data-icon]")) {
  b.insertAdjacentHTML("afterbegin", '<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="'+ symbols[b.dataset.icon] +'"/></svg>');
}
const project = JSON.parse($("project").textContent);
const names = {ball:"高尔夫球",grass:"草地",paving:"人工铺面",curb:"实体路沿",flagstick:"旗杆及旗面",stake:"标桩"};
const colors = {ball:"#ffd425",grass:"#38c168",paving:"#058ad1",curb:"#ff722b",flagstick:"#b563fc",stake:"#ee3b62"};
const checks = {ball:"对照球边缘，避开白鞋、反光和球下的阴影。",grass:"核对草地与泥土、路沿的边界。",paving:"检查远处铺面、遮挡处和鞋边，补查小球。",curb:"沿实体宽度描边，排除草地。",flagstick:"排查球杆、树枝和广告旗。",stake:"核对是否为球场标桩，排除路牌与树干。"};
const statuses = {pending:"待复核",edited:"待确认",approved:"已确认",negative:"已确认无目标",skip:"已跳过"};
const frames = project.clips.flatMap(c => c.frames);
const clipOf = new Map(project.clips.flatMap(c => c.frames.map(f => [f, c])));
const audit=project.audit;
const key = "golfref:review:" + project.id + (audit?.sam?":sam":audit?":audit":"");
const resultFor=f=>audit?.frames[f.id];
const inScope=f=>!audit || $("scope").value==="all" || resultFor(f).route===$("scope").value;
const available=()=>frames.filter(inScope);
const routeName=f=>{
  const r=resultFor(f);
  if(!r)return "";
  if(r.status!=="ok")return r.status==="unsent"?"待请求":"回执异常";
  return r.split!=="train"?"评测集人审":r.route==="auto"?"模型已通过":"待人工核对";
};
const exampleName=audit?"模型建议":"助手修正示例";
const copy = x => JSON.parse(JSON.stringify(x));
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const stamp = t => {
  const ticks=Math.round(t*100);
  return String(Math.floor(ticks/6000)).padStart(2,"0") + ":" + ((ticks%6000)/100).toFixed(2).padStart(5,"0");
};
let review = {version:1, project:project.id, purpose:"review", frames:{}, speech:{}};
let frame, clip, current, guide, mode, chosen, focusOverride, view, draw, drag, toastTimer;
let historyStack = [];
const stage = $("stage"), photo = $("photo"), svg = $("geometry"), v = $("video");
const shapes = () => mode === "sam" ? guide.sam : mode === "example" ? guide.example : mode === "edit" ? current.shapes : frame.auto;
const getStatus = f => review.frames[f.id]?.status || "pending";
const confirmed = f => ["approved","negative"].includes(getStatus(f));
function notify(msg) {
  clearTimeout(toastTimer);
  $("toast").textContent = msg;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => $("toast").hidden = true, 3800);
}
function ask(title, detail, yes, action) {
  $("question").textContent=title; $("explain").textContent=detail;
  $("accept").textContent=yes;
  $("accept").onclick=() => { $("decision").close(); action(); };
  $("decision").showModal();
}
function persist() {
  review.frames[frame.id]=current;
  try {
    localStorage.setItem(key,JSON.stringify(review));
    $("saveState").textContent="已暂存本机 · 保存复核可下载 JSON";
  } catch {
    $("saveState").textContent="本机暂存失败，请下载复核文件";
    notify("当前改动只在页面中，请及时保存复核文件");
  }
}
function restore(obj) {
  if (obj.version !== 1 || obj.project !== project.id || obj.purpose !== "review" ||
      !obj.frames || !obj.speech || typeof obj.speech !== "object") throw Error();
  const found = new Map(frames.map(f => [f.id, f]));
  for (const [id, record] of Object.entries(obj.frames)) {
    const f=found.get(id);
    if (!f || !Object.hasOwn(statuses,record.status) || !Array.isArray(record.shapes)) throw Error();
    for (const s of record.shapes) {
      if (!project.labels.includes(s.label) || !Array.isArray(s.points) || s.points.length < 3 ||
          !s.points.every(p => Array.isArray(p) && p.length===2 &&
             p.every((x,k) => Number.isFinite(x) && x>=0 && x<=(k ? f.h : f.w)))) throw Error();
    }
    if ((record.status==="negative" && record.shapes.length) ||
        (record.status==="approved" && !record.shapes.length)) throw Error();
  }
  return obj;
}
$("title").textContent=project.title;
document.title=project.title + " · GolfRef 标注复核";
for (const id of ["relabel","category"]) {
  for (const label of project.labels) $(id).add(new Option(names[label],label));
}
for (const [n,c] of project.clips.entries()) {
  $("clips").add(new Option("视频 " + c.index + " · " + c.duration.toFixed(2)+" 秒", n));
}
$("clips").hidden = project.clips.length === 1;
if(audit){
  $("scope").hidden=false;
  const n=frames.filter(f=>resultFor(f).route==="auto").length;
  $("scope").add(new Option("人工队列 · "+(frames.length-n),"human"));
  $("scope").add(new Option("模型通过 · "+n,"auto"));
  $("scope").add(new Option("全部画面 · "+frames.length,"all"));
  $("scope").options[0].disabled=n===frames.length;
  $("scope").options[1].disabled=!n;
  $("scope").value=n===frames.length?"auto":"human";
  $("scope").onchange=()=>load(available()[0]);
  document.querySelector('[data-mode="example"]').textContent=exampleName;
  $("adopt").textContent="复制模型建议到草稿";
  $("modelReview").hidden=false;
}
function queue() {
  const total = frames.filter(confirmed).length;
  $("progress").textContent="已确认 " + total + " / " + frames.length;
  $("status").textContent=statuses[current.status] + " · " + clip.frames.filter(confirmed).length + "/" + clip.frames.length + " 帧";
  $("total").textContent=clip.frames.filter(inScope).length+" 帧";
  if(audit){
    $("progress").textContent="模型通过 "+(audit.stats.auto||0)+" · 人工已确认 "+total;
    $("status").textContent=current.status==="pending"?routeName(frame):statuses[current.status];
    for(const [i,c] of project.clips.entries())$("clips").options[i].disabled=!c.frames.some(inScope);
  }
  $("info").textContent=clip.duration.toFixed(2)+" 秒 · 已扫描 " + clip.scanned + (clip.scanned===clip.decoded ? "" : "/"+clip.decoded) + " 帧";
  $("clips").value=project.clips.indexOf(clip);
  $("movie").disabled=!clip.preview && !clip.asr.text;
  if ($("frames").dataset.clip !== clip.sha256) {
    $("frames").dataset.clip=clip.sha256;
    $("frames").replaceChildren();
    for(const f of clip.frames) {
      const b=make("button"), img=make("img"), desc=make("span");
      img.alt=""; img.src=f.image; img.loading="lazy";
      desc.append(make("strong",stamp(f.time)),make("small"));
      b.append(img,desc,make("i")); b.id="q"+f.id;
      b.onclick=()=>load(f);
      $("frames").append(b);
    }
  }
  for(const f of clip.frames) {
    const b=$("q"+f.id), status=getStatus(f);
    b.hidden=!inScope(f);
    b.setAttribute("aria-current", f===frame);
    b.title="第 " + f.index + " 帧 · " + f.reason + " · " + statuses[status];
    b.querySelector("small").textContent=status==="pending" ?
      (resultFor(f)?.sam?.length ? "可选描边 · "+resultFor(f).sam.length : routeName(f) || project.guide?.frames[f.id]?.tag || f.reason) : statuses[status];
    b.querySelector("i").className="dot " + (status==="pending" && resultFor(f)?.route==="auto"?"machine":status);
  }
}
function auditGuide(f){
  const r=resultFor(f);
  $("modelReview").dataset.route=r.route;
  $("route").textContent=routeName(f);
  $("split").textContent={train:"训练集",val:"验证集",test:"测试集"}[r.split];
  const stat=audit.stats;
  $("usage").textContent=r.usage ?
    "本帧输入 "+r.usage.prompt_tokens+"、输出 "+r.usage.completion_tokens+" token，耗时 "+r.seconds+" 秒，按标价 ¥"+(r.costMicroCNY/1e6).toFixed(6) :
    (r.status==="unsent"?"本帧未发送。":"本帧实际用量未知，请核对账单。");
  $("batchUsage").textContent=audit.model+" · 北京区 · "+
    (stat.requests?"已取得 "+(stat.metered||0)+"/"+stat.requests+" 次用量，按标价合计 ¥"+stat.cnyAtListPrice.toFixed(6)+"，实际扣费以账单为准。":
      "尚无云端费用。全批保守预留 ¥"+audit.reserveCNY.toFixed(6)+"。");
  $("opinion").textContent=r.status==="ok"?r.summary:r.status==="unsent"?
    "只有视觉预标，尚无多模态模型结论。":"本帧不能自动通过，请核实原图与预标。";
  const issues=r.status==="ok"?[...r.issues]:[];
  if(r.samFailed)issues.push(r.samFailed.map(k=>names[k]).join("、")+"未生成有效的 SAM 轮廓，需手动核对。");
  $("issues").replaceChildren(...issues.map(x=>make("li",x)));
  if(r.sam) $("suggestions").before($("issues"));
  else $("explanations").before($("issues"));
  $("explanations").open=false;
  $("explanations").hidden=!r.items.length && !(r.sam && issues.length);
  $("explanations").querySelector("summary").textContent=r.sam?"百炼疑点与逐项意见":"逐项意见";
  const acts={keep:"保留",delete:"删除",relabel:"换类",replace:"重画",add:"补标",uncertain:"待查"};
  $("suggestions").replaceChildren(...r.items.map(i=>make("p",
    (i.id?"#"+i.id+" ":"")+acts[i.action]+" "+names[i.label]+" · "+i.reason)));
  if(r.status!=="ok")return {};
  const item=r.items.find(i=>i.action!=="keep" && i.id) || r.items[0];
  const small=r.shapes.find(s=>s.label==="ball" && s.score==null);
  let focus;
  if(small){
    const rect=box(small);
    focus={x:rect.x,y:rect.y,size:Math.max(72,Math.max(rect.w,rect.h)*6)};
  }
  return {example:r.shapes,sam:r.sam,index:item?.id?item.id-1:0,focus,note:r.summary,tag:routeName(f)};
}
function load(f, force=false) {
  if(draw && !force) {notify("先完成或取消当前轮廓");return;}
  const previous = clip;
  frame=f; clip=clipOf.get(frame);
  guide=audit?auditGuide(f):project.guide?.frames[frame.id] || {};
  current=review.frames[f.id] || {status:"pending",shapes:copy(f.auto),comment:""};
  historyStack=[]; draw=null; drag=null;
  mode=current.status==="pending" ? (guide.sam ? "sam" : "auto") : "edit";
  chosen=mode==="auto" ? guide.index ?? 0 : 0;
  focusOverride=mode==="auto" ? guide.focus : null;
  $("clock").textContent=stamp(frame.time);
  $("frameNo").textContent="第 " + frame.index + " 帧";
  $("comment").value=current.comment || "";
  if (clip!==previous && clip.preview) v.src=clip.preview;
  $("corrected").value=review.speech[clip.sha256] ?? "";
  photo.onload=()=>{render(); if ($("compareView").open) comparison();};
  photo.onerror=()=>notify("图片缺失，请将复核页与素材目录放在一起");
  photo.src=frame.image;
  svg.setAttribute("viewBox","0 0 "+frame.w+" "+frame.h);
  fit(); render();
  const target=$("q"+frame.id);
  const container=$("frames");
  const bounds=target.getBoundingClientRect(), rail=container.getBoundingClientRect();
  if (bounds.top < rail.top || bounds.bottom > rail.bottom) container.scrollTop += bounds.top-rail.top-rail.height/2+bounds.height/2;
  if (bounds.left < rail.left || bounds.right > rail.right) container.scrollLeft += bounds.left-rail.left-rail.width/2+bounds.width/2;
}
function box(s) {
  const x=s.points.map(p=>p[0]), y=s.points.map(p=>p[1]);
  const a=Math.min(...x), b=Math.min(...y), w=Math.max(...x)-a, h=Math.max(...y)-b;
  return {x:a+w/2,y:b+h/2,w,h};
}
function focus() {
  if (focusOverride) return focusOverride;
  const s=shapes()[chosen];
  if (!s) return {x:frame.w/2,y:frame.h/2,size:Math.max(frame.w,frame.h)};
  const b=box(s);
  return {...b, size:Math.max(48,Math.max(b.w,b.h)* (s.label==="ball"?4:1.6))};
}
function crop(canvas, items, where) {
  if (!photo.complete || !photo.naturalWidth) return;
  const ctx=canvas.getContext("2d"), W=canvas.width, H=canvas.height;
  const k=Math.max(Math.min(W,H)/where.size,W/frame.w,H/frame.h);
  const dx=clamp(W/2-where.x*k,W-frame.w*k,0), dy=clamp(H/2-where.y*k,H-frame.h*k,0);
  ctx.setTransform(k,0,0,k,dx,dy);
  ctx.drawImage(photo,0,0,frame.w,frame.h);
  ctx.lineJoin="round";
  for (const s of [...items].reverse()) {
    ctx.beginPath();
    for(const [x,y] of s.points)ctx.lineTo(x,y);
    ctx.closePath();ctx.fillStyle=colors[s.label]+"32";ctx.fill();
    ctx.lineWidth=(W/114)/k;ctx.strokeStyle=colors[s.label];ctx.stroke();
  }
}

function fit() {
  const scale=Math.min((stage.clientWidth-12)/frame.w,(stage.clientHeight-16)/frame.h);
  view={scale:Math.max(.01,scale),min:Math.max(.01,scale),cx:frame.w/2,cy:frame.h/2};
  geometry();
}
function zoom(ratio, sx=stage.clientWidth/2, sy=stage.clientHeight/2) {
  const old=view.scale;
  view.scale=clamp(old*ratio,view.min,Math.max(20,view.min*6));
  view.cx+=(sx-stage.clientWidth/2)*(1/old-1/view.scale);
  view.cy+=(sy-stage.clientHeight/2)*(1/old-1/view.scale);
  geometry();
}
function locate() {
  const where=focus();
  view.cx=where.x; view.cy=where.y;
  zoom(Math.min(stage.clientWidth,stage.clientHeight)*.70/where.size/view.scale);
}
function point(ev) {
  const r=$("art").getBoundingClientRect();
  return [clamp(Math.round((ev.clientX-r.left)/view.scale*10)/10,0,frame.w),
          clamp(Math.round((ev.clientY-r.top)/view.scale*10)/10,0,frame.h)];
}
function vector(tag,attrs) {
  const el=document.createElementNS("http://www.w3.org/2000/svg",tag);
  for (const [k,v] of Object.entries(attrs)) el.setAttribute(k,v);
  svg.append(el); return el;
}
function geometry() {
  const s=view.scale, w=stage.clientWidth, h=stage.clientHeight;
  view.cx=clamp(view.cx,0,frame.w); view.cy=clamp(view.cy,0,frame.h);
  const x=w/2-view.cx*s, y=h/2-view.cy*s;
  Object.assign($("art").style,{left:x+"px",top:y+"px",width:frame.w*s+"px",height:frame.h*s+"px"});
  $("fit").textContent=Math.round(s*100)+"%";
  $("locate").lastChild.textContent=s>view.min?"整帧":"定位";
  $("minus").disabled=s<=view.min;
  $("marker").hidden=true;
  svg.replaceChildren();
  if (mode==="raw") return;
  const list=shapes(), order=list.map((item,i)=>({item,i}));
  order.sort((a,b)=>Number(a.i===chosen)-Number(b.i===chosen) || b.i-a.i);
  for(const {item,i} of order) {
    const color=colors[item.label];
    vector("polygon",{points:item.points.join(" "),stroke:color,fill:color,"fill-opacity":item.label==="ball"?.32:.18,
      "stroke-width":(i===chosen?2.3:1.6)/s,"stroke-linejoin":"round","data-shape":i});
  }
  const selected=list[chosen];
  if (selected && !draw && mode==="edit") {
    for(const [i,[a,b]] of selected.points.entries()) {
      vector("circle",{cx:a,cy:b,r:4.4/s,stroke:"#14543e","stroke-width":1.6/s,fill:"#fff",class:"vertex","data-vertex":i});
    }
  }
  if (selected && !draw && !focusOverride && mode!=="edit") {
    const b=box(selected);
    if (Math.max(b.w,b.h)*s < 90) {
      const r=Math.max(17,Math.hypot(b.w,b.h)*s/2+6);
      const xx=x+b.x*s, yy=y+b.y*s;
      vector("circle",{cx:b.x,cy:b.y,r:r/s,fill:"none",stroke:colors[selected.label],"stroke-width":2/s});
      if(xx>0 && xx<w && yy>0 && yy<h) {
        const m=$("marker");m.textContent=names[selected.label];
        m.hidden=false;
        const reverse=xx+r+38+m.offsetWidth > w-4;
        m.classList.toggle("reverse",reverse);
        m.style.left=(reverse?xx-r-38-m.offsetWidth:xx+r+38)+"px";
        m.style.top=yy-m.offsetHeight/2+"px";
      }
    }
  }
  if (draw?.points.length) {
    const pts=draw.points;
    vector("polyline",{points:pts.join(" "),fill:colors[draw.label]+"55",stroke:colors[draw.label],"stroke-width":2/s});
    for(const [a,b] of pts) vector("circle",{cx:a,cy:b,r:4/s,fill:"#fff",stroke:"#162522","stroke-width":1/s});
  }
}
function render() {
  queue();
  const same=JSON.stringify(current.shapes)===JSON.stringify(frame.auto);
  const list=shapes(), selected=list[chosen], editable=(mode==="edit" || (mode==="auto" && same)) && !draw;
  all("[data-mode]").forEach(b=>{
    b.setAttribute("aria-pressed",b.dataset.mode===mode);
    b.hidden=(b.dataset.mode==="example" && !guide.example) || (b.dataset.mode==="sam" && !guide.sam);
    b.disabled=!!draw;
  });
  $("tools").hidden=!!draw;
  $("drawTools").hidden=!draw;
  $("modeHint").hidden=!draw && !["example","edit"].includes(mode) && !(mode==="auto" && !same);
  $("modeHint").textContent=draw ? (draw.circle ? "点球心，再点边缘" : "依次点选边界，完成后闭合") :
    mode==="example" ? exampleName+" · 未经人工确认" : mode==="auto" ? "已修改，请切换到我的标注继续" : "拖动白点调轮廓，双击边线可加点";
  if (draw) {
    $("finish").disabled=draw.points.length<3;
    $("circle").setAttribute("aria-pressed",draw.circle);
    $("polygon").setAttribute("aria-pressed",!draw.circle);
  }
  const where=focus();
  crop($("rawCrop"),[],where);
  crop($("outCrop"),mode==="sam" ? [selected] : list,where);
  const layer = mode==="sam"?"SAM 描边":mode==="example"?exampleName:mode==="edit"?"我的标注":"机器预标";
  $("outLabel").textContent=layer;
  const dims=selected && !focusOverride ? box(selected) : null;
  $("focusTitle").textContent=dims ? names[selected.label]+" · "+Math.round(dims.w)+" × "+Math.round(dims.h)+" px" : "局部对照";
  const showNote=!audit && guide.note && mode!=="edit" && (focusOverride || chosen===(guide.index??0) || mode==="example");
  $("sourceHint").hidden=!showNote;
  $("guidance").textContent=showNote ? guide.note :
    selected ? checks[selected.label] : "未找到轮廓。请检查整帧，画面不清可跳过。";
  $("adopt").hidden=mode!=="example";
  $("useSam").hidden=mode!=="sam";
  if(mode==="sam"){
    const target=samTarget(selected);
    $("useSam").disabled=target<0;
    $("useSam").textContent=target<0?"已在草稿中或目标已改动":(selected.sourceId?"替换":"补入")+names[selected.label]+"轮廓";
    $("guidance").textContent="只显示候选轮廓。"+checks[selected.label];
  }
  $("labelTitle").textContent=mode==="sam"?"可选轮廓":mode==="example"?exampleName:mode==="edit"?"我的轮廓":"预标轮廓";
  $("num").textContent=list.length+" 个";
  $("objects").replaceChildren();
  list.forEach((s,i)=>{
    const b=make("button"),swatch=make("i");
    swatch.style.backgroundColor=colors[s.label];
    b.append(swatch,make("span",names[s.label]),make("small",
      mode==="sam" ? (s.sourceId?"重画 #"+s.sourceId:"补漏") : s.score!=null ? "模型分 "+s.score.toFixed(2) : mode==="example"?exampleName:"已编辑"));
    b.setAttribute("aria-pressed",i===chosen && !focusOverride);
    b.disabled=!!draw;
    b.onclick=()=>{
      if (mode==="raw")mode="auto";
      chosen=i;focusOverride=null;
      if(view.scale>view.min)locate();
      render();
    };
    $("objects").append(b);
  });
  if(!list.length)$("objects").append(make("p","暂无轮廓，请查漏。"));
  $("actions").hidden=!selected || !editable || !!focusOverride;
  $("editing").hidden=!!draw || mode!=="edit";
  $("add").disabled=!editable;
  $("undo").disabled=!historyStack.length;
  $("revert").disabled=same;
  $("relabel").value=selected?.label || "ball";
  $("approve").disabled=!editable;
  $("approve").textContent=current.shapes.length?"确认本帧 →":"确认无目标";
  $("skip").disabled=!!draw;
  $("compare").disabled=!!draw;
  $("locate").disabled=!!draw;
  $("clips").disabled=!!draw;
  $("scope").disabled=!!draw;
  $("save").disabled=$("import").disabled=!!draw;
  geometry();
}
function compareMode(m) {
  if (draw) return;
  if (m==="example" && !guide.example) return;
  mode=m;
  chosen=mode==="edit" || mode==="sam"?0:guide.index??0;
  focusOverride=mode==="edit" || mode==="sam"?null:guide.focus;
  render();
}
all("[data-mode]").forEach(b=>b.onclick=()=>compareMode(b.dataset.mode));
function comparison() {
  const area=mode==="sam"?focus():guide.focus || (guide.index!=null && frame.auto[guide.index] ?
    (()=>{const a=box(frame.auto[guide.index]);return {...a,size:Math.max(50,Math.max(a.w,a.h)*2.4)};})() : focus());
  const third=guide.example ? [exampleName,guide.example] : ["我的标注",current.shapes];
  $("compareTitle").textContent=stamp(frame.time)+" · "+(guide.tag || "局部对照");
  $("triptych").replaceChildren();
  const layers=mode==="sam"?[["原图",[]],["百炼建议",guide.example],["SAM 描边",[guide.sam[chosen]]]]:
    [["原图",[]],["机器预标",frame.auto],third];
  for(const [title,values] of layers) {
    const fig=make("figure"),canvas=make("canvas");
    canvas.width=650;canvas.height=560;crop(canvas,values,area);
    fig.append(canvas,make("figcaption",title));$("triptych").append(fig);
  }
  $("compareNote").textContent=guide.note || $("guidance").textContent;
  $("prev").disabled=frame===available()[0];$("next").disabled=frame===available().at(-1);
}
$("compare").onclick=()=>{comparison();$("compareView").showModal();};
$("prev").onclick=()=>load(available()[available().indexOf(frame)-1]);
$("next").onclick=()=>load(available()[available().indexOf(frame)+1]);
$("movie").onclick=()=>{
  $("preview").showModal();
  v.hidden=!clip.preview;
  if (clip.preview) v.currentTime=Math.max(0,frame.time-.6);
  $("speech").textContent=clip.asr.text || clip.asr.state;
  $("transcriptTitle").textContent=clip.asr.text ? "自动转写 · 仅辅助选帧" : "语音状态";
};
$("preview").onclose=()=>v.pause();
$("corrected").oninput=e=>{review.speech[clip.sha256]=e.target.value;persist();};
$("comment").oninput=e=>{current.comment=e.target.value;persist();};
all(".close").forEach(b=>b.onclick=()=>b.closest("dialog").close());
$("clips").onchange=e=>load(project.clips[+e.target.value].frames.find(inScope));
$("plus").onclick=()=>zoom(1.65);
$("minus").onclick=()=>zoom(1/1.65);
$("fit").onclick=$("reset").onclick=fit;
$("locate").onclick=()=>view.scale>view.min?fit():locate();
stage.addEventListener("wheel",e=>{
  e.preventDefault();
  const b=stage.getBoundingClientRect();
  zoom(Math.exp(-e.deltaY*.002),e.clientX-b.left,e.clientY-b.top);
},{passive:false});

function remember() {
  historyStack.push(copy(current.shapes));
  if (historyStack.length>45) historyStack.shift();
}
function edited() {
  mode="edit";focusOverride=null;current.status="edited";
  chosen=clamp(chosen,0,Math.max(0,current.shapes.length-1));persist();render();
}
function modify(action) {
  remember();action();edited();
}
function addVertex(p) {
  if(draw.circle && draw.points.length) {
    const [cx,cy]=draw.points[0], r=Math.hypot(cx-p[0],cy-p[1]);
    if(r<1 || cx-r<0 || cy-r<0 || cx+r>frame.w || cy+r>frame.h) {
      notify("圆形过小或超出画面，请重选边缘。遮挡时可改用多边形。");return;
    }
    draw.points=Array.from({length:20},(_,i)=>{
      const a=i*Math.PI/10;
      return [cx+r*Math.cos(a),cy+r*Math.sin(a)].map(a=>Math.round(a*100)/100);
    });
    finish();return;
  }
  draw.points.push(p);render();
}
stage.onpointerdown=e=>{
  if (e.button!==0 || e.target.closest("button,select,#drawTools,#tools")) return;
  const a=e.target.dataset.vertex;
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,cx:view.cx,cy:view.cy,vertex:a,
        shape:e.target.dataset.shape,moved:false};
  stage.setPointerCapture(e.pointerId);
};
stage.onpointermove=e=>{
  if(!drag || drag.id!==e.pointerId)return;
  const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
  if (!drag.moved && Math.hypot(dx,dy)<3)return;
  if(drag.vertex!==undefined) {
    if (!drag.moved)remember();
    const s=current.shapes[chosen];
    s.points[drag.vertex]=point(e);delete s.score;delete s.prompt;
  } else {
    view.cx=drag.cx-dx/view.scale;view.cy=drag.cy-dy/view.scale;
  }
  drag.moved=true;geometry();
};
stage.onpointerup=e=>{
  if(!drag || drag.id!==e.pointerId)return;
  const d=drag;drag=null;
  if(d.moved) {
    if(d.vertex!==undefined)edited();
    return;
  }
  if(draw) {addVertex(point(e));return;}
  if(d.shape!==undefined) {chosen=+d.shape;focusOverride=null;render();}
};
stage.onpointercancel=()=>{
  if (drag?.moved && drag.vertex!==undefined)edited();
  drag=null;
};
stage.ondblclick=e=>{
  if(mode!=="edit" || draw || e.target.closest("button,select"))return;
  const idx=e.target.dataset.vertex;
  const s=current.shapes[chosen];if(!s)return;
  const pts=s.points;
  if(idx!==undefined) {
    if (pts.length>3)modify(()=>{pts.splice(+idx,1);delete s.score;delete s.prompt;});
    return;
  }
  const [x,y]=point(e);
  let near=null,dist=10/view.scale;
  pts.forEach(([ax,ay],i)=>{
    const [bx,by]=pts[(i+1)%pts.length];
    const dx=bx-ax,dy=by-ay;
    const t=clamp(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy||1),0,1);
    const d=Math.hypot(x-ax-t*dx,y-ay-t*dy);
    if(d<dist){near=i;dist=d;}
  });
  if(near!==null)modify(()=>{pts.splice(near+1,0,[x,y]);delete s.score;delete s.prompt;});
};
function begin(circle) {
  mode="edit";focusOverride=null;
  draw={label:$("category").value,circle,points:[]};render();
}
function finish() {
  if (!draw || draw.points.length<3)return;
  modify(()=>{
    chosen=current.shapes.push({label:draw.label,points:draw.points})-1;
    draw=null;
  });
}
$("add").onclick=()=>{
  $("category").value="ball";begin(true);
  if(matchMedia("(max-width:720px)").matches)stage.scrollIntoView({block:"center"});
};
$("circle").onclick=()=>begin(true);
$("polygon").onclick=()=>begin(false);
$("finish").onclick=finish;
$("cancel").onclick=()=>{draw=null;render();};
$("category").onchange=()=>begin($("category").value==="ball");
$("change").onclick=()=>{mode="edit";focusOverride=null;locate();render();};
$("relabel").onchange=e=>modify(()=>{
  current.shapes[chosen]={label:e.target.value,points:current.shapes[chosen].points};
});
$("remove").onclick=()=>modify(()=>current.shapes.splice(chosen,1));
$("undo").onclick=()=>{if(historyStack.length){current.shapes=historyStack.pop();edited();}};
$("revert").onclick=()=>modify(()=>{current.shapes=copy(frame.auto);});
// Apply only this object to the draft. Never overwrite another edit or a removed target.
function samTarget(s){
  if(s.sourceId){
    const original=frame.auto[s.sourceId-1];
    return current.shapes.findIndex(o=>o.label===original.label && JSON.stringify(o.points)===JSON.stringify(original.points));
  }
  const b=box(s);
  const exists=current.shapes.some(o=>{
    const a=box(o);
    return o.label===s.label && Math.abs(a.x-b.x)<=a.w/2 && Math.abs(a.y-b.y)<=a.h/2;
  });
  return exists?-1:current.shapes.length;
}
$("useSam").onclick=()=>{
  const s=guide.sam[chosen], target=samTarget(s);
  if(target<0)return;
  modify(()=>{current.shapes[target]={label:s.label,points:copy(s.points)};chosen=target;});
};
$("adopt").onclick=()=>ask("将"+exampleName+"复制到草稿？","会替换本帧当前草稿，请检查轮廓后再确认。","复制到草稿",
  ()=>modify(()=>{current.shapes=copy(guide.example);chosen=0;}));
function complete(status) {
  current.status=status;persist();queue();
  const index=frames.indexOf(frame);
  const other=frames.slice(index+1).concat(frames.slice(0,index))
    .find(f=>inScope(f) && ["pending","edited"].includes(getStatus(f)));
  if(other)load(other);
  else notify("当前队列已处理完，请保存复核文件");
}
$("skip").onclick=()=>{
  if(confirmed(frame))ask("撤回本帧确认？","已绘制的轮廓仍会保留，导出时排除此帧。","跳过",()=>complete("skip"));
  else complete("skip");
};
function goodPolygon(pts) {
  let area=0;
  function side(a,b,c) {return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);}
  for(let i=0;i<pts.length;i++) {
    const a=pts[i],b=pts.at(i-1);
    if(a[0]===b[0] && a[1]===b[1])return false;
    area+=a[0]*b[1]-a[1]*b[0];
    for(let j=i+2;j<pts.length;j++) {
      if(!i && j===pts.length-1)continue;
      const c=pts[j],d=pts[j-1];
      if ([0,1].some(k=>Math.max(a[k],b[k])<Math.min(c[k],d[k]) || Math.max(c[k],d[k])<Math.min(a[k],b[k])))continue;
      if(side(a,b,c)*side(a,b,d)<=0 && side(c,d,a)*side(c,d,b)<=0)return false;
    }
  }
  return Math.abs(area)>=4;
}
$("approve").onclick=()=>{
  const bad=current.shapes.findIndex(s=>!goodPolygon(s.points));
  if(bad!==-1) {
    chosen=bad;mode="edit";render();locate();
    notify("第 "+(bad+1)+" 个轮廓自交、重叠或过小，请修正顶点");return;
  }
  if(current.shapes.length)ask("确认整帧可用于训练？","请核实所有可见球、草地、人工铺面、实体路沿、旗杆和标桩。未画出的区域也会影响训练。","已核对，确认",()=>complete("approved"));
  else ask("确认为负样本？","仅在六个类别均未出现时确认。只有球没入镜、草地或路面仍可见时，请补画或跳过。","六类均无",()=>complete("negative"));
};
$("save").onclick=()=>{
  persist();
  const a=make("a");a.download="review-"+project.id.slice(0,8)+".json";
  a.href=URL.createObjectURL(new Blob([JSON.stringify(review,null,2)],{type:"application/json"}));
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  notify("已请求下载复核 JSON，训练导出只会接收已确认帧");
};
$("import").onclick=()=>$("file").click();
$("file").onchange=async e=>{
  const file=e.target.files[0];if(!file)return;
  try {
    const incoming=restore(JSON.parse(await file.text()));
    ask("载入复核进度？","将替换本机本批次的复核状态，原始机器预标不变。","载入",
      ()=>{review=incoming;load(frame,true);persist();notify("已载入复核记录");});
  } catch {notify("无法读取，请选择本项目下载的人工复核 JSON");}
  e.target.value="";
};
document.addEventListener("keydown",e=>{
  if(document.querySelector("dialog[open]") || e.target.closest("textarea,input,select"))return;
  if(e.key==="Escape" && draw){draw=null;render();}
  if(e.key==="Enter" && draw){e.preventDefault();finish();}
  if((e.ctrlKey||e.metaKey) && e.key.toLowerCase()==="z"){
    e.preventDefault();if(draw){draw.points.pop();render();}else $("undo").click();
  }
  if(!draw && (e.key==="ArrowLeft" || e.key==="ArrowRight")) {
    e.preventDefault();const next=available()[available().indexOf(frame)+(e.key==="ArrowLeft"?-1:1)];
    if(next)load(next);
  }
});
try {
  const raw=localStorage.getItem(key);
  if(raw)review=restore(JSON.parse(raw));
} catch {notify("无法读取本机进度，可导入复核文件");}
const initial=frames.find(f=>f.id===project.guide?.start) ||
  available().find(f=>resultFor(f)?.sam?.some(s=>!s.sourceId) && getStatus(f)==="pending") ||
  available().reduce((best,f)=>(f.hits.ball||0)>(best.hits.ball||0)?f:best);
load(initial);
new ResizeObserver(()=>fit()).observe(stage);
