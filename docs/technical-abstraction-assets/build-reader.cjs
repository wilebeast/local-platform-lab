// Requires Node.js with marked. Writes an offline reading page, with local PNGs by default.
const fs=require('node:fs'),path=require('node:path'),{marked}=require('marked')
const raw=fs.readFileSync(path.join(__dirname,'../wechat-technical-design-abstraction.md'),'utf8')
const [heading,...lines]=raw.split('\n')
const title=heading.slice(2)
const offline=process.argv.includes('--standalone')
const demo=`
<section id="clock" aria-labelledby="demo-title">
<span class="eyebrow">交互演示 · 锁价尚未使用</span>
<h3 id="demo-title">把时钟拨到第 <output id="second">12</output> 秒</h3>
<label for="time">从 12:00:00 开始，拖动滑块看三种判断</label>
<input id="time" type="range" min="0" max="72" step="1" value="12">
<div class="jumps" role="group" aria-label="选择第几秒">
${[2,5,12,31,32,60].map(n=>'<button type="button" data-t="'+n+'">'+n+' 秒</button>').join('')}
</div>
<label class="check"><input type="checkbox" id="recover">第 12 秒更新一次，汇率变成 7.10</label>
<div aria-live="polite" aria-atomic="true">
<div class="pair"><span>首页展示</span><b id="display"></b></div>
<div class="pair"><span>新试算 · 100 美元</span><b id="estimate"></b></div>
<div class="pair"><span>小林的 Q17</span><b id="locked"></b></div>
<div id="why"></div>
</div>
</section>
<script>
(function(){
const by=id=>document.getElementById(id)
function set(id,yes,s){
 const el=by(id)
 el.textContent=s
 el.className=yes?'yes':'no'
}
function refresh(){
 const t=Number(by('time').value)
 const changed=by('recover').checked && t>=12
 const age=t-(changed?12:0)
 by('second').textContent=t
 document.querySelectorAll('[data-t]').forEach(btn=>btn.setAttribute('aria-pressed', Number(btn.dataset.t)===t))
 set('display',age<60,age<60?(changed?'7.10':'7.20'):'已隐藏')
 set('estimate',age<5,age<5?(changed?'708 元':'718 元'):'等新行情')
 const live=t>=2&&t<32
 set('locked',live,t<2?'未签发':live?'可按 718 元确认':'已到期')
 by('why').textContent='最近一条行情距今 '+age+' 秒。'+(t<2?'第 2 秒才签发锁价。':live?'锁价还有 '+(32-t)+' 秒到期。':'第 32 秒起，不能用 Q17 发起新兑换。')
}
document.querySelectorAll('[data-t]').forEach(btn=>btn.addEventListener('click',()=>{by('time').value=btn.dataset.t;refresh()}))
by('time').addEventListener('input', refresh)
by('recover').addEventListener('change',refresh)
refresh()
})()
</script>`
let count=0
let body=marked.parse(lines.join('\n').split('[随文材料｜')[0])
.replace(/<p><img src="technical-abstraction-assets\/([a-z0-9-]+\.png)" alt="([^"]+)"><\/p>/g,(_,file,alt)=>{
 count++
 const buf=fs.readFileSync(path.join(__dirname,file))
 const src=offline?'data:image/png;base64,'+buf.toString('base64'):file
 return '<figure><img width="'+buf.readUInt32BE(16)+'" height="'+buf.readUInt32BE(20)+'" alt="'+alt+'" src="'+src+'"></figure>'
})
.replace('<h2>五、',demo+'\n<h2>五、')
if(count!==5||!body.includes('id="clock"'))throw new Error("正文或配图结构已调整")
const page=`<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${title}</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#edf1ee;color:#243b49;font:17px/1.88 "PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
main{max-width:742px;margin:18px auto;background:white;padding:44px 58px 74px}
h1,h2,h3,b,strong{color:#122f43;font-weight:680}h1,h2,h3{line-height:1.44;text-wrap:pretty}h1{font-size:32px;margin:.32em 0 .75em;letter-spacing:-.025em}h2{font-size:24px;margin:1.85em 0 .7em}h3{font-size:20px;margin-top:1.35em}.eyebrow,a{color:#006758}.eyebrow{font-size:14px;font-weight:680;letter-spacing:.04em}
a{text-underline-offset:.2em}nav a{display:inline-block;font-size:15px;background:#e0f5ec;border-radius:6px;padding:4px 12px;text-decoration:none}
p{margin:1.05em 0}hr{border:0;border-top:1px solid #c7d3d1;margin:2em 0}strong{background:linear-gradient(transparent 74%,#e0f5ec 74%)}blockquote{margin:1.3em 0;border-left:4px solid #006758;background:#f3f8f5;padding:.4em 1.1em}blockquote p{margin:.4em 0}img{width:100%;height:auto;display:block}figure{margin:24px 0}
ul{padding-left:1.35em}li{margin:.6em 0}code{background:#f2f6f8;border-radius:4px;padding:.15em .3em;font: .88em/1.65 Menlo,monospace}
pre{line-height:1.5;padding:18px 20px;border-radius:10px;background:#102d42;color:#f1fffa;white-space:pre-wrap;overflow-wrap:anywhere}pre code{color:inherit;padding:0;background:none;font-size:14px}
table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.62}td,th{text-align:left;padding:10px 8px;border-bottom:1px solid #d6e2e1;vertical-align:top}th{background:#e9f5f1;color:#085744}td:first-child{font-weight:600}tbody tr:nth-child(even){background:#f7f9f8}
section{margin:1.8em 0;padding:24px;background:#f6faf8;border:1px solid #b3d3cb;border-radius:15px;font-size:15px;scroll-margin-top:15px}section h3{font-size:26px;margin:.36em 0}output{color:#006758;font-variant-numeric:tabular-nums}input{accent-color:#006758}input[type=range]{width:100%;display:block;margin:12px 0 8px;min-height:32px;cursor:pointer}
.jumps{display:flex;gap:6px;flex-wrap:wrap}button{font:inherit;line-height:1.6;color:#143c4c;border:1px solid #bbcec8;background:white;padding:5px 2px;flex:1;border-radius:7px;cursor:pointer;white-space:nowrap}button[aria-pressed=true]{background:#006758;color:white;border-color:#006758}
.check{display:flex;align-items:center;gap:8px;margin:16px 0;cursor:pointer}input[type=checkbox]{width:18px;height:18px;margin:0}.pair{display:flex;align-items:center;justify-content:space-between;padding:9px 1px;gap:5px;border-top:1px solid #d4e9df}.yes{color:#006758}.no{color:#a83c20}#why{color:#3e5a66;margin:8px 0 0;font-size:14px}
@media(max-width:660px){body{background:white}main{margin:0;padding:24px 20px 45px}h1{font-size:26px;text-wrap:balance}h2{font-size:22px}pre{padding:13px}pre code{font-size:12px}td,th{padding:8px 5px;font-size:14px}figure{margin:23px -10px}section{padding:16px;margin:22px -6px}.jumps{gap:4px}button{font-size:14px}}
@media(max-width:360px){section{font-size:14px}button{font-size:12px}.pair{font-size:13px}pre code{font-size:11px}}
</style></head>
<body><main><div class="eyebrow">架构师的商业思维与工程实践　/　11</div><h1>${title.replace('？一','？<br>一')}</h1><nav><a href="#clock">试一试　拖动时间线 ↓</a></nav>
${body}
</main></body></html>\n`
if(offline)process.stdout.write(page)
else fs.writeFileSync(path.join(__dirname,'read.html'),page)
