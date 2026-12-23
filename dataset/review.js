"use strict";
const $ = id => document.getElementById(id);
const all = q => [...document.querySelectorAll(q)];
const make = (tag, text) => {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  return el;
};
const symbols = {
  right:"m9 5 7 7-7 7",redo:"m15 4 6 6-6 6m6-6H9a6 6 0 0 0 0 12",
  restore:"M4 5v6h6M4 11a8.3 8.3 0 1 1 1 6",
  pointer:"M4 3l16 10-7 1.5L10 21Z", note:"M4 4h16v11l-5 5H4zM14 20v-6h6M8 9h8",
  pan:"M6 12V6a1.5 1.5 0 0 1 3 0v5-7a1.5 1.5 0 0 1 3 0v7-6a1.5 1.5 0 0 1 3 0v6-4a1.5 1.5 0 0 1 3 0v7c0 5-2 7-6 7-3 0-5-1-7-4l-3-5c-.7-1.8 1.5-3 4 0z",
  eye:"M2 12Q12-3 22 12 12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
  info:"M12 8v.1M12 11v5M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0",
  target:"M12 2v5m0 10v5M2 12h5m10 0h5M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0",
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
const colors = {ball:"#ffd425",grass:"#66e386",paving:"#65b9ff",curb:"#ff8d42",flagstick:"#b563fc",stake:"#ee3b62"};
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

const copy = x => JSON.parse(JSON.stringify(x));
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const stamp = t => {
  const ticks=Math.round(t*100);
  return String(Math.floor(ticks/6000)).padStart(2,"0") + ":" + ((ticks%6000)/100).toFixed(2).padStart(5,"0");
};
let review = {version:1, project:project.id, purpose:"review", frames:{}, speech:{}};
let frame, clip, current, guide, chosen, view, draw, drag, toastTimer, active, changes=[];
let raw=false, panning=false;
const historyStack=[], future=[];
const stage=$("stage"), photo=$("photo"), svg=$("geometry"), v=$("video");
const sameShape=(a,b)=>a.label===b.label && JSON.stringify(a.points)===JSON.stringify(b.points);
const clean=s=>({label:s.label,points:copy(s.points)});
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
    $("saveState").textContent="已暂存本机";
  } catch {
    $("saveState").textContent="请下载备份";
    notify("当前改动只在页面中，请及时保存复核文件");
  }
}
function restore(obj) {
  if (obj.version !== 1 || obj.project !== project.id || obj.purpose !== "review" ||
      !obj.frames || typeof obj.frames !== "object" || Array.isArray(obj.frames) ||
      !obj.speech || typeof obj.speech !== "object" || Array.isArray(obj.speech)) throw Error();
  const found = new Map(frames.map(f => [f.id, f]));
  for (const [id, record] of Object.entries(obj.frames)) {
    const f=found.get(id);
    if (!f || !Object.hasOwn(statuses,record.status) || !Array.isArray(record.shapes) ||
        (record.handled && (!Array.isArray(record.handled) || !record.handled.every(k=>typeof k==="string")))) throw Error();
    for (const s of record.shapes) {
      if (!project.labels.includes(s.label) || !Array.isArray(s.points) || s.points.length < 3 || s.points.length > 2048 ||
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
  $("scope").add(new Option("人工复核 ("+(frames.length-n)+")","human"));
  $("scope").add(new Option("模型通过 ("+n+")","auto"));
  $("scope").add(new Option("全部画面 ("+frames.length+")","all"));
  $("scope").options[0].disabled=n===frames.length;
  $("scope").options[1].disabled=!n;
  $("scope").value=n===frames.length?"auto":"human";
  $("scope").onchange=()=>load(available()[0]);
  $("modelReview").hidden=false;
}

function queue() {
  const list=available();
  const total=list.filter(confirmed).length;
  $("progress").textContent="已确认 "+total+" / "+list.length;
  $("meter").max=list.length;
  $("meter").value=total;
  $("status").textContent=current.status==="pending" && audit ? routeName(frame) : statuses[current.status];
  $("status").classList.toggle("done",confirmed(frame));
  $("split").textContent={train:"训练集",val:"验证集",test:"测试集"}[clip.split];
  $("duration").textContent=clip.duration.toFixed(1)+" 秒";
  $("total").textContent="第 "+(list.indexOf(frame)+1)+" / "+list.length+" 帧";
  $("info").textContent="第 "+frame.index+" 帧 · "+stamp(frame.time)+" · "+frame.w+" × "+frame.h+
    " px · 已扫描 "+clip.scanned+(clip.scanned===clip.decoded?"":"/"+clip.decoded)+" 帧";
  for(const [i,c] of project.clips.entries())$("clips").options[i].disabled=!c.frames.some(inScope);
  $("clips").value=project.clips.indexOf(clip);
  $("movie").disabled=!!draw || (!clip.preview && !clip.asr.text);
  $("prev").disabled=$("comparePrev").disabled=!!draw || frame===list[0];
  $("next").disabled=$("compareNext").disabled=!!draw || frame===list.at(-1);
  const rail=$("frames");
  if(rail.dataset.clip!==clip.sha256){
    rail.dataset.clip=clip.sha256;
    rail.replaceChildren();
    for(const f of clip.frames){
      const b=make("button"),img=make("img");
      img.alt="";img.src=f.image;img.loading="lazy";
      b.append(img,make("span",stamp(f.time)),make("b"));b.id="q"+f.id;
      b.onclick=()=>load(f);rail.append(b);
    }
  }
  for(const f of clip.frames){
    const b=$("q"+f.id),state=getStatus(f);
    b.hidden=!inScope(f);b.disabled=!!draw;
    b.setAttribute("aria-current",f===frame);
    b.title="第 "+f.index+" 帧 · "+f.reason+" · "+statuses[state];
    b.setAttribute("aria-label",b.title);
    b.dataset.status=state;
    const fRec=review.frames[f.id];
    const hasProp=proposals(f).some(p=>!fRec?.handled?.includes(p.key));
    b.dataset.hasProposal=String(hasProp);
    b.querySelector("b").textContent=confirmed(f)?"✓":state==="skip"?"–":state==="edited"?"✎":"";
  }
  const tile=$("q"+frame.id);
  const bounds=tile.getBoundingClientRect(), track=rail.getBoundingClientRect();
  if(bounds.left<track.left+2 || bounds.right>track.right-2)
    rail.scrollLeft+=bounds.left-track.left-track.width/2+bounds.width/2;
}

function details(f) {
  const r=resultFor(f);
  if(!r)return;
  $("route").textContent=routeName(f);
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
  const acts={keep:"保留",delete:"删除",relabel:"换类",replace:"重画",add:"补标",uncertain:"待查"};
  $("suggestions").replaceChildren(...r.items.map(i=>make("p",
    (i.id?"#"+i.id+" ":"")+acts[i.action]+" "+names[i.label]+" · "+i.reason)));
  $("samUsage").textContent=audit.sam ? "本地 "+audit.sam.model+" · "+audit.sam.proposals+" 个候选轮廓 · "+audit.sam.seconds+" 秒" : "";
  $("bill").open=false;
}

function box(s) {
  const x=s.points.map(p=>p[0]), y=s.points.map(p=>p[1]);
  const a=Math.min(...x), b=Math.min(...y), w=Math.max(...x)-a, h=Math.max(...y)-b;
  return {x:a+w/2,y:b+h/2,w,h};
}
// The audit stores the final list in original order, excluding definite deletions,
// followed by additions. Match by original ID, never by the current draft position.
function proposals(f) {
  const r=resultFor(f);
  if(r?.status!=="ok")return [];
  const out=[];
  function add(id,action,shape,reason,source) {
    const key=[source,id,action,shape.label,out.length].join("/");
    out.push({id,action,shape,reason,source,key});
  }
  for(const shape of r.sam||[]){
    add(shape.sourceId,shape.sourceId?"replace":"add",shape,checks[shape.label],"SAM 描边");
  }
  const deleted=new Set(r.items.filter(i=>i.action==="delete" && i.certain).map(i=>i.id));
  let pos=0;
  const revised=f.auto.map((s,i)=>deleted.has(i+1)?null:r.shapes[pos++]);
  for(const i of r.items){
    if(i.invalid)continue;
    const orig=f.auto[i.id-1];
    if(i.action==="delete" && i.certain) {
      add(i.id,i.action,orig,i.reason,"模型建议");
    } else if(["add","replace","relabel"].includes(i.action)){
      const shape=i.id?revised[i.id-1]:r.shapes[pos++];
      if(!shape || (orig && sameShape(orig,shape)))continue;
      if(out.some(c=>c.id===i.id && (i.id || (c.shape.label===i.label &&
        JSON.stringify(c.shape.box)===JSON.stringify(i.bounds)))))continue;
      add(i.id,i.action,shape,i.reason || checks[i.label],"模型建议");
    }
  }
  return out.sort((a,b)=>Number(b.shape.label==="ball")-Number(a.shape.label==="ball"));
}
function target(c){
  if(c.id)return current.shapes.findIndex(o=>sameShape(o,frame.auto[c.id-1]));
  const b=box(c.shape);
  const exists=current.shapes.some(o=>{
    const a=box(o);
    return o.label===c.shape.label && Math.abs(a.x-b.x)<=a.w/2 && Math.abs(a.y-b.y)<=a.h/2;
  });
  return exists?-1:current.shapes.length;
}
function pending(){
  return changes.filter(c=>!current.handled?.includes(c.key) && target(c)>=0);
}
function load(f,restoreView=null) {
  if(!f || drag)return;
  if(draw){notify("请先完成或取消补画");return;}
  const previous=clip;
  frame=f;clip=clipOf.get(f);
  current=review.frames[f.id] || {status:"pending",shapes:copy(f.auto),comment:""};
  guide=project.guide?.frames[f.id] || {};
  changes=proposals(f);
  chosen=-1;active=null;panning=false;
  if(!confirmed(f))active=pending()[0] || null;
  if(!active && !guide.focus){
    chosen=current.shapes.findIndex(s=>s.label==="ball");
    if(chosen<0 && guide.index!=null && current.shapes[guide.index])chosen=guide.index;
  }
  $("clock").textContent=stamp(f.time);
  $("frameNo").textContent="第 "+f.index+" 帧";
  $("comment").value=current.comment || "";
  $("corrected").value=review.speech[clip.sha256] ?? "";
  if(previous!==clip){
    if(clip.preview)v.src=clip.preview;
    else v.removeAttribute("src");
  }
  photo.onload=()=>{if($("compareView").open)comparison();};
  photo.onerror=()=>notify("图片缺失，请将复核页与素材目录放在一起");
  photo.src=$("whole").src=f.image;
  svg.setAttribute("viewBox","0 0 "+f.w+" "+f.h);
  details(f);
  view={scale:minimum(),cx:frame.w/2,cy:frame.h/2};
  if(restoreView) {
    view=copy(restoreView.view);chosen=restoreView.chosen;
    active=pending().find(c=>c.key===restoreView.active);
  } else if(active || guide.focus || current.shapes[chosen]?.label==="ball")locate();
  render();
  document.querySelector(".sheet").scrollTop=0;
}

function pointOfInterest(){
  const selected=active?.shape || current.shapes[chosen];
  if(selected)return {...box(selected),label:selected.label};
  if(guide.focus)return {...guide.focus,w:guide.focus.size,h:guide.focus.size};
  return {x:frame.w/2,y:frame.h/2,w:frame.w,h:frame.h};
}
function minimum(){return Math.max(.01,Math.min(stage.clientWidth/frame.w,stage.clientHeight/frame.h));}
function fit(){
  view={scale:minimum(),cx:frame.w/2,cy:frame.h/2};
  geometry();
}
function zoom(ratio,sx=stage.clientWidth/2,sy=stage.clientHeight/2){
  const old=view.scale;
  view.scale=clamp(old*ratio,minimum(),Math.max(25,minimum()*6));
  view.cx+=(sx-stage.clientWidth/2)*(1/old-1/view.scale);
  view.cy+=(sy-stage.clientHeight/2)*(1/old-1/view.scale);
  geometry();
}
function locate(){
  const b=pointOfInterest();
  const w=stage.clientWidth,h=stage.clientHeight;
  const k=b.label==="ball"?Math.min(42,Math.min(w,h)/12)/Math.max(4,b.w,b.h):Math.min(w/b.w,h/b.h)*.78;
  view={scale:clamp(k,minimum(),25),cx:b.x,cy:b.y};
  geometry();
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


function drawMap(w,h,s) {
  const map=$("map"),area=$("overview"),marks=$("mapMarks");
  const maxHeight=matchMedia("(max-width:960px)").matches ? 170 :
    Math.max(50,area.parentNode.clientHeight-198);
  const width=Math.min(area.clientWidth,maxHeight*frame.w/frame.h);
  map.style.width=width+"px";map.style.height=width*frame.h/frame.w+"px";
  const bw=Math.min(w/s,frame.w),bh=Math.min(h/s,frame.h);
  $("window").hidden=bw===frame.w && bh===frame.h;
  Object.assign($("window").style,{
    left:100*(view.cx-bw/2)/frame.w+"%",top:100*(view.cy-bh/2)/frame.h+"%",
    width:100*bw/frame.w+"%",height:100*bh/frame.h+"%"
  });
  if(marks){
    marks.setAttribute("viewBox","0 0 "+frame.w+" "+frame.h);
    marks.replaceChildren();
    if(!raw){
      const r=Math.max(frame.w,frame.h)*0.018;
      for(const item of current.shapes){
        const b=box(item);
        const c=document.createElementNS("http://www.w3.org/2000/svg","circle");
        c.setAttribute("cx",b.x);c.setAttribute("cy",b.y);c.setAttribute("r",r);
        c.setAttribute("fill",colors[item.label]);c.setAttribute("fill-opacity",".75");
        c.setAttribute("stroke","#121210");c.setAttribute("stroke-width",r*0.35);
        marks.append(c);
      }
      if(active){
        const b=box(active.shape);
        const ring=document.createElementNS("http://www.w3.org/2000/svg","circle");
        ring.setAttribute("cx",b.x);ring.setAttribute("cy",b.y);ring.setAttribute("r",r*1.85);
        ring.setAttribute("fill","none");ring.setAttribute("stroke","#fd7106");ring.setAttribute("stroke-width",r*0.55);
        marks.append(ring);
      }
    }
  }
}
function geometry(preview=null){
  const w=stage.clientWidth,h=stage.clientHeight;
  const s=view.scale=Math.max(minimum(),view.scale);
  const dx=Math.min(w/s,frame.w)/2,dy=Math.min(h/s,frame.h)/2;
  view.cx=clamp(view.cx,dx,frame.w-dx);view.cy=clamp(view.cy,dy,frame.h-dy);
  const x=w/2-view.cx*s,y=h/2-view.cy*s;
  Object.assign($("art").style,{left:x+"px",top:y+"px",width:frame.w*s+"px",height:frame.h*s+"px"});
  $("fit").textContent=Math.round(s*100)+"%";
  $("minus").disabled=s<=minimum();
  $("plus").disabled=s>=Math.max(25,minimum()*6);
  drawMap(w,h,s);
  $("marker").hidden=true;
  $("hint").hidden=!draw && !raw && !panning;
  $("hint").textContent=raw?"原图":draw?(draw.circle?(draw.points.length?"再点一次球的边缘":"点击球心，再点边缘"):
    "沿边界点选，完成后闭合"):"拖动查看画面";
  stage.dataset.tool=draw?"draw":panning?"pan":"edit";
  svg.replaceChildren();
  if(raw)return;
  const order=current.shapes.map((item,i)=>({item,i})).sort((a,b)=>
    Number(a.i===chosen)-Number(b.i===chosen) || Number(a.item.label==="ball")-Number(b.item.label==="ball") || b.i-a.i);
  if(active && !draw)order.push({item:active.shape,i:-1});
  const hasFocus=(active || chosen>=0) && !draw;
  for(const {item:original,i} of order){
    if(draw?.replace===i)continue;
    const proposed=i===-1;
    const selected=(proposed || chosen===i) && !draw;
    const item=(selected && preview) || original;
    const deletion=proposed && active.action==="delete";
    const color=deletion?"#ff6b78":colors[item.label];
    const attrs={points:item.points.join(" "),stroke:color,fill:color,
      "stroke-opacity":selected?1:hasFocus?.46:.88,
      "fill-opacity":selected ? .1 : hasFocus ? .02 : .04,
      "stroke-width":(selected?2.2:1.5)/s,"data-shape":i};
    if(proposed)attrs["stroke-dasharray"]=6/s+" "+3/s;
    vector("polygon",attrs);
    if(!selected)continue;
    const b=box(item),small=Math.max(b.w,b.h)*s<120;
    const handles=!(panning || deletion);
    if(item.label==="ball" && handles){
      const radius=Math.max(b.w,b.h)*s/2;
      const offset=Math.max(18,radius+4);
      vector("circle",{cx:b.x,cy:b.y,r:Math.max(12,radius)/s,fill:"transparent",class:"ball","data-move":"ball"});
      vector("circle",{cx:b.x,cy:b.y,r:3.6/s,fill:"#fff",stroke:"#2a281e","stroke-width":1.4/s,class:"ball","data-move":"ball"});
      vector("circle",{cx:b.x+offset/s,cy:b.y,r:6/s,fill:color,stroke:"#282524","stroke-width":1.6/s,
        class:"radius","data-move":"radius"});
    } else if(handles) {
      vector("polygon",{points:item.points.join(" "),stroke:"transparent","stroke-width":13/s,
        fill:"none",class:"edge","data-edge":i});
      for(const [n,[a,b]] of item.points.entries()){
        vector("circle",{cx:a,cy:b,r:4/s,fill:"#fff",stroke:"#1d282d","stroke-width":1.4/s,
          class:"vertex","data-vertex":n});
      }
    }
    if(small){
      const mx=x+b.x*s,my=y+(b.y-b.h/2)*s-18;
      const marker=$("marker");
      marker.textContent=(proposed?(deletion?"建议删除":active.id?"建议修正":"建议补标"):"")+names[item.label];
      marker.style.setProperty("--color",color);
      marker.hidden=mx<0 || mx>w || my<0 || my>h;
      marker.style.left=clamp(mx,72,w-72)+"px";
      marker.style.top=Math.max(35,my)+"px";
    }
  }
  if(draw?.points.length){
    const pts=draw.points;
    vector("polyline",{points:pts.join(" "),fill:colors[draw.label]+"35",stroke:colors[draw.label],"stroke-width":2/s});
    for(const [a,b] of pts)vector("circle",{cx:a,cy:b,r:4/s,fill:"#fff",stroke:"#162522","stroke-width":1/s});
  }
}
function showProposal(c){
  if(!c || draw || drag)return;
  active=c;chosen=-1;panning=false;locate();render();
}
function select(i,center=true){
  if(draw || drag)return;
  active=null;chosen=i;panning=false;
  if(center)locate();
  render();
}
function renderProposals(){
  const list=pending(),c=active || list[0];
  $("proposals").hidden=!c || !!draw || confirmed(frame);
  if($("proposals").hidden)return;
  const b=box(c.shape),index=list.indexOf(c);
  $("switch").hidden=list.length<2 || !active;
  $("proposal").hidden=!active;
  $("resume").hidden=!!active;
  $("position").textContent=(index+1)+" / "+list.length;
  $("before").onclick=()=>showProposal(list[(index+list.length-1)%list.length]);
  $("after").onclick=()=>showProposal(list[(index+1)%list.length]);
  $("proposalSource").textContent=active?c.source:"";
  $("action").textContent=({add:"补标",delete:"删除",replace:"修正",relabel:"改为"})[c.action]+names[c.shape.label];
  $("resume").textContent="查看建议 · "+$("action").textContent+"  →";
  $("resume").onclick=()=>showProposal(c);
  $("dims").textContent=Math.round(b.w)+" × "+Math.round(b.h)+" px";
  $("showProposal").style.setProperty("--color",colors[c.shape.label]);
  $("showProposal").onclick=()=>showProposal(c);
  $("reason").textContent=c.reason;
  $("proposalHelp").textContent=c.action==="delete"?"采纳会从草稿中移除这个轮廓。":
    c.shape.label==="ball"?"拖球心移动，拉黄点缩放。拖动即采纳。":"拖边线或白点修正，拖动即采纳。";
  $("apply").onclick=()=>modify(()=>adopt(c));
  $("ignore").onclick=()=>modify(()=>{
    (current.handled??=[]).push(c.key);
    if(active){active=pending()[0] || null;if(active)locate();else fit();}
  });
}
function render(){
  queue();
  renderProposals();
  const list=current.shapes,selected=list[chosen];
  $("guide").hidden=!guide.note && !guide.example;
  $("guidance").textContent=guide.note || "";
  $("adopt").hidden=!guide.example;
  $("tools").hidden=!!draw;
  $("drawTools").hidden=!draw;
  $("pointer").setAttribute("aria-pressed",!panning);
  $("pan").setAttribute("aria-pressed",panning);
  $("raw").setAttribute("aria-pressed",raw);
  if(draw){
    $("finish").disabled=draw.points.length<3;
    $("backPoint").disabled=!draw.points.length;
    $("circle").setAttribute("aria-pressed",draw.circle);
    $("polygon").setAttribute("aria-pressed",!draw.circle);
  }
  $("num").textContent=list.length+" 个轮廓";
  $("objects").replaceChildren();
  list.forEach((s,i)=>{
    const b=make("button"),swatch=make("b");
    swatch.className="dot";swatch.style.backgroundColor=colors[s.label];
    const bounds=box(s);
    b.append(swatch,make("span",names[s.label]),make("small",s.label==="ball" ?
      Math.round(bounds.w)+" × "+Math.round(bounds.h)+" px":s.points.length+" 个点"));
    b.setAttribute("aria-pressed",i===chosen);
    b.disabled=!!draw;
    b.onclick=()=>select(i);
    $("objects").append(b);
  });
  if(!list.length)$("objects").append(make("p","暂无轮廓，请检查遗漏。"));
  $("actions").hidden=!selected || !!draw;
  $("relabel").value=selected?.label || "ball";
  $("editHelp").hidden=!selected || !!draw;
  $("editHelp").textContent=selected?.label==="ball"?"拖球心移动，拉黄点调整大小。":"拖边或白点调整。双击边线加点，双击白点删点。";
  const missing=(resultFor(frame)?.present || []).filter(label=>
    !list.some(s=>s.label===label) && !pending().some(c=>c.shape.label===label && c.action==="add"));
  $("missing").hidden=!missing.length || !!draw || confirmed(frame);
  $("missing").textContent="可能漏标";
  for(const label of missing){
    const b=make("button","＋ "+names[label]);
    b.onclick=()=>add(label,true);
    $("missing").append(b);
  }
  $("undo").disabled=!historyStack.length;
  $("redo").disabled=!future.length;
  $("note").classList.toggle("filled",!!current.comment);
  $("revert").disabled=!!draw || (!current.handled?.length && JSON.stringify(list)===JSON.stringify(frame.auto));
  $("approveText").textContent=confirmed(frame)?"撤回确认":list.length?"确认并下一帧":"确认无目标";
  for(const id of ["approve","skip","compare","clips","scope","save","import","adopt"])$(id).disabled=!!draw;
  geometry();
}

// A history entry covers one operation on one frame, including advancing the queue.
function snapshot(){
  return {f:frame,record:copy(current),view:copy(view),chosen,active:active?.key};
}
function remember(){
  historyStack.push(snapshot());
  if(historyStack.length>60)historyStack.shift();
  future.length=0;
}
function replay(from,to){
  if(!from.length || drag || draw)return;
  const snap=from.pop(),f=snap.f;
  const now=review.frames[f.id];
  // On undo after auto-advance, keep redo tied to the frame that changed.
  const inverse=f===frame?snapshot():{...snap,record:copy(now),active:null,chosen:-1};
  to.push(inverse);
  snap.record.comment=now?.comment || "";
  review.frames[f.id]=snap.record;
  if(!inScope(f))$("scope").value="all";
  load(f,snap);persist();
}
function edited(){
  current.status="edited";
  if(chosen>=current.shapes.length)chosen=current.shapes.length-1;
  persist();render();
}
function modify(action){
  if(drag || raw)return;
  remember();action();edited();
}
function adopt(c){
  const i=target(c);
  if(i<0)return;
  (current.handled??=[]).push(c.key);
  if(c.action==="delete"){
    current.shapes.splice(i,1);
    chosen=-1;
  }else{
    current.shapes[i]=clean(c.shape);
    chosen=i;
  }
  active=null;
}
$("undo").onclick=()=>replay(historyStack,future);
$("redo").onclick=()=>replay(future,historyStack);
$("revert").onclick=()=>modify(()=>{
  current.shapes=copy(frame.auto);current.handled=[];chosen=-1;active=pending()[0];if(active)locate();else fit();
});
$("adopt").onclick=()=>ask("用示例替换本帧草稿？","原始预标会保留，复制后仍需核对整帧。","复制到草稿",
  ()=>modify(()=>{current.shapes=copy(guide.example);chosen=0;active=null;fit();}));
$("remove").onclick=()=>modify(()=>{current.shapes.splice(chosen,1);chosen=-1;});
$("relabel").onchange=e=>modify(()=>{
  current.shapes[chosen]={label:e.target.value,points:current.shapes[chosen].points};
});


function nearestEdge(pts,[x,y]){
  let edge=0,dist=Infinity;
  pts.forEach(([ax,ay],i)=>{
    const [bx,by]=pts[(i+1)%pts.length],dx=bx-ax,dy=by-ay;
    const t=clamp(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy||1),0,1);
    const d=Math.hypot(x-ax-t*dx,y-ay-t*dy);
    if(d<dist){edge=i;dist=d;}
  });
  return edge;
}
function shifted(pts,indices,dx,dy){
  const selection=indices.map(i=>pts[i]);
  const xs=selection.map(p=>p[0]),ys=selection.map(p=>p[1]);
  dx=clamp(dx,-Math.min(...xs),frame.w-Math.max(...xs));
  dy=clamp(dy,-Math.min(...ys),frame.h-Math.max(...ys));
  return pts.map((p,i)=>indices.includes(i)?[p[0]+dx,p[1]+dy].map(n=>+n.toFixed(2)):p);
}
function moved(d,e){
  const pts=d.start.points,dx=(e.clientX-d.x)/view.scale,dy=(e.clientY-d.y)/view.scale;
  if(d.kind==="radius"){
    const b=box(d.start);
    const k=clamp(1+dx/Math.max(b.w/2,1),2/Math.min(b.w,b.h),
      Math.min(2*Math.min(b.x,frame.w-b.x)/b.w,2*Math.min(b.y,frame.h-b.y)/b.h));
    return pts.map(([x,y])=>[b.x+(x-b.x)*k,b.y+(y-b.y)*k].map(n=>+n.toFixed(2)));
  }
  const indices=d.kind==="ball"?pts.map((_,i)=>i):d.kind==="edge"?[d.index,(d.index+1)%pts.length]:[d.index];
  return shifted(pts,indices,dx,dy);
}
let lastTap;
stage.onpointerdown=e=>{
  if(e.button!==0 || drag || raw)return;
  const data=e.target.dataset;
  const start=active?.shape || current.shapes[chosen];
  const kind=(draw || panning)?null:data.move || (data.vertex!=null?"vertex":data.edge!=null?"edge":null);
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,cx:view.cx,cy:view.cy,kind,start,shape:data.shape,
    index:kind==="edge"?nearestEdge(start.points,point(e)):+data.vertex};
  stage.setPointerCapture(e.pointerId);
};
stage.onpointermove=e=>{
  if(!drag || drag.id!==e.pointerId)return;
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(!drag.moved && Math.hypot(dx,dy)<3)return;
  drag.moved=true;
  if(drag.kind){
    // Preview a drag without changing the draft, so cancellation never saves half an edit.
    geometry({label:drag.start.label,points:moved(drag,e)});
  }else{
    view.cx=drag.cx-dx/view.scale;view.cy=drag.cy-dy/view.scale;geometry();
  }
};
stage.onpointerup=e=>{
  if(!drag || drag.id!==e.pointerId)return;
  const d=drag;drag=null;
  if(d.moved){
    lastTap=null;
    if(d.kind)modify(()=>{
      if(active)adopt(active);
      current.shapes[chosen]={label:d.start.label,points:moved(d,e)};
    });
    return;
  }
  if(panning)return;
  const p=point(e);
  if(draw){
    const rect=photo.getBoundingClientRect();
    if(e.clientX>=rect.left && e.clientX<=rect.right && e.clientY>=rect.top && e.clientY<=rect.bottom)addVertex(p);
    return;
  }
  if(d.kind==="edge" || d.kind==="vertex"){
    const tap={kind:d.kind,index:d.index,shape:d.start,time:e.timeStamp,x:e.clientX,y:e.clientY};
    if(lastTap && lastTap.shape===tap.shape && lastTap.kind===tap.kind && lastTap.index===tap.index &&
       tap.time-lastTap.time<420 && Math.hypot(tap.x-lastTap.x,tap.y-lastTap.y)<8){
      lastTap=null;
      if(d.kind==="vertex" && d.start.points.length<=3){notify("轮廓至少保留三个点");return;}
      modify(()=>{
        if(active)adopt(active);
        const shape=clean(d.start);
        if(d.kind==="edge")shape.points.splice(d.index+1,0,p);
        else shape.points.splice(d.index,1);
        current.shapes[chosen]=shape;
      });
    }else lastTap=tap;
  }else if(d.shape!=null && +d.shape>=0){
    const i=+d.shape;
    select(i,current.shapes[i].label==="ball" && view.scale*box(current.shapes[i]).w<30);
  }
};
stage.onpointercancel=stage.onlostpointercapture=()=>{if(drag){drag=null;geometry();}};
$("pointer").onclick=()=>{panning=false;render();};
$("pan").onclick=()=>{panning=true;render();};
$("map").onpointerdown=e=>{
  if(drag || raw)return;
  $("map").setPointerCapture(e.pointerId);
  if(view.scale<=minimum())view.scale=minimum()*3;
  mapPan(e);
};
function mapPan(e){
  const m=$("map").getBoundingClientRect();
  view.cx=frame.w*(e.clientX-m.left)/m.width;
  view.cy=frame.h*(e.clientY-m.top)/m.height;geometry();
}
$("map").onpointermove=e=>{if($("map").hasPointerCapture(e.pointerId))mapPan(e);};
$("map").onclick=e=>{if(e.detail===0)fit();};
$("plus").onclick=()=>zoom(1.5);
$("minus").onclick=()=>zoom(1/1.5);
$("fit").onclick=$("reset").onclick=fit;
$("locate").onclick=locate;
stage.addEventListener("wheel",e=>{
  e.preventDefault();if(drag)return;
  const b=stage.getBoundingClientRect();
  zoom(Math.exp(-e.deltaY*.0025),e.clientX-b.left,e.clientY-b.top);
},{passive:false});
function original(on){
  if(drag || raw===on)return;
  raw=on;
  $("raw").setAttribute("aria-pressed",on);geometry();
}
$("raw").onpointerdown=e=>{e.preventDefault();$("raw").setPointerCapture(e.pointerId);original(true);};
$("raw").onpointerup=$("raw").onpointercancel=$("raw").onlostpointercapture=()=>original(false);
window.addEventListener("blur",()=>original(false));
document.addEventListener("keyup",e=>{if(e.code==="Space")original(false);});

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
function begin(circle,replace=draw?.replace){
  draw={label:$("category").value,circle,replace,points:[]};render();
}
function finish(){
  if(!draw || draw.points.length<3)return;
  if(!goodPolygon(draw.points)){notify("轮廓有交叉或过小，请撤销最后一点重画");return;}
  modify(()=>{
    chosen=draw.replace ?? current.shapes.length;
    current.shapes[chosen]={label:draw.label,points:draw.points};
    active=null;draw=null;
  });
}
function add(label="ball",whole=false){
  if(draw || drag)return;
  panning=false;
  $("category").value=label;begin(label==="ball");
  if(whole)fit();
  if(matchMedia("(max-width:720px)").matches)window.scrollTo(0,0);
}
$("add").onclick=()=>add();
$("redraw").onclick=()=>{
  const label=current.shapes[chosen].label;
  panning=false;$("category").value=label;begin(label==="ball",chosen);
};
$("backPoint").onclick=()=>{draw.points.pop();render();};
$("circle").onclick=()=>begin(true);
$("polygon").onclick=()=>begin(false);
$("finish").onclick=finish;
$("cancel").onclick=()=>{draw=null;render();};
$("category").onchange=()=>begin($("category").value==="ball");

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


function comparison(){
  const b=pointOfInterest();
  const area={...b,size:Math.max(48,Math.max(b.w,b.h)*1.25)};
  const layers=[["原图",[]],["机器预标",frame.auto]];
  if(active && active.action!=="delete")layers.push([active.source,[active.shape]]);
  else if(guide.example)layers.push(["修正示例",guide.example]);
  else layers.push(["本帧草稿",current.shapes]);
  $("compareTitle").textContent="第 "+frame.index+" 帧 · 局部对照";
  $("triptych").replaceChildren();
  for(const [title,values] of layers){
    const fig=make("figure"),canvas=make("canvas");
    canvas.width=650;canvas.height=560;crop(canvas,values,area);
    fig.append(canvas,make("figcaption",title));$("triptych").append(fig);
  }
  $("compareNote").textContent=active?.reason || guide.note || checks[current.shapes[chosen]?.label] || "";
}
$("compare").onclick=()=>{comparison();$("compareView").showModal();};
function step(offset){
  const list=available();
  load(list[list.indexOf(frame)+offset]);
  if($("compareView").open)comparison();
}
$("prev").onclick=$("comparePrev").onclick=()=>step(-1);
$("next").onclick=$("compareNext").onclick=()=>step(1);
$("details").onclick=()=>$("insights").showModal();
$("note").onclick=()=>$("notes").showModal();
$("notes").onclose=()=>$("note").classList.toggle("filled",!!current.comment);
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

function complete(status){
  if(drag || draw || raw)return;
  remember();current.status=status;persist();
  const index=frames.indexOf(frame);
  const other=frames.slice(index+1).concat(frames.slice(0,index))
    .find(f=>inScope(f) && ["pending","edited"].includes(getStatus(f)));
  if(other)load(other);
  else {active=null;render();notify("当前队列已处理完，请保存复核文件");}
  if(matchMedia("(max-width:720px)").matches)window.scrollTo(0,0);
}
$("skip").onclick=()=>complete("skip");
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
  if(confirmed(frame)){modify(()=>{});return;}
  const bad=current.shapes.findIndex(s=>s.points.length>2048 || !goodPolygon(s.points));
  if(bad!==-1){
    select(bad);
    notify("第 "+(bad+1)+" 个轮廓有交叉、重复点、过小或点数超限，请修正");return;
  }
  if(current.shapes.length)complete("approved");
  else ask("确认画面中没有目标？","仅在球、草地、人工铺面、实体路沿、旗杆和标桩均未出现时确认。","六类均无",()=>complete("negative"));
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
      ()=>{review=incoming;historyStack.length=future.length=0;load(frame);persist();notify("已载入复核记录");});
  } catch {notify("无法读取，请选择本项目下载的人工复核 JSON");}
  e.target.value="";
};

