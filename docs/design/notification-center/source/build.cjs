// Rebuild offline index.html after running python3 draw.py.
// Requires Node 22+ and marked 17 on the module path. Only use with trusted local Markdown.
const fs = require('node:fs')
const path = require('node:path')
const { marked } = require('marked')
const dir = path.resolve(__dirname,'..')
const read = name => fs.readFileSync(path.join(dir, name),'utf8')
const memo = read('README.md').replace(/^\[打开离线交互图集\].*$/m,'')
const sections = [], figures = []
const body = marked.parse(memo)
  .replace(/<h1>.*?<\/h1>/,'')
  .replace(/<h2>(\d\d)　([^ ]+) (.*?)<\/h2>/g, (_,num,title,question)=>{
    sections.push({num,title,question})
    return '<h2 id="s'+num+'"><small>SECTION '+num+'　 /　'+title+'</small>'+question+'</h2>'
  })
  .replace(/<p><img src="figures\/([^"]+)" alt="([^"]+)"\s*\/?><\/p>/g,(_,file,alt)=>{
    const raw = read('figures/'+file)
    const b64 = Buffer.from(raw).toString('base64')
    const [,width,height] = raw.match(/width="(\d+)" height="(\d+)"/)
    const id = file.split('-')[0].toUpperCase()
    figures.push({file,id,alt})
    return '<figure id="fig'+id+'"><button class="open" aria-label="放大'+alt+'" data-file="'+file+'"><img width="'+width+'" height="'+height+'" alt="'+alt+'" src="data:image/svg+xml;base64,'+b64+'"><span>＋ 放大</span></button></figure>'
  })
  .replace(/<table>/g,'<div class="tbl" tabindex="0" aria-label="表格可左右滑动"><table>')
  .replace(/<\/table>/g,'</table></div>')
  .replace('<!--CAPABILITY-MAP-->',()=>read('source/capabilities.fragment.html'))
  .replace('<!--SERVICE-MAP-->',()=>read('source/services.fragment.html'))
  .replace('<!--TABLE-MAP-->',()=>read('source/tables.fragment.html'))
  .replace('<!--REPLAY-->',()=>read('source/replay.fragment.html'))
if(figures.length!==20 || sections.length!==7 || !body.includes('id="tablemap"') || !body.includes('id="replay"') || !body.includes('id="servicemap"') || !body.includes('id="capmap"')) throw Error('Check document headings, figure links and replay placeholder')
const nav = sections.map(s=>'<a href="#s'+s.num+'"><b>'+s.num+'</b>'+s.title+'</a>').join('')
const selectNav=sections.map(s=>'<option value="s'+s.num+'">'+s.num+'　'+s.title+'</option>').join('')
const figNav = figures.map(f=>'<a href="#fig'+f.id+'">'+f.alt.replace(/^图 /,'')+'</a>').join('')
const page = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>通知中心服务 · 从一封邮件推导五层架构</title>
<style>
:root{--ink:#102e41;--muted:#486278;--accent:#00685f;--line:#d7e2e6;--paper:#f6f9fa;--soft:#e5f4ef;--rail:262px;scroll-padding-top:28px}
*{box-sizing:border-box}
body{font:16px/1.9 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--ink);margin:0;background:var(--paper)}
button,select,a{font:inherit;color:inherit;cursor:pointer}
button{border:1px solid var(--line);background:white;padding:6px 12px;border-radius:8px}
a{color:var(--accent);text-underline-offset:4px}
:focus-visible{outline:3px solid #206ace;outline-offset:2px}
#meter{position:fixed;top:0;left:0;height:3px;width:0;background:#008574;z-index:10}
.layout{max-width:1550px;margin:auto;display:grid;grid-template-columns:var(--rail) minmax(0,1fr)}
aside{position:sticky;top:0;height:100dvh;padding:40px 20px;overflow:auto;background:var(--paper)}
.brand{font-size:21px;line-height:1.4;margin:0 12px 30px;font-weight:760}
.brand span{display:block;color:var(--accent);font-size:11px;letter-spacing:1.9px;margin-bottom:8px}
nav a,aside details a{display:block;text-decoration:none;line-height:1.5;font-weight:540;padding:10px 14px;margin:4px 0;color:var(--muted);font-size:15px;border-radius:7px}
nav a b{font:600 12px ui-monospace,monospace;margin-right:16px}
nav a.on,nav a:hover,aside details a:hover{background:var(--soft);color:var(--accent);font-weight:660}
nav a.special + a.special{margin-top:6px;background:var(--accent)}
nav a.special{margin-top:18px;background:var(--ink);color:white;padding:12px 17px}
aside details{margin:18px 0 30px;border-top:1px solid var(--line);font-size:14px}
summary{padding:16px 12px 6px;cursor:pointer;font-weight:650}
aside details a{font-size:13px}
.sidefoot{font-size:13px;padding:12px;color:var(--muted)}
#compact{display:none}
main{min-width:0;background:white;padding:48px clamp(30px,4vw,74px) 96px;border-inline:1px solid var(--line)}
.hero{border-bottom:1px solid var(--line);padding-bottom:30px;margin-bottom:28px}
.eyebrow,h2 small{font-size:14px;font-weight:700;letter-spacing:1.5px;color:var(--accent)}
h1,h2,h3{line-height:1.4;letter-spacing:-.02em;text-wrap:pretty}
h1{font-size:clamp(28px,3vw,43px);margin:14px 0 6px}
.hero .sub{font-size:16px;color:var(--muted)}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:21px}
.actions a,.actions button{font-size:14px;display:inline-block;text-decoration:none;line-height:21px;padding:9px 15px;border:1px solid var(--line);border-radius:7px;font-weight:600;background:white;color:var(--ink)}
.actions a:first-child{color:white;background:var(--accent);border-color:var(--accent)}
.actions a:hover,.actions button:hover,dialog button:hover{box-shadow:0 1px 8px #133c4728}
h2{font-size:clamp(24px,2.4vw,34px);border-top:2px solid var(--ink);padding-top:24px;margin:68px 0 22px}
h2 small{display:block;margin:0 0 10px}
h3{margin:36px 0 12px;font-size:22px}
main>h4{font-size:18px;line-height:1.55;color:#164f53;margin:30px 0 10px}
p{margin:16px 0}
p,li,td{overflow-wrap:anywhere}
li{margin-bottom:10px}
ol,ul{padding-left:1.5em}
strong{color:#0f4a48}
blockquote{margin:25px 0;background:#f1f8f6;border-radius:0 8px 8px 0;border-left:4px solid var(--accent);padding:4px 20px;font-size:15px}
figure{margin:24px 0;scroll-margin-top:20px;break-inside:avoid}
.open{display:block;position:relative;width:100%;padding:0;border:1px solid var(--line);border-radius:12px;cursor:zoom-in;overflow:hidden;box-shadow:0 4px 18px #142d4110}
.open:hover{border-color:var(--accent)}
.open img{display:block;width:100%;height:auto}
.open span{position:absolute;right:8px;bottom:7px;padding:2px 8px;font-size:12px;color:var(--accent);font-weight:650;border-radius:5px;background:var(--soft);opacity:0}
.open:hover span,.open:focus-visible span{opacity:1}
.tbl{overflow:auto;border:1px solid var(--line);border-radius:10px;margin:24px 0}
table{border-spacing:0;border-collapse:collapse;width:100%;min-width:760px;line-height:1.72;font-size:14px}
th,td{padding:13px 15px;vertical-align:top;text-align:left;min-width:110px}
th{background:#ebf2f6}
td{border-top:1px solid var(--line)}
td:first-child{font-weight:650}
tbody tr:nth-child(even){background:#fafcfd}
tbody tr:hover{background:#f2f9f7}
code{font: .91em/1.65 ui-monospace,"SFMono-Regular",Menlo,Consolas,monospace;background:#eff4f6;color:#134c61;padding:2px 4px;border-radius:4px;overflow-wrap:anywhere}
pre{padding:15px 19px;border-radius:9px;overflow:auto;background:var(--ink)}
pre code{background:transparent;color:#d2f7f1}
dialog{width:98vw;max-width:none;height:96dvh;max-height:none;border:none;padding:0;background:#ecf1f3;border-radius:10px;color:var(--ink)}
dialog::backdrop{background:#0b2436c7}
dialog[open]{display:flex;flex-direction:column}
body:has(dialog[open]){overflow:hidden}
#tools{display:flex;gap:6px;align-items:center;flex-wrap:wrap;padding:10px 14px;border-bottom:1px solid var(--line);background:white;font-size:14px}
#tools strong{flex:1 1 280px;line-height:1.5}
#tools button,#tools a{padding:5px 10px}
#close{background:var(--ink);color:white}
#canvas{overflow:auto;flex:1;overscroll-behavior:contain}
#full{display:block;height:auto;margin:0 auto}
@media(max-width:1050px){
 aside{display:none}.layout{display:block}main{border:0;padding:27px clamp(16px,4vw,42px) 64px}
 :root{scroll-padding-top:72px}
 #compact{position:sticky;top:0;z-index:5;display:flex;gap:12px;align-items:center;padding:10px 16px;background:var(--paper);font-size:14px;border-bottom:1px solid var(--line)}
 #compact select{padding:6px;background:white;flex:1;min-width:0;border:1px solid var(--line);border-radius:6px}
}
@media(max-width:620px){
 body{font-size:15px;line-height:1.82}
 .hero .sub{font-size:14px}
 .actions{display:grid;grid-template-columns:1fr 1fr}.actions a,.actions button{text-align:center;font-size:13px;padding:8px 6px}
 h3{font-size:19px}blockquote{padding:1px 13px}
 figure{margin:12px 0}
 .open span{position:static;display:block;opacity:1;background:#f3f8f8;border-radius:0}
 .tbl:before{content:"左右滑动查看表格　↔";display:block;padding:6px 10px;font-size:12px;font-weight:550;color:var(--muted)}
 th,td{padding:11px 12px}
 #tools strong{flex:1 1 100%}
 #tools{gap:3px;padding:9px;font-size:13px}
 #tools button,#tools a{padding:5px 8px}
}
@media print{
 @page{size:A4;margin:13mm}
 body{background:white;font-size:10pt;line-height:1.6}
 .layout{display:block}main{padding:0;border:none}
 #compact,aside,.actions,#meter,dialog,.open span,.tbl:before{display:none!important}
 .open{border:none;box-shadow:none}
 h2,h3{break-after:avoid;margin:18px 0 10px}
 h2{font-size:18pt}h3{font-size:14pt}
 .tbl,pre{overflow:visible}table{min-width:0;font-size:8pt}
 th,td{min-width:0;padding:6px;overflow-wrap:anywhere}
 tr{break-inside:avoid}code,pre code{white-space:pre-wrap;color:var(--ink)}
}
</style>
</head>
<body>
<div id="meter"></div>
<div id="compact"><select aria-label="跳至章节"><option value="top">通知中心 · 目录</option>@@SELECT@@</select><a href="#replay">邮件推演</a></div>
<div class="layout" id="top">
<aside><div class="brand"><span>ARCHITECTURE NOTES</span>通知中心服务</div>
<nav aria-label="章节"><a href="#top">概览</a>@@NAV@@<a class="special" href="#capmap">能力与模块对照</a><a class="special" href="#servicemap">微服务边界对照</a><a class="special" href="#tablemap">模块与数据表对照</a><a class="special" href="#replay">▷　邮件投递推演</a></nav>
<details><summary>查看 20 张图</summary>@@FIG@@</details>
<div class="sidefoot">目标方案评审稿<br>一期范围 · 邮件<br>图文及推演均可离线查看</div></aside>
<main>
<header class="hero">
<div class="eyebrow">通知中心服务　 /　 架构设计与评审</div>
<h1>从一封邮件推导五层架构</h1>
<div class="sub">20 张图　·　21 张数据表　·　4 个可切换的投递场景</div>
<div class="actions"><a href="#s01">从注册流程开始</a><a href="#fig03">业务架构图</a><a href="#capmap">能力与模块对照</a><a href="#fig05A">一期服务边界</a><a href="#servicemap">微服务拆分推演</a><a href="#tablemap">筛选 21 张表</a><a href="#s05">技术架构推导</a><a href="#replay">推演邮件 701</a><a href="#s07">查看待定项</a><button id="print">打印文档</button></div>
</header>
@@BODY@@
</main>
</div>
<dialog id="viewer" aria-labelledby="caption">
<div id="tools"><strong id="caption"></strong>
<button id="prev" aria-label="上一张图">←</button><button id="next" aria-label="下一张图">→</button>
<button id="smaller" aria-label="缩小">−</button><button id="fit">适应宽度</button><button id="larger" aria-label="放大">＋</button>
<a id="save" download>下载 SVG</a><button id="close">关闭</button></div>
<div id="canvas" tabindex="0"><img id="full" alt=""></div>
</dialog>
<script>
(function(){
  const one=s=>document.querySelector(s), many=s=>Array.from(document.querySelectorAll(s))
  // Derive all assignments from the Markdown table, which remains available without JavaScript.
  const map=one('#capmap'), summary=map.nextElementSibling
  const cases=Array.from(summary.querySelectorAll('tbody tr'),tr=>Array.from(tr.cells,x=>x.textContent.trim()))
  const names=['业务接入','外发管理','站内信箱','调度与恢复','通道执行','用户与目标','规则判断','内容与附件']
  const cells=names.map((name,i)=>{
    const cell=document.createElement('div')
    cell.textContent='A'+(i+1)+' '+name
    cell.appendChild(document.createElement('small'))
    map.querySelector('.owners').appendChild(cell)
    return cell
  })
  const choices=cases.map(([name],index)=>{
    const button=document.createElement('button')
    button.textContent=name
    button.onclick=()=>renderMap(index)
    map.querySelector('.choices').appendChild(button)
    return button
  })
  function renderMap(index){
    const [,primary,support,example]=cases[index]
    choices.forEach((el,i)=>el.setAttribute('aria-pressed',String(i===index)))
    cells.forEach((el,i)=>{
      const id='A'+(i+1)
      const role=primary.includes(id)?'primary':support.includes(id)?'support':'other'
      el.dataset.role=role
      el.querySelector('small').textContent={primary:'主责',support:'协作',other:'未列入本例'}[role]
    })
    for(const [key,value] of Object.entries({primary,support,example}))map.querySelector('.'+key).textContent=value
  }
  const switchView=map.querySelector('footer button')
  summary.id='all-capabilities'
  switchView.onclick=()=>{
    const folded=map.classList.toggle('folded')
    switchView.textContent=folded?'展开完整对照表':'收起完整对照表'
    switchView.setAttribute('aria-expanded',String(!folded))
  }
  map.classList.add('folded')
  renderMap(0)
  map.hidden=false

  // Follow a module across both service designs using the original Markdown rows.
  const services=one('#servicemap'), partitions=services.nextElementSibling
  partitions.id='all-services'
  const assignments=Array.from(partitions.querySelectorAll('tbody tr'),tr=>Array.from(tr.cells,cell=>cell.textContent.trim()))
  const moduleButtons=assignments.map(([name],index)=>{
    const button=document.createElement('button')
    button.type='button'
    button.textContent=name
    button.onclick=()=>showAssignment(index)
    services.querySelector('.modules').appendChild(button)
    return button
  })
  function showAssignment(index){
    moduleButtons.forEach((btn,i)=>btn.setAttribute('aria-pressed',String(i===index)))
    many('#servicemap .allocation span').forEach((cell,i)=>cell.textContent=assignments[index][i+1])
  }
  services.classList.add('folded')
  const toggleServices=services.querySelector('footer button')
  toggleServices.onclick=()=>{
    const folded=services.classList.toggle('folded')
    toggleServices.textContent=folded?'展开八模块对照表':'收起八模块对照表'
    toggleServices.setAttribute('aria-expanded',String(!folded))
  }
  showAssignment(5)
  services.hidden=false

  // Use the same table for the filter, static reading and print.
  const catalog=one('#tablemap'), inventory=catalog.nextElementSibling
  const owner=one('#owner'), plans=many('#tablemap [data-plan]')
  names.forEach((name,i)=>owner.add(new Option('A'+(i+1)+' '+name,'A'+(i+1))))
  const headings=Array.from(inventory.querySelectorAll('th'),h=>h.textContent)
  const records=Array.from(inventory.querySelectorAll('tbody tr'),tr=>{
    Array.from(tr.cells,(td,i)=>td.dataset.field=headings[i])
    return {tr, id:tr.cells[0].textContent.trim().slice(0,3), owner:tr.cells[1].textContent.trim()}
  })
  const scopes={
    all:'原案列出的全部表，包含推送和站内信。下方最后一列说明邮件一期的处理建议。',
    mail:'保留 T01–T13。假设用户资料另有存储位置，未来能可靠重建成员进度。',
    merge:'将 T02 状态字段并入 T01，仍需校验状态版本。活动任务和尝试日志分别保存。',
    cursor:'保留 T02，另加 T21。须能取得账户成员增量，用户资料仍需单独确认。',
    both:'T02 合入 T01，同时提前建 T21。与邮件起点数量相同，表名和职责不同。',
    later:'以邮件 13 张方案为基准。若成员进度不能重建，T21 须提前，剩余 7 张。'
  }
  let currentPlan='all'
  function renderTables(plan){
    currentPlan=plan
    plans.forEach(btn=>btn.setAttribute('aria-pressed',String(plan===btn.dataset.plan)))
    const merge=plan==='merge'||plan==='both', cursor=plan==='cursor'||plan==='both'
    let visible=0,total=0
    for(const row of records){
      const base=row.id<='T13'
      const include=plan==='all'||(plan==='later' ? !base :
        (base&&!(merge&&row.id==='T02')) || (cursor&&row.id==='T21'))
      const show=include&&(!owner.value||owner.value===row.owner)
      row.tr.classList.toggle('omit',!show)
      if(include)total++
      if(show)visible++
    }
    catalog.classList.toggle('empty',!visible)
    one('#tablemap .scope-note').textContent=scopes[plan]
    const extra=owner.value==='A1'?'。A1 负责验权与分派，原案未分配独立业务表。':
      !visible?'。当前范围没有该模块维护的表。':''
    one('#tablemap output').textContent='本范围共 '+total+' 张，当前显示 '+visible+' 张'+extra
  }
  plans.forEach(btn=>btn.onclick=()=>renderTables(btn.dataset.plan))
  owner.onchange=()=>renderTables(currentPlan)
  one('#tablemap .reset').onclick=()=>{owner.value='';renderTables('all')}
  renderTables('all')
  catalog.hidden=false

  const viewer=one('#viewer'), full=one('#full'), canvas=one('#canvas'), buttons=many('.open')
  let current=0, scale=1
  function resize(n){
    scale=Math.min(6,Math.max(.65,n))
    full.style.width=Math.round(canvas.clientWidth*scale)+'px'
  }
  function show(i){
    current=(i+buttons.length)%buttons.length
    const btn=buttons[current], img=btn.querySelector('img')
    one('#caption').textContent=full.alt=img.alt
    full.src=one('#save').href=img.src
    one('#save').download=btn.dataset.file
    if(!viewer.open)viewer.showModal()
    resize(canvas.clientWidth<720?Math.min(3,980/canvas.clientWidth):1)
    canvas.scrollTo(0,0)
  }
  buttons.forEach((b,i)=>b.onclick=()=>show(i))
  one('#close').onclick=()=>viewer.close()
  one('#fit').onclick=()=>resize(1)
  one('#larger').onclick=()=>resize(scale*1.25)
  one('#smaller').onclick=()=>resize(scale/1.25)
  one('#prev').onclick=()=>show(current-1)
  one('#next').onclick=()=>show(current+1)
  one('#print').onclick=()=>window.print()
  viewer.addEventListener('keydown',e=>{
    if(e.target===canvas)return
    if(e.key==='ArrowLeft')show(current-1)
    if(e.key==='ArrowRight')show(current+1)
  })
  const links=many('nav a:not(.special)'), sections=many('main h2'), menu=one('#compact select')
  menu.onchange=()=>{location.hash=menu.value;menu.blur()}
  function update(){
    let index=0
    sections.forEach((s,i)=>{if(s.getBoundingClientRect().top<115)index=i+1})
    links.forEach((a,i)=>a.classList.toggle('on',index===i))
    if(document.activeElement!==menu)menu.selectedIndex=index
    const extent=document.documentElement.scrollHeight-innerHeight
    one('#meter').style.width=(extent?100*scrollY/extent:0)+'%'
  }
  window.addEventListener('scroll',update,{passive:true})
  window.addEventListener('resize',()=>{update();if(viewer.open)resize(scale)})
  update()
})();
</script>
</body></html>`
fs.writeFileSync(path.join(dir,'index.html'),page.replace('@@SELECT@@',selectNav).replace('@@NAV@@',nav).replace('@@FIG@@',figNav).replace('@@BODY@@',()=>body)+'\n')
