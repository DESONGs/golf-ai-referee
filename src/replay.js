// Presentation-only controls for locally recorded checkpoints.
const demo = __DEMO__;
const logBook = __LOG__;
const field = c => c?.hole === '5 号洞';
const titleStrip = [['start','球童上报'],['queue','移动接案'],['desk','规则建议'],['delay','暂缓补拍'],['signed','人工覆判'],['received','球童回执'],['summary','赛后复盘'],['done','入库结果']];
const mp4URL = URL.createObjectURL(new Blob([Uint8Array.from(atob(document.getElementById('bytes').textContent.trim()), c=>c.charCodeAt(0))],{type:'video/mp4'}));
const jpgURL = 'data:image/jpeg;base64,__POSTER__';
const htmlVideo = (small=false) => `<div class="gridCase ${small?'compact':''}">
    <video aria-label="5 号洞现场视频，含原声" poster="${jpgURL}" src="${mp4URL}" controls playsinline preload="auto"></video>
    <div class="cuts">
      <p>实拍原声　00:12.1</p>
      <button type="button" data-cut="2.42"><span class="mono">00:02.4　▷</span><span>口述 5 号洞</span><em>球童询问抛球方向</em></button>
      <button type="button" data-cut="5.62"><span class="mono">00:05.6　▷</span><span>白球在砖铺面上</span><em>球、双脚和路面同框</em></button>
      <button type="button" data-cut="10.94"><span class="mono">00:10.9　▷</span><span>路缘和草地</span><em>无法据此量出最近点</em></button>
    </div></div>`;
function evidence(c) {
  return `<div class="brief">
    <strong>本片复核　·　无法指定抛球方向</strong>
    <p>先核对界内、一般区域及当地规则。按原拟用杆、站位、挥杆和击球方向比较各侧。草边即使更近，若双脚仍踩砖，也要继续往外找。</p>
    <a target="_blank" rel="noreferrer" href="https://www.randa.org/rog/the-rules-of-golf/rule-16">规则 16.1 ↗</a>
    <a target="_blank" rel="noreferrer" href="https://rules.usga.org/courses/rules-for-teams/lessons/free-relief-away-from-the-interference/topic/how-to-take-relief-from-abnormal-course-conditions/">最近完全补救点 ↗</a>
    <a target="_blank" rel="noreferrer" href="https://www.randa.org/rog/the-rules-of-golf/rule-14">抛球 14.3 ↗</a>
    <div class="casefacts"><span class="mono">预设对照</span>原型预填 97%、沥青路面、14 cm，均非本片测量结果。</div>
  </div>`
}
document.addEventListener('click',e=>{
  const part=e.target.closest('[data-cut]');if(!part)return;
  const box=part.closest('.gridCase');if(!box)return;
  const v=box.querySelector('video');if(!v)return;
  box.querySelectorAll('[data-cut]').forEach(b=>b.classList.toggle('is-cue',b===part));
  v.pause();
  v.currentTime=Number(part.dataset.cut);
  if(v.readyState<1)v.addEventListener('loadedmetadata',()=>v.currentTime=Number(part.dataset.cut),{once:true});
})
const bank=document.getElementById('milestones');
bank.innerHTML=titleStrip.map(([key,t],i)=>`<a href="#${key}" data-step="${key}" title="载入演示记录 · ${t}"><b>0${i+1}</b>${t}</a>`).join('');
let showing='start';
function highlightStep(k) {
  if(!k)return;
  const a=bank.querySelector('[data-step="'+k+'"]');
  if(!a)return;
  showing=k;
  bank.querySelectorAll('[aria-current]').forEach(x=>x.removeAttribute('aria-current'));
  a.setAttribute('aria-current','step')
  if(a.offsetLeft<bank.scrollLeft || a.offsetLeft+a.offsetWidth>bank.scrollLeft+bank.clientWidth)bank.scrollLeft=Math.max(0,a.offsetLeft-bank.clientWidth/2+a.offsetWidth/2)
}
function focusItem() {
  const f=state.cases.find(field);
  if(!f) return 'start';
  if(state.activeView==='distill')return f.distilled?'done':'summary';
  if(state.activeView==='mobile' && f.caddieConfirmed)return 'received';
  if(f.decision==='rejected'||f.decision==='approved')return 'signed';
  if(f.status==='delay')return 'delay';
  return state.activeView==='desktop'?'desk':'queue'
}
function afterPage(){
  highlightStep(focusItem());
  document.querySelectorAll('#app .gridCase').forEach(box=>{
    const v=box.querySelector('video');
    if(!v || v.dataset.cueBound)return;
    v.dataset.cueBound='1';
    const syncCue=()=>{
      const t=v.currentTime||0;
      const btns=[...box.querySelectorAll('[data-cut]')];
      let activeBtn=btns[0];
      for(const b of btns){if(t>=Number(b.dataset.cut)-0.4)activeBtn=b;}
      btns.forEach(b=>b.classList.toggle('is-cue',b===activeBtn));
    };
    v.addEventListener('timeupdate',syncCue);
    v.addEventListener('seeked',syncCue);
    syncCue();
  });
  requestAnimationFrame(()=>{
    // Keep the latest message in view, even after the prototype clears its toast.
    const c=state.cases.find(field);
    if(!c || c.messages.length<2)return;
    document.querySelectorAll('.overflow-y-auto.custom-scroll').forEach(el=>{
      if(!el.querySelector(':scope > div .gridCase') || el.querySelector('.ts-device-surface'))return;
      if(el.closest('section')||el.closest('.ts-device-surface'))el.scrollTop=el.scrollHeight
    })
  })
}
function openChapter(key){
  if(key==='start'||!logBook[key]) {
    Object.assign(state,structuredClone(originalState));
  } else {
    Object.assign(state,structuredClone(originalState),structuredClone(logBook[key]));
  }
  if(innerWidth<1024){
    if(['start','received','delay'].includes(key))state.mobileSubTab='caddie';
    if(key==='queue')state.mobileSubTab='referee';
    if(key==='desk')state.desktopMobilePane='ai'
  }
  state.toast=null;state.toastTimer=null;
  render();highlightStep(key in logBook?key:'start'); window.scrollTo(0,0);
}
bank.addEventListener('click',e=>{
  const a=e.target.closest('a[data-step]'); if(!a)return;
  e.preventDefault(); clearTimeout(state.toastTimer);
  if(location.hash!==a.hash)history.pushState(null,'',a.hash)
  openChapter(a.dataset.step)
})
window.addEventListener('popstate',()=>{clearTimeout(state.toastTimer);openChapter(location.hash.slice(1)||'start')})