document.addEventListener("keydown",e=>{
  if(document.querySelector("dialog[open]") || e.target.closest("textarea,input,select") || drag)return;
  if(e.code==="Space"){e.preventDefault();original(true);return;}
  if(raw || e.repeat)return;
  if((e.ctrlKey||e.metaKey) && e.key.toLowerCase()==="z"){
    e.preventDefault();
    if(draw)$("backPoint").click();else $(e.shiftKey?"redo":"undo").click();
    return;
  }
  if(e.key==="Escape"){
    if(draw)draw=null;
    else if(panning)panning=false;
    else {chosen=-1;active=null;}
    render();return;
  }
  if(draw && e.key==="Enter"){e.preventDefault();finish();return;}
  if(!e.ctrlKey && !e.metaKey && !e.altKey){
    const k=e.key.toLowerCase();
    if(k>="1" && k<="6"){
      const lbl=project.labels[Number(k)-1];
      if(lbl){
        e.preventDefault();
        if(draw){$("category").value=lbl;begin(lbl==="ball");}
        else {
          const idx=current.shapes.findIndex(s=>s.label===lbl);
          if(idx>=0)select(idx);
          else add(lbl);
        }
        return;
      }
    }
    if(!draw){
      if(k==="a" && active && !$("proposals").hidden && !$("proposal").hidden){e.preventDefault();$("apply").click();return;}
      if(k==="x" && active && !$("proposals").hidden && !$("proposal").hidden){e.preventDefault();$("ignore").click();return;}
      if(e.key==="[" && !$("switch").hidden){e.preventDefault();$("before").click();return;}
      if(e.key==="]" && !$("switch").hidden){e.preventDefault();$("after").click();return;}
      if(k==="v"){e.preventDefault();$("pointer").click();return;}
      if(k==="h"){e.preventDefault();$("pan").click();return;}
      if(k==="d"){e.preventDefault();$("add").click();return;}
      if(k==="f"){e.preventDefault();$("locate").click();return;}
      if(k==="0"){e.preventDefault();$("fit").click();return;}
      if(k==="c"){e.preventDefault();$("compare").click();return;}
      if(k==="s"){e.preventDefault();$("skip").click();return;}
      if((e.key==="Delete" || e.key==="Backspace") && chosen>=0){e.preventDefault();$("remove").click();return;}
    }
  }
  if(draw)return;
  if(e.key==="ArrowLeft" || e.key==="ArrowRight"){
    e.preventDefault();step(e.key==="ArrowLeft"?-1:1);
  }
  if(e.key==="Enter" && !e.target.closest("button")){e.preventDefault();$("approve").click();}
});
try {
  const raw=localStorage.getItem(key);
  if(raw)review=restore(JSON.parse(raw));
} catch {notify("无法读取本机进度，可导入复核文件");}

const initial=frames.find(f=>f.id===project.guide?.start) ||
  available().find(f=>resultFor(f)?.sam?.some(s=>!s.sourceId && s.label==="ball") && getStatus(f)==="pending") ||
  available().find(f=>getStatus(f)==="edited") ||
  available().find(f=>!confirmed(f) && f.hits?.ball) || available().find(f=>!confirmed(f)) || available()[0];
load(initial);
let lastSize=[stage.clientWidth,stage.clientHeight];
new ResizeObserver(()=>{
  const w=stage.clientWidth,h=stage.clientHeight;
  if(w!==lastSize[0] || h!==lastSize[1]){
    const [pw,ph]=lastSize;
    const fitBefore=view.scale<=Math.min(pw/frame.w,ph/frame.h)+.0001;
    if(fitBefore)fit();
    else if(!draw && (active || chosen>=0))locate();
    lastSize=[w,h];
  }
  geometry();queue();
}).observe(stage);
