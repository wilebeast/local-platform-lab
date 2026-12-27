// Run from the package with node source/build.cjs. Requires marked, sharp and a CJK font.
const fs = require('node:fs'), path = require('node:path'), sharp = require('sharp')
process.chdir(path.resolve(__dirname,'..'))
fs.mkdirSync('figures',{recursive:true})
const ink='#142d47', dim='#435e76', line='#496580', teal='#006f67', blue='#2259a1', gold='#9b5209', plum='#734682'
const bg = { [ink]:'#eef3f7',[teal]:'#e3f5f0',[blue]:'#e9f1ff',[gold]:'#fff2db',[plum]:'#f4ecfa' }
const W=1200, tasks=[]
const safe = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
let doc, height
function rect(x,y,w,h,fill='white',stroke='none',r=15,sw=1.4) {
  doc+=`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`
}
function t(x,y,s,size=22,c=ink,bold=0,a='middle') {
  doc+=`<text x="${x}" y="${y}" font-size="${size}" font-weight="${bold?650:400}" fill="${c}" text-anchor="${a}">${safe(s)}</text>`
}
function link(points,c=line,end=true,dash=false){
  const P=points.map(p=>p.join(',')).join(' ')
  doc+='<polyline points="'+P+'" fill="none" stroke="'+c+'" stroke-width="2.6" stroke-linejoin="round" '+(dash?'stroke-dasharray="6 6"':'')+'/>'
  if(!end)return
  const [x,y]=points.at(-1),[x1,y1]=points.at(-2),a=Math.atan2(y-y1,x-x1)*180/Math.PI
  doc+='<path transform="translate('+x+','+y+') rotate('+a+')" fill="'+c+'" d="M0 0L-12 -6L-12 6Z"/>'
}
function arr(x,y,X,Y,c,dash=false){link([[x,y],[X,Y]],c,true,dash)}
function box(x,y,w,h,title,items=[],c=ink) {
  rect(x,y,w,h,bg[c],c,13)
  const cy=y+h/2-items.length*15
  t(x+w/2,cy+8,title,24,c,1)
  items.forEach((s,i)=>t(x+w/2,cy+40+i*30,s,20,ink))
}
function start(no,type,title,caption,h) {
  height=h
  doc='<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="'+h+'" viewBox="0 0 1200 '+h+'" font-family="PingFang SC, Noto Sans CJK SC, sans-serif"><title>'+safe(title)+'</title>'
  rect(0,0,W,h,'#fbfcfe','none',0)
  rect(0,0,10,110,teal,'none',0)
  t(42,49,title,32,ink,1,'start')
  t(42,85,caption,20,dim,0,'start')
  rect(949,24,217,55,ink,'none',10)
  t(1058,60,no+'   /   '+type,21,'white',1)
  link([[34,111],[1166,111]],'#d8e3ec',false)
}
function save(file,note) {
  rect(32,height-74,1136,52,ink,'none',11)
  t(600,height-40,note,21,'white',1)
  doc+='</svg>'
  fs.writeFileSync('figures/'+file+'.svg',doc+'\n')
  tasks.push(sharp(Buffer.from(doc),{density:126}).png({compressionLevel:9}).toFile('figures/'+file+'.png'))
}
function lane(y,title,c){
  t(44,y,title,20,c,1,'start')
}
// 01 | columns are capabilities, not stages on a timeline.
start('01','业务架构','同一个客户，三个不同的业务承诺','按列读。每一列是一种可独立验收的能力，向下看它的责任与失效边界。',760)
const cols=[214,600,986]
const capabilities=[
  [teal,'首页看行情','现在大概值多少钱','行情与交付','验证来源、换算、分发','页面按时间判断是否展示','可以显示末次价格','超过展示截止必须撤下'],
  [blue,'兑换页试算','每单位能换多少','参考汇率','选取同批两腿和调整规则','双方都要满足用价条件','不得自行推算','一条腿不合格就暂停试算'],
  [gold,'提交兑换','按什么条件接受交易','交易与计费','校验用户意愿、额度、资金','重新取价并记录成交依据','不得拿参考价直接扣账','条件变化需要重新确认']]
