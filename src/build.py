from pathlib import Path
import base64,json,sys,hashlib
w=Path(__file__).resolve().parent
origin=w.parent/'frontend/index.html'
html=origin.read_text()
assert hashlib.sha256(html.encode()).hexdigest()=='ff7c8c021c4419fced4d09b7321577f6cb3b840068d4bfe47f318f8b6c382474'
def sub(a,b,n=-1):
    global html
    if a not in html: raise RuntimeError(str(a))
    html=html.replace(a,b,n)
def area(a,b,d):
    global html
    i=html.index(a)
    html=html[:i]+d+html[html.index(b,i+len(a)):]
def b64(path): return base64.b64encode((w/path).read_bytes()).decode()
def read(p): return (w/p).read_text()
def inline(p):
    return json.dumps(json.loads(read(p)),ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
full=True
book=inline('ai-states.json') if (w/'ai-states.json').is_file() else '{}'
script=read('replay.js').replace('__DEMO__',inline('text.json')).replace('__POSTER__',b64('frame-5.62.jpg'))
sub('Turnsu × GolfRef AI · 高尔夫规则 AI 辅助执裁交互原型','第 5 洞 · 砖铺面如何补救？｜GolfRef AI 本地模拟')
sub('<script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>','<script>'+read('tailwindcss.min.js')+'</script>' if not full else '<style>'+read('utilities.css')+'</style>')
sub('</head>','<style>'+read('presentation.css')+'</style></head>')
sub('<body>','''<body>
<div id="walk"><strong><i>05 号洞</i>实拍模拟</strong><nav id="milestones" aria-label="载入对应步骤的操作记录"></nav><small>切换步骤会重新载入该步记录</small></div>
<script type="application/octet-stream" id="bytes">'''+b64('hole5.mp4')+'''</script>''')
sub('    const detectedDark = ',script+'\n    const detectedDark = ')
# The evidence fixture only replaces imagined input data. Keep the original decision, receipt and review functions.
sub("activeView: 'desktop',","activeView: 'mobile',",1)
sub("mobileSubTab: 'referee',","mobileSubTab: 'caddie',",1)
sub("caddieHole: 'Hole 7 · Par 4'","caddieHole: '5 号洞'")
sub("caddieScenario: 'bunker'","caddieScenario: 'cartpath'")
sub('caddieText: SCENARIO_PRESETS.bunker.defaultText','caddieText: demo.ask')
sub("group: '第15组 · 实时上报',","group: '实拍模拟',")
sub("player: '王启明',","player: '球员未具名',")
sub("caddie: '球童 · 小李',","caddie: '现场球童',")
sub("videoDuration: '00:07'","videoDuration: '00:12'")
sub('    window.addEventListener(\'themechange\'', '''    const originalState=structuredClone(state);
    window.addEventListener('themechange\'''')
sub('    render();\n  </script>',"    openChapter(location.hash.slice(1)||'start');\n  </script>")
sub('      bindInputs();','      bindInputs();\n      afterPage();')
# Match the clip while keeping the original scenario recommendation verbatim.
sub("return msgs + aiStepsTrace;","return msgs + (field(c) ? (compact ? '' : evidence(c)) : aiStepsTrace);")
sub("${m.type === 'video' ? `","${m.type === 'video' && field(c) ? htmlVideo(compact) : m.type === 'video' ? `")
sub('<canvas data-scenario="${cartCase.scenarioKey}" width="330" height="148" class="w-full h-auto block"></canvas>', '''${field(cartCase)?htmlVideo(true):`<canvas data-scenario="${cartCase.scenarioKey}" width="330" height="148" class="w-full h-auto block"></canvas>`}''')
sub('${escapeHtml(cp.voiceSummary)}',"${field(cartCase)?'5 号洞砖铺面。洞口方向、最近完全补救点和当地规则待核，请交裁判长复核。':escapeHtml(cp.voiceSummary)}")
sub("AI ${cp.aiConfidence}% · ${cp.isSimple ? '适合快判' : '建议 Delay'}","${field(cartCase)?'预设情景 · 需复核':'示例 '+cp.aiConfidence+'%'}")
sub('语音摘要播报中','摘要示意')
sub('途中可顺手处理简易判例','请停车后操作')
area('              <div class="py-3.5 hl-subtle-b space-y-2">\n                <div class="ts-kicker">01 · 选择洞号与情景示意','              <div class="py-3.5 space-y-2">\n                <div class="ts-kicker">03', '''              <div class="py-3.5 hl-subtle-b space-y-2">
                <div class="ts-kicker">01 · 洞号与情景　<span class="demoSmall">手动匹配原型示例</span></div>
                <div class="flex items-center justify-between text-[13px] font-medium"><span>5 号洞</span><span>球车道不可动妨碍物补救</span></div>
              </div>
              <div class="py-3.5 hl-subtle-b space-y-2.5">
                <div class="flex justify-between items-center"><span class="ts-kicker">02 · 现场短片</span><span class="demoSmall">已载入本地视频</span></div>
                ${htmlVideo(true)}
              </div>
''')
sub('03 · 文字补充说明','03 · 文字补充说明（据原声整理）')
sub('发送给裁判长（双端同步）','发送给裁判长（模拟）')
sub('拍视频 + 文字直连裁判长办公室','视频与说明 · 本地演示')
sub('5G · 球场专线','实拍素材')
sub('14:19</span>','${nowTime()}</span>')
sub('同账号实时同步','同页模拟')
sub('主裁判长 · 陈（场下）','场下复核')
sub('主裁判长 · 陈</span>','裁判长</span>')
sub('双端账号同步在线','本页角色同步')
sub('已蒸馏写入高尔夫私有判例数据库，后续类似画面将优先召回','已在本页生成模拟判例，未写入后台数据库')
sub('知识蒸馏引擎','保存范围')
sub('RAG v2.4 · 增量索引在线','本页模拟 · 未连接后台')
sub('本场 AI 一次采纳率','采纳率（含示例）')
sub('已蒸馏高尔夫私有判例库（AI 召回源）','判例库（本页模拟）')
sub('赛后标准判例总结（蒸馏至后台数据库）','赛后判例总结（仅本页）')
sub('确认总结并蒸馏写入判例数据库','确认总结并写入模拟判例库')
sub('已辅助命中 ${entry.hitCount} 次',"${entry.isNew?'尚未用于检索':'示例命中 '+entry.hitCount+' 次'}")
sub('标准蒸馏判法：','复盘指引　')
sub('原 AI 偏差：','')
sub('双端实时同步</span>','同页模拟</span>')
sub('GolfRef AI · 高尔夫执裁原型','GolfRef AI · 执裁原型')
sub('>功能示意数据</span>','>5 号洞实拍 · 其余为示例</span>')
sub('桌面端 · 裁判长控制台','裁判长桌面端')
sub('移动端 · 执裁端与球童端','移动端与球童端')
sub('赛后判例蒸馏库</span>','赛后判例库</span>')
sub('lg:h-[calc(100vh-61px)] lg:overflow-hidden','desk-grid lg:overflow-hidden')
sub('class="hl-b px-5 md:px-8 py-5"','class="hl-b px-5 md:px-8 py-3 mhead"')
sub('class="px-5 md:px-8 py-8"','class="px-5 md:px-8 py-4 mwrap"')
sub('Mobile Dual-End Live Sync · 实时双端联调','GolfRef AI　/　5 号洞')
sub('裁判长移动端（含球车极简模式）与球童现场上传端','${state.caddieComposerOpen?"球停在砖铺面上，往哪边抛？":field(getCase(state.caddieActiveCaseId))&&getCase(state.caddieActiveCaseId).caddieConfirmed?"球童已收到规则指引":getCase(state.caddieActiveCaseId).status==="delay"?"等待补拍，先保留原球位":getCase(state.caddieActiveCaseId).status==="resolved"?"裁判长已签发规则指引":"球童已上报，等待裁判复核"}')
sub('在右侧「球童端」点击发送视频，左侧「裁判长移动端」与「桌面端控制台」即刻同步入列并可一键裁决。','实拍视频已预载。两个角色共用本页数据，规则建议取自原型预设。')
sub('与桌面端同账号同步','与桌面端共用本页数据')
sub('02 · 球童极简拍视频上传端','02 · 球童现场端')
sub('拍摄视频 + 文字发送','5 号洞 · 实拍模拟')
sub('AI ${ip.aiConfidence}%','预设 ${ip.aiConfidence}%')
sub('>置信度</div>','>预设值</div>')
sub('>识别要素</span>','>情景假设</span>')
sub('>私有库命中</span>','>示例判例</span>')
sub('AI 规则与判例辅助','AI 规则与判例辅助 · 情景预设')
sub('AI 建议 · ${escapeHtml(dp.ruleCode)}','预设建议 · ${escapeHtml(dp.ruleCode)}')
sub('AI 建议执行指令','原型预设建议')
sub('AI 规则引擎推理轨迹','原型示例 · 模拟推理轨迹')
sub('R&A / USGA 条文摘要','原型条文摘要')
sub('    <span>${c.caddieConfirmed ? \'已确认执行本洞裁决\'','    <span>${c.caddieConfirmed ? \'球童已回执（模拟）\'')
sub('正式判罚签发（已否决 AI 建议 · 裁判长覆判）','裁判长覆判 · 规则指引（模拟签发）')
sub('已自动加入赛后判例蒸馏清单','已加入赛后复盘清单')
sub('已完成赛后判例蒸馏入库','已写入模拟判例库')
sub('已否决 AI 并下发人工覆判，','模拟覆判指引已发出，')
sub('球童新视频已发送，','本页模拟发送成功，')
sub('+ 新拍上报','+ 新上报')
sub('已蒸馏私有判例库','模拟判例库')
sub('裁判长纠偏蒸馏判例','裁判长复盘')
sub('待赛后复盘（点 ✗ / 特殊）','待复盘（含示例）')
sub('确认否决 AI · 签发覆判并标记蒸馏','签发覆判并加入赛后复盘')
sub('自动触发赛后蒸馏','将加入赛后复盘')
sub('判例对比与蒸馏总结','原建议与裁判指引对照')
sub('确认 Delay 暂缓','确认暂缓并通知球童')
sub('Delay 划分','暂缓复核')
sub('划入 Delay 队列 · 选择分类','选择暂缓原因')
sub('示例判例','预设判例')
sub('ts-input">${escapeHtml(state.rejectText)}','ts-input" style="min-height:136px">${escapeHtml(state.rejectText)}')
sub('id="delay-note-input" rows="2"','id="delay-note-input" rows="3"')
sub('裁判长手机 / 球车执裁端','裁判长移动端')
sub("      state.toastTimer = setTimeout(() => { state.toast = null; render(); }, 3800);","      state.toastTimer = setTimeout(() => { state.toast = null; document.querySelector('#app > .fixed')?.remove(); }, 3100);")
sub('class="fixed bottom-5 right-5','class="pointer-events-none fixed bottom-5 right-5')
# Case-specific copy makes the distinction visible within the native conversation.
sub('已确认收到裁判长正式指令，正按规则指引完成执行。','已收到。先保留原球位，现场核准最近完全补救点后再执行。')
sub('确认收到裁判长指令并执行','确认收到裁判长指令（模拟）')
sub('球童已确认执行，执裁闭环归档','球童已确认收到指令，未核实现场抛球')
sub('placeholder="向球童补充沟通（如：请换侧角补拍红桩标线）..."','placeholder="向球童询问现场细节…"')
sub('<article class="px-6',"""<article data-new="${entry.isNew?'yes':'no'}" class="px-6""")
sub('<!-- Borderless Key-Value Metadata Ledger (Apple / Linear Style) -->', """${field(c)?`<div class="narrow-review hl-b"><strong>5 号洞 · 视频复核</strong>　白球在铺砖地面上。球场边界、当地规则、洞口与最近完全补救点仍待确认。97% 是原型预设，暂不指定抛球方向。</div>`:''}""")
exec(read('patch_subject.py'))
html=html.replace('__LOG__',book,1)
target=w.parent/'prototype/GolfRef-05.html'
target.write_text(html)
print('Built',target,target.stat().st_size)
