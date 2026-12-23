// Case report composed from this session's video review, not an inference endpoint.
const view05=__SUBJECT__;
view05.aiPrimary=view05.ruling;
const ballFrame='data:image/jpeg;base64,__BALL__', cartFrame='data:image/jpeg;base64,__CART__';
const hole5Checks={site:false,relief:false,distance:false};
const plateMeta={
  ball:{
    cls:'is-ball',
    title:'原球位置 · 第 163 帧局部放大',
    time:'05.62 s',
    cut:5.631,
    img:ballFrame,
    alt:'实拍第 163 帧，白球直接停在砖铺面上',
    note:'白球静止于人工砖铺面，站位与球位均受不可移动妨碍物影响（规则 16.1b）。',
    svg:'<svg viewBox="0 0 720 510" aria-hidden="true"><circle cx="526" cy="263" r="32" stroke="#f8750c" stroke-width="6" fill="none"/><path d="M495 253 L394 160 L292 160" stroke="#ff7d15" stroke-width="6" fill="none"/><rect x="48" y="110" width="260" height="88" rx="12" fill="#171714" fill-opacity=".91"/><text x="178" y="169" fill="#fff" text-anchor="middle" font-size="43" font-weight="550">原球位置</text></svg>'
  },
  cart:{
    cls:'is-cart',
    title:'A / B 核查方向 · 第 349 帧局部放大',
    time:'12.03 s',
    cut:12.037,
    img:cartFrame,
    alt:'片尾球车在路上，A 为近侧草肩，B 为路对面草地。远处人群方向由现场指认为旗杆方向。',
    note:'A 为左侧球车旁近侧草肩（优先核查）；B 为跨过车道对面草地（注意近洞风险）。两帧无共同测距标尺。',
    svg:'<svg viewBox="0 0 720 510" aria-hidden="true"><path d="M-3 322L76 337L184 385L266 423L208 446L6 495Z" stroke="#93e3b1" stroke-width="5" stroke-dasharray="15 9" fill="#08784f" fill-opacity=".29"/><path d="M350 195L710 210L720 395L400 320L346 291Z" stroke="#ffe1a7" stroke-width="5" stroke-dasharray="15 9" fill="#f0b245" fill-opacity=".2"/><g font-size="48" font-weight="700" fill="white" text-anchor="middle"><circle cx="97" cy="406" r="44" fill="#066448" stroke="#e2fff1" stroke-width="4"/><text x="97" y="423">A</text><circle cx="579" cy="279" r="44" fill="#93500e" stroke="#ffedcd" stroke-width="4"/><text x="579" y="296">B</text></g><path d="M454 94L454 137" stroke="white" stroke-width="6"/><path d="M436 123L454 143L472 123" stroke="white" stroke-width="6" fill="none"/><rect x="304" y="15" width="304" height="78" rx="10" fill="#181818" fill-opacity=".88"/><text x="456" y="70" font-size="42" font-weight="550" text-anchor="middle" fill="white">旗杆方向</text></svg>'
  }
};
function openPlateModal(kind){
  const item=plateMeta[kind];if(!item)return;
  let dlg=document.getElementById('plateModal');
  if(!dlg){
    dlg=document.createElement('dialog');
    dlg.id='plateModal';
    document.getElementById('app').appendChild(dlg);
    dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close();});
  }
  dlg.innerHTML=`
    <div class="pm-head">
      <div><strong>${item.title}</strong> <span>${item.time}</span></div>
      <button type="button" class="t-btn t-btn--sm t-btn--ghost" data-pm="close">关闭</button>
    </div>
    <div class="pm-stage ${item.cls}">
      <img src="${item.img}" alt="${item.alt}">${item.svg}
    </div>
    <div class="pm-foot">
      <span>${item.note}</span>
      <div class="pm-actions">
        <button type="button" class="t-btn t-btn--sm t-btn--ghost" data-pm="toggle">隐藏 AI 标注</button>
        <button type="button" class="t-btn t-btn--sm t-btn--primary" data-pm="jump" data-cut="${item.cut}">跳至视频 ${item.time}</button>
      </div>
    </div>`;
  dlg.querySelector('[data-pm="close"]').onclick=()=>dlg.close();
  dlg.querySelector('[data-pm="toggle"]').onclick=e=>{
    const st=dlg.querySelector('.pm-stage');
    const hidden=st.classList.toggle('hide-svg');
    e.currentTarget.textContent=hidden?'显示 AI 标注':'隐藏 AI 标注';
  };
  dlg.querySelector('[data-pm="jump"]').onclick=()=>{
    const v=document.querySelector('#app .gridCase video');
    if(v){v.pause();v.currentTime=item.cut;}
    dlg.close();
  };
  dlg.showModal();
}
function photoPlate(){
  return `<div class="shotPair">
    <figure class="ballShot"><button type="button" class="plateTrigger" data-plate="ball" aria-label="放大查看原球位置关键帧"><img src="${ballFrame}" alt="实拍第 163 帧，白球直接停在砖铺面上">${plateMeta.ball.svg}<span class="zoomCue">点击放大</span></button>
    <figcaption><time>05.62 s</time>球位受妨碍</figcaption></figure>
    <figure class="cartShot"><button type="button" class="plateTrigger" data-plate="cart" aria-label="放大查看 A/B 补救核查方向"><img src="${cartFrame}" alt="片尾球车在路上，A 为近侧草肩，B 为路对面草地。远处人群方向由现场指认为旗杆方向。">${plateMeta.cart.svg}<span class="zoomCue">点击放大</span></button><figcaption><time>12.03 s</time>核查方向</figcaption></figure>
    </div>`;
}
function repEvidence(c){
  return `<div class="brief report">
    <div class="eyeline"><strong>AI 读片依据</strong><span>同一段视频 · 点击局部放大</span></div>
    ${photoPlate()}
    <p class="compare"><b class="A">A</b>近侧草肩，优先核对。<b class="B">B</b>对面草地，注意近洞风险。</p>
    <p class="muted">旗杆方向依据现场补充。两帧没有共同测距标尺，色块只表示搜索方向。</p>
    <div class="refs">
    <a target="_blank" rel="noreferrer" href="https://www.randa.org/rog/the-rules-of-golf/rule-16">规则 16.1 ↗</a>
    <a target="_blank" rel="noreferrer" href="https://rules.usga.org/courses/rules-for-teams/lessons/free-relief-away-from-the-interference/topic/how-to-take-relief-from-abnormal-course-conditions/">最近完全补救点 ↗</a>
    <a target="_blank" rel="noreferrer" href="https://www.randa.org/rog/the-rules-of-golf/rule-14">抛球 14.3 ↗</a>
    </div>
  </div>`
}
function reportHead(c,p) {
  const checkedCount=Object.values(hole5Checks).filter(Boolean).length;
  const checkMark='<svg width="10" height="10" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2.2 6.4L4.8 9L9.8 3.2"/></svg>';
  const items=[
    ['site','场地','一般区域，且当地规则未把砖面列为整体物。'],
    ['relief','妨碍','按原拟打法试站，球、站位、挥杆都避开铺面和路沿。'],
    ['distance','距离','不比原球更近洞，且离原球最近。若别处更近，改用那个合规点。']
  ];
  return `<div class="initial05">
  <div class="kline"><strong>AI 初判　/　5 号洞</strong><span>本次视频分析 · 16.1b</span></div>
  <div class="headline"><h3>建议免罚补救</h3><b>0 杆</b></div>
  <p class="recc">面向旗杆，先往左侧球车旁的近侧草肩横找。</p>
  <div class="why">
    <p><strong>为什么能补救</strong>　约 5.6 秒，球本身在人工铺砖面上，已直接受妨碍。若属一般区域内的不可移动妨碍物，球员可免罚补救，也可按原位打。</p>
    <p><strong>为什么先核 A</strong>　按现场补充，人群方向是旗杆方向。直接跨过车道去 B 侧，可能更近洞。先从靠原球这侧横向找点，再与其他合规点比较。</p>
  </div>
  <div class="mobileplate">${photoPlate()}<p>旗杆方向来自现场说明。A、B 标示核查区域，不代表已测得抛球点。</p></div>
  <div class="verification"><div class="eyeline"><strong>裁判长核查</strong><span class="mono">${c.status==='resolved'?'模拟已签发':checkedCount?`已核 ${checkedCount}/3`:'确认后再签发'}</span></div>
    <ol>${items.map(([k,lbl,txt])=>`<li><button type="button" class="verify-item ${hole5Checks[k]?'is-checked':''}" data-verify="${k}" aria-pressed="${hole5Checks[k]}"><span class="verify-box">${checkMark}</span><b>${lbl}</b><span>${txt}</span></button></li>`).join('')}</ol>
  </div></div>`
}
function reportAction(c,p){
  return `<div class="ts-agent-gate fieldInstruction">
  <div class="eyeline"><strong>给球童的指引</strong><span>${c.decision==='approved'?'模拟已采纳':'AI 拟稿 · 核实后适用'}</span></div>
  <p>确认最近完全补救点后，球员本人从膝高直落。球须落在并停在该点一支球杆范围内的一般区域，不更近洞且完全摆脱妨碍。点位未核准前先别捡球。</p></div>`
}
function mobileRec(c,p) {
  return `<div class="ts-agent-gate mobile-rec"><div class="eyeline"><strong>AI 初判　免罚补救 · 0 杆</strong><span>16.1b</span></div>
    <p>球本身停在砖面上。面向旗杆，先查左侧球车旁的近侧草肩。跨路去对面可能更近洞。</p>
    <p><b>裁判核查</b>　核实场地与当地规则。按原拟打法完全脱离砖面和路沿，在不更近洞的合规球位里找最近点。</p>
    <p>经确认后，球员本人在该点一杆范围内从膝高抛球，球须落入且停在合规区内。</p>
    </div>`
}
document.addEventListener('click',e=>{
  const pl=e.target.closest('[data-plate]');
  if(pl){openPlateModal(pl.dataset.plate);return;}
  const vf=e.target.closest('[data-verify]');
  if(vf){
    const k=vf.dataset.verify;
    hole5Checks[k]=!hole5Checks[k];
    render();
  }
});