cols.forEach((x,i)=>{
  const [c,top,desc,name,...a]=capabilities[i]
  box(x-181,143,362,109,top,[desc],c)
  arr(x,252,x,305,c)
  box(x-181,305,362,151,name,a.slice(0,2),c)
  arr(x,456,x,510,c)
  box(x-181,510,362,118,a[2],[a[3]],ink)
})
save('01-business','三家都报 0.80 USD 可以得到高质量分。是否按 1 USD 承兑，仍须业务独立授权。')

// 02 | arrows point from caller to provider.
start('02','应用架构','谁向谁发起调用，谁能决定成交','箭头从调用方指向提供方。订阅建立后，行情沿相反方向返回。虚线为后续接入。',913)
box(34,145,304,115,'设备与网页',['首屏查询、订阅、到期清除'],ink)
box(448,145,304,115,'BFF',['校验、限流、协议转换'],blue)
box(862,145,304,115,'兑换业务',['重新取价、校验与计费'],gold)
arr(338,202,448,202); t(393,187,'HTTP',18,dim,1)
arr(752,202,862,202,gold); t(807,187,'提交',18,gold,1)
arr(186,260,186,364,teal);t(202,318,'WSS',19,teal,1,'start')
box(34,364,304,144,'Stream',['独立连接任务、订阅索引','共享公开行情最新帧'],teal)
rect(448,364,718,316,'white',blue)
t(471,401,'Quote  /  同一批次支持三种读取',23,blue,1,'start')
box(470,425,674,83,'接口层',['SubscribePrices   ·   GetPrices   ·   GetSwapQuote'],blue)
box(470,571,314,86,'不可变行情全集',['单次替换指针'],teal)
box(830,571,314,86,'采集与多源定价',['每源至多一份样本'],teal)
arr(600,260,600,364,blue);t(616,318,'查价 / 试算',19,blue,1,'start')
arr(1014,260,1014,364,gold);t(1030,318,'受控取价',19,gold,1,'start')
arr(338,464,470,464,teal);t(401,449,'订阅全集',18,teal,1)
arr(625,508,625,571,blue); t(651,548,'读',18,dim,0,'start')
arr(830,614,784,614,teal)
box(34,579,304,101,'身份与私有流',['用户中心、通知、对话'],plum)
arr(186,508,186,579,plum,true)
box(34,723,750,77,'隔离边界',['Stream 只负责交付，Quote 只负责行情，资金变更由交易侧提交'],ink)
box(830,723,314,77,'外部行情源',['WS 主采集、HTTP 补缺'],ink)
arr(986,657,986,723);t(1000,710,'读取',18,dim,0,'start')
save('02-apps','首屏由 BFF 拉取，后续由 Stream 推送。参考汇率必须在 Quote 内一次取齐两条腿。')

// 03 | a concrete record at each grain.
start('03','数据架构','价格、质量和时间如何一起传递','示例采用三个独立 USD 市场。跨币路径还要记录依赖，并使用最早的依据时间。',928)
const rows=[
  ['来源 A   ·   权重 60','100.00 USD','T 时已收到'],
  ['来源 B   ·   权重 20','100.50 USD','T 时已收到'],
  ['来源 C   ·   权重 20','99.50 USD','T 时已收到']]
cols.forEach((x,i)=>{
  box(x-181,143,362,116,rows[i][0],rows[i].slice(1),teal)
  arr(x,259,x,323,teal)
})
box(33,323,1134,110,'FeedSample   →   NormalizedInput   →   PricePoint',['(100 × 60 + 100.5 × 20 + 99.5 × 20) ÷ 100 = 100 USD      ｜      价差约 1.005%，质量 80 分'],blue)
arr(403,433,403,496,blue); arr(995,433,995,496,gold)
box(33,496,740,121,'PriceSnapshot   ·   每节点每轮一份全集',['批次有 sampled_at，每个价格单独保留 quoted_at、basis_at','整批替换，缺项撤下。每一条腿必须来自同一批次'],blue)
box(820,496,347,121,'CalculationEvidence',['每币每轮的来源与版本','按计算标识关联'],gold)
arr(214,617,214,707,blue);arr(600,617,600,707,blue)
arr(995,617,995,707,gold)
t(232,669,'公开投影',18,dim,1,'start'); t(620,669,'两腿与调整',18,dim,1,'start');t(1010,669,'采信时留存',18,dim,1,'start')
box(33,707,362,106,'行情帧 / 查询',['event_at 只说明封装时间'],teal)
box(419,707,362,106,'参考汇率',['独立设更短的试算截止'],blue)
box(805,707,362,106,'交易依据',['实际用价随业务单保存'],gold)
save('03-data','若 A 缺失且 B、C 都新报 100，价格仍为 100，覆盖只剩 40%，试算应拒绝。')


