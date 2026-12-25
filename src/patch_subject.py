# Build the case-specific presentation. The original workflow owns sign-off and review.
sub('</head>','<style>'+read('opinion.css')+'</style></head>')
draft=read('opinion.js').replace('__SUBJECT__',inline('decision.json')).replace('__BALL__',b64('geo/f163.jpg')).replace('__CART__',b64('geo/f349.jpg'))
area('function evidence(c) {',"document.addEventListener('click',e=>{",draft+"\nSCENARIO_PRESETS.hole5=view05;\n")
sub('evidence(c)','repEvidence(c)')
sub("caddieScenario: 'cartpath',","caddieScenario: 'hole5',")
sub("['desk','规则建议'],['delay','暂缓补拍'],['signed','人工覆判'],['received','球童回执'],['summary','赛后复盘'],['done','入库结果']","['desk','AI 初判'],['delay','裁判核查'],['signed','采纳签发'],['received','球童回执'],['summary','覆判分支'],['done','复盘入库']")
sub("if(f.decision==='rejected'||f.decision==='approved')return 'signed';","if(f.decision==='rejected')return 'summary';if(f.decision==='approved')return 'signed';")
sub('05 号洞</i>实拍模拟','05 号洞</i>AI 辅助执裁')
sub('切换步骤会重新载入该步记录','切换步骤载入模拟记录')
sub('01 · 洞号与情景　<span class="demoSmall">手动匹配原型示例</span>','01 · 洞号与球位　<span class="demoSmall">来自现场视频</span>')
sub('<span>5 号洞</span><span>球车道不可动妨碍物补救</span>','<span>5 号洞</span><span>人工铺砖面</span>')
sub('实拍视频已预载。两个角色共用本页数据，规则建议取自原型预设。','本片已由 AI 结合原声、画面和现场补充分析。这里回放单案，裁判操作在本页模拟。')
sub('等待补拍，先保留原球位','核查左侧草肩，先保留原球位')
sub('球童已上报，等待裁判复核','AI 建议免罚补救，等待裁判核查')
sub('5 号洞实拍 · 其余为示例','本片 AI 分析 · 单案回放')
sub('预设 ${ip.aiConfidence}%',"${field(item)?'AI 初判 · 免罚':'示例 '+ip.aiConfidence+'%'}")
sub("${field(cartCase)?'5 号洞砖铺面。洞口方向、最近完全补救点和当地规则待核，请交裁判长复核。':escapeHtml(cp.voiceSummary)}",'${escapeHtml(cp.voiceSummary)}')
sub('预设情景 · 需复核','AI 初判 · 人工核查')
sub('<span>00:10.9　▷</span>','<span>00:10.9　▷</span>') if '<span>00:10.9　▷</span>' in html else None
sub('data-cut="10.94"','data-cut="12.037"')
sub('00:10.9　▷','00:12.0　▷')
sub('路缘和草地</span><em>无法据此量出最近点','球车旁的草肩</span><em>对照人群所在的旗杆方向')
sub('data-cut="5.62"','data-cut="5.631"')
sub('球、双脚和路面同框','球位本身已受妨碍')
sub('球童询问抛球方向','口述没有给出判法')
sub('<!-- Rule Header -->','${field(c)?reportHead(c,p):`<!-- Rule Header -->')
sub('<!-- Turnsu Agent Approval Gate (2px #FD7106 Left Rail) -->', '''`}
              <!-- Turnsu Agent Approval Gate (2px #FD7106 Left Rail) -->''')
sub('''<aside class="${state.desktopMobilePane === 'ai' ? 'flex' : 'hidden'} lg:flex lg:col-span-4 flex-col min-h-0 overflow-y-auto custom-scroll">''','''<aside class="ai-col ${state.desktopMobilePane === 'ai' ? 'flex' : 'hidden'} lg:flex lg:col-span-4 flex-col min-h-0"><div class="ai-scroll flex-1 min-h-0 overflow-y-auto custom-scroll">''')
sub('''<div class="px-6 py-4 hl-b space-y-3">
                <div class="flex items-center justify-between">
                  <span class="ts-kicker">${p.aiSecondary ?''','''<div class="${field(c)?'fieldWrap':'px-6 py-4'} space-y-3">
                ${field(c)?reportAction(c,p):`<div class="flex items-center justify-between">
                  <span class="ts-kicker">${p.aiSecondary ?''')
sub('<!-- Primary Human Decision Controls','`}</div></div>\n              <div class="ai-dock hl-t space-y-2.5">\n                <!-- Primary Human Decision Controls')
sub('''<div class="my-3 ts-agent-gate space-y-1.5 text-xs">''','''${field(detailCase)?mobileRec(detailCase,dp):`<div class="my-3 ts-agent-gate space-y-1.5 text-xs">''')
sub('''                </div>
              </div>
              <div class="p-3.5 hl-t grid grid-cols-3 gap-2">''','''                </div>`}
              </div>
              <div class="p-3.5 hl-t grid grid-cols-3 gap-2">''')
sub('''<span>采纳 AI ${p.aiSecondary ? '选项 ' + c.selectedOption : '建议'}并签发</span>''','''<span>${field(c)?'核实后采纳 AI 建议并签发':`采纳 AI ${p.aiSecondary ? '选项 ' + c.selectedOption : '建议'}并签发`}</span>''')
sub('''title: `正式判罚签发（已采纳 AI ${p.aiSecondary ? '选项 ' + c.selectedOption : '建议'}）`,''','''title: field(c) ? '模拟签发 · 裁判长采纳 AI 初判' : `正式判罚签发（已采纳 AI ${p.aiSecondary ? '选项 ' + c.selectedOption : '建议'}）`,''')
sub('已收到。先保留原球位，现场核准最近完全补救点后再执行。','收到。请球员按核准位置操作，若站位仍踩路沿，先停下重新核实。')
sub("if(key==='desk')state.desktopMobilePane='ai'","if(key==='desk')state.desktopMobilePane='ai'")
sub('''      return msgs + (field(c) ? (compact ? '' : repEvidence(c)) : aiStepsTrace);''','''      return msgs + (field(c) ? (compact||c.status==='resolved' ? '' : repEvidence(c)) : aiStepsTrace);''')
sub('''<div class="ts-kicker">01 · Post-Match Review</div>''','''<div class="ts-kicker">${state.cases.some(c=>field(c)&&c.decision==='rejected')?'另一分支 · 假设现场测得 A 点更近洞':'01 · Post-Match Review'}</div>''')
sub('5 号洞砖铺面','5 号洞砖铺面') if '5 号洞砖铺面' in html else None
sub("    openChapter(location.hash.slice(1)||'start');","    openChapter(location.hash.slice(1)||'desk');")
sub('口述没有给出判法','询问最近补救点')
sub('本片 AI 分析 · 单案回放','本片 AI 读片 · 单案回放')
sub('本次视频分析 · 16.1b','本次读片 · 规则 16.1b')
sub('''${field(item)?'AI 初判 · 免罚':'示例 '+ip.aiConfidence+'%'}''',"""${field(item)?'AI 初判 · 免罚':'示例案'}""")
sub('''<p>确认最近完全补救点后，球员本人从膝高直落。球须落在并停在该点一支球杆范围内的一般区域，不更近洞且完全摆脱妨碍。点位未核准前先别捡球。</p>''','''<p>先别捡球。确认 A 侧有最近完全补救点后，从该点量一支球杆。球员本人从膝高直落，球须落在并停在一般区域的补救区内，不更近洞且完全摆脱妨碍。</p>''')