// 04 | single subscription, milestones match contracts/stream.jsonl.
start('04','协作时序','上游断源，屏幕上的价格还能留多久','T 最后一次供价后断源，采样和设备连接保持运行。仅列出有变化的时刻。',1016)
const lifelines=[200,626,1052]
lifelines.forEach((x,i)=>{
  box(x-112,140,224,64,['客户端','Stream','Quote'][i],[],[ink,teal,blue][i])
  link([[x,204],[x,902]],'#92a8bd',false,true)
})
function msg(y,src,dst,label,c=line,dash=false) {
  const x=lifelines[src],X=lifelines[dst]
  arr(x,y,X,y,c,dash)
  t((x+X)/2,y-12,label,20,c,1)
}
function tag(y,v,c=ink){
  rect(24,y-26,134,42,bg[c],'none',9)
  t(91,y+2,v,19,c,1)
}
msg(248,1,0,'connected   ·   连接已就绪',teal)
msg(300,0,1,'subscribe   ·   price')
msg(300,2,1,'共享流已有一份完整快照',blue)
msg(355,1,0,'200   ·   订阅生效',teal)
msg(416,1,0,'live   ·   0.99995 USD',teal);tag(416,'T',teal)
msg(484,2,1,'无新观测，保留原报价时间',gold)
msg(527,1,0,'last_known   ·   末次报价',gold);tag(527,'T + 1 秒',gold)
msg(593,2,1,'全量空集   ·   展示期限已到',gold)
msg(635,1,0,'prices = []   ·   撤下行情',gold);tag(635,'T + 10 秒',gold)
msg(706,2,1,'新事件到达，数值未变',blue)
msg(750,1,0,'live   ·   新形成的 0.99995',teal);tag(750,'T + 12 秒',teal)
msg(823,0,1,'unsubscribe   ·   price')
msg(877,1,0,'200   ·   旧订阅不能再写',teal)
t(843,851,'共享流可继续服务其他连接',20,dim,0)
save('04-sequence','若连快照也收不到，设备仍须按原截止定时撤下。行情消息到达时间不能延长价格寿命。')

// 05 | deployment view with failover and scaling dimensions.
start('05','技术部署','连接、计算和外部配额分别扩容','箭头指向依赖。虚线表示备用流，接管后原流失去写入权。副本数仅为容量演算示例。',918)
lane(168,'入口与配置',ink)
box(191,136,492,97,'入口代理   /   HTTPS 与 WSS',['限速、升级、排空与连接分配'],ink)
box(759,136,409,97,'配置与发现   /   Nacos',['健康节点、权重、版本与生效时间'],plum)
t(997,278,'网关和行情节点订阅配置',19,plum,0)
arr(310,233,310,311)
link([[569,233],[569,275],[824,275],[824,311]])
t(329,279,'HTTP',18,dim,1,'start'); t(592,263,'WSS',18,dim,1,'start')
lane(338,'业务接入',ink)
box(191,311,290,120,'BFF 副本池',['按健康状态选择节点','按请求量和耗时扩容'],blue)
box(557,311,610,120,'Stream  ×  3',['每实例一条活动流，连接在实例内存中','按活跃连接、写等待与出口带宽扩容'],teal)
link([[335,431],[335,541]],blue)
link([[704,431],[704,477],[514,477],[514,541]],teal)
link([[994,431],[994,541]],gold,true,true)
t(295,492,'查询',19,blue,1)
t(637,507,'示例实例的活动流',19,teal,1)
t(1063,493,'切换候选',19,gold,1)
lane(568,'行情计算',ink)
box(191,541,459,126,'故障域 A   /   Quote A',['独立采样、内存快照','boot A  ·  seq 802'],blue)
box(709,541,458,126,'故障域 B   /   Quote B',['独立采样、内存快照','boot B  ·  seq 23'],blue)
arr(421,667,421,727,blue); arr(938,667,938,727,blue)
lane(751,'外部数据',ink)
box(191,727,976,84,'交易所 WS 与 HTTP',['每个 Quote 节点单独建连、独立限速。扩容前检查交易所配额。'],ink)
save('05-runtime','两个节点的序号不直接比较。切换时按订阅代次、批次时间和单币依据判断能否接管。')


async function render() {
  await Promise.all(tasks)
  const {marked} = await import(require('node:url').pathToFileURL(require.resolve('marked')).href)
  const contents = fs.readFileSync('README.md','utf8')
  const titles=[]
  const body=marked.parse(contents,{gfm:true})
    .replace(/<h2>(.*?)<\/h2>/g,(_,title)=>{
      const id='s'+title.substring(0,2)
      titles.push('<a href="#'+id+'"><b>'+title.slice(0,2)+'</b>'+title.slice(3)+'</a>')
      return '<h2 id="'+id+'">'+title+'</h2>'
    })
    .replace('<a href="index.html">离线阅读版</a>','<a href="README.md">Markdown 原稿</a>')
    .replaceAll('<table>','<div class="tablewrap"><table>').replaceAll('</table>','</table></div>')
    .replace(/<p><img src="(figures\/[\w.-]+\.png)" alt="([^"]+)"><\/p>/g,(_,p,alt)=>{
      const svg=fs.readFileSync(p.replace('.png','.svg')).toString('base64')
      return '<figure><a href="'+p+'" target="_blank" rel="noopener"><img src="data:image/svg+xml;base64,'+svg+'" alt="'+alt+'"></a><figcaption>'+alt+'　·　点图查看 PNG</figcaption></figure>'
    })
  if(titles.length!==11||(body.match(/<figure>/g)||[]).length!==5)throw Error('Missing headings or diagrams')
  const css=`
    :root{color-scheme:light;--ink:#152f49;--sea:#076c64;--rule:#dce5eb}
    *{box-sizing:border-box} html{scroll-padding-top:18px}
    body{margin:0;color:#273e52;background:#f3f7fa;font:16px/1.85 -apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans CJK SC",sans-serif}
    .layout{display:grid;grid-template-columns:256px minmax(0,1fr);max-width:1400px;margin:0 auto;align-items:start}
    aside{position:sticky;top:0;padding:38px 15px 24px 12px;max-height:100vh;overflow:auto}
    .logo{font-size:13px;font-weight:750;letter-spacing:.12em;color:var(--sea);padding:0 10px}
    summary{font-size:19px;font-weight:650;padding:12px 10px;cursor:pointer;color:var(--ink)}
    nav a{display:flex;gap:10px;padding:8px 10px;border-radius:6px;text-decoration:none;font-size:14px;line-height:1.55;color:#39556e}
    nav a:hover,nav a.current{color:var(--sea);background:#dff1ed}nav b{font:600 13px/1.8 ui-monospace,monospace;color:var(--sea)}
    main {background:white;padding:48px clamp(28px,4vw,72px) 100px;min-width:0;border-left:1px solid var(--rule);border-right:1px solid var(--rule)}
    h1,h2,h3,strong{color:var(--ink);line-height:1.5}
    h1+p a,h1+p strong{display:inline-block;white-space:nowrap}h1{font-size:clamp(28px,3vw,42px);margin:0;letter-spacing:.012em}
    h1+p{font-size:14px;line-height:2.1;padding-bottom:20px;border-bottom:2px solid var(--sea)}
    h1+p+p{padding:18px 22px;border-left:4px solid var(--sea);background:#ecf8f5;border-radius:0 8px 8px 0}
    h2{font-size:26px;border-top:1px solid var(--rule);margin-top:56px;padding-top:24px}
    h3{margin-top:32px;font-size:21px;color:var(--sea)}
    p,li,td{overflow-wrap:anywhere}p{margin:17px 0}
    li{padding-left:.25em;margin:.65em 0}ol,ul{padding-left:1.55em}
    a{color:#086967;text-underline-offset:3px}
    figure{margin:26px 0 30px}img{display:block;width:100%;border:1px solid var(--rule);border-radius:9px;cursor:zoom-in}
    figcaption{color:#557087;text-align:center;font-size:14px;padding-top:7px}
    .tablewrap,pre{overflow:auto;margin:20px 0 24px;border:1px solid var(--rule);border-radius:9px}
    table{border-collapse:collapse;font-size:14.5px;line-height:1.7;width:100%;min-width:640px}
    th{background:var(--ink);text-align:left;color:white;font-weight:600}
    td,th{padding:12px 14px;vertical-align:top}
    td{border-top:1px solid var(--rule);min-width:112px}td:first-child{font-weight:560;color:var(--ink)}
    tr:nth-child(even){background:#f5f9fb}
    code,pre{font: .92em/1.75 ui-monospace,SFMono-Regular,Menlo,monospace} code{background:#eaf2f7;padding:.11em .28em;border-radius:4px}
    pre{background:#112942;color:#e2f6f0;border:none;padding:20px}pre code{padding:0;background:none;font-size:1em}
    footer{margin-top:42px;padding-top:18px;border-top:1px solid var(--rule)}
    @media(max-width:920px){.layout{display:block}aside{position:static;max-height:none;padding:14px 14px 8px}
      nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr))}
      main{padding:24px 18px 50px;border:0}h2{font-size:22px;margin-top:38px}h3{font-size:19px} figcaption{font-size:12px}
      .tablewrap{scrollbar-width:thin}td,th{padding:10px}nav a{padding:5px 9px;font-size:13px}}
    @media screen and (max-width:680px){
      h1{font-size:clamp(19px,6.55vw,26px)}h1+p{display:flex;flex-wrap:wrap;gap:5px 13px;font-size:0;line-height:1.6}
      h1+p a,h1+p strong{font-size:14px}h1+p strong{width:100%}
      .tablewrap:has(td[data-label]){border:none;border-radius:0}
      table:has(td[data-label]),table:has(td[data-label]) tbody{display:block;min-width:0}
      table:has(td[data-label]) thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
      tr:has(td[data-label]){display:block;border-radius:9px;border:1px solid #d8e2ea;background:white;margin-bottom:16px;overflow:hidden}
      td[data-label]{display:block;padding:10px 14px;font-size:15px;font-weight:400}
      td[data-label]:first-child{background:#eaf1f6;border:0;font-weight:650}
      td[data-label]::before{display:block;content:attr(data-label);font-size:12px;font-weight:650;letter-spacing:.04em;color:var(--sea);margin-bottom:3px}
    }
    @media print{aside,footer,figcaption{display:none}.layout{display:block}main{border:none;padding:0}body{font-size:10.5pt}
      figure,tr,pre{break-inside:avoid}h2,h3{break-after:avoid}th{background:white;color:var(--ink)}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;color:var(--ink)}
      .tablewrap{overflow:visible}table{font-size:9pt;min-width:0}td,th{padding:6px;min-width:0}h2{margin-top:20px}}
  `
  fs.writeFileSync('index.html','<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>行情服务与流式网关技术方案</title><style>'+css+'</style></head><body id="top"><div class="layout"><aside><div class="logo">QUOTE   /   STREAM</div><details open><summary>评审目录</summary><nav>'+titles.join('')+'</nav></details></aside><main>'+body+'<footer><a href="#top">返回目录 ↑</a></footer></main></div><script>if(matchMedia("(max-width:920px)").matches)document.querySelector("details").open=false;for(const table of document.querySelectorAll("table")){const cols=Array.from(table.rows[0].cells,c=>c.textContent);for(const td of table.querySelectorAll("td"))td.dataset.label=cols[td.cellIndex]}const sections=[...document.querySelectorAll("h2")], nav=[...document.querySelectorAll("nav a")]; function select(){const id=sections.filter(s=>s.getBoundingClientRect().top<=64).at(-1)?.id; nav.forEach(a=>a.classList.toggle("current",a.hash==="#"+id))} addEventListener("scroll",select,{passive:true});select();</script></body></html>\n')
  console.log('完成 5 张 SVG、5 张 PNG 和 11 章离线阅读页')
}
render().catch(e=>{console.error(e);process.exitCode=1})
