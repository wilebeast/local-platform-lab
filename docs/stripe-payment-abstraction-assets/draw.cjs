// node draw.cjs             输出 SVG
// node draw.cjs --png       同时用 sharp 导出双倍分辨率 PNG
const fs = require('node:fs'), path = require('node:path')
const navy='#102D42', teal='#006758', sea='#B6F2D7', mint='#E0F5EC', paper='#FBFAF6',
      ink='#122F43', muted='#465F6E', rule='#C7D3D1', orange='#A83C20', peach='#FFE9DD',
      white='#FFFFFF', blue='#264F9C', ice='#E6EDFC'
const W=900, pad=42, jobs=[]
let marks=[], H, name
function put(s){marks.push(s)}
function esc(s){return String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')}
function rect(x,y,w,h,color,r=0,stroke='none',a=''){
  put('<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+color+'" stroke-width="2" stroke="'+stroke+'" '+a+'/>')
}
function circle(x,y,r,c){put('<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"/>')}
function line(x1,y1,x2,y2,c=rule,w=2,d=''){
  put('<line x1="'+x1+'" x2="'+x2+'" y1="'+y1+'" y2="'+y2+'" stroke="'+c+'" stroke-width="'+w+'" stroke-dasharray="'+d+'"/>')
}
function trace(d,c=teal,w=4,arrow=false){
  put('<path d="'+d+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linecap="round" stroke-linejoin="round" '+(arrow?'marker-end="url(#arr)"':'')+'/>')
}
function label(x,y,s,size=32,c=ink,b=500,align='start'){
  put('<text x="'+x+'" y="'+y+'" text-anchor="'+align+'" font-size="'+size+'" fill="'+c+'" font-weight="'+b+'">'+esc(s)+'</text>')
}
const mid=(x,y,s,z,c,b)=>label(x,y,s,z,c,b,'middle')
const end=(x,y,s,z,c,b)=>label(x,y,s,z,c,b,'end')
function start(id,h,title,desc){
  H=h; name=id; marks=[]
  put('<svg width="900" height="'+h+'" viewBox="0 0 900 '+h+'" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="t d"><title id="t">'+esc(title)+'</title><desc id="d">'+esc(desc)+'</desc>')
  put('<defs><marker id="arr" markerWidth="6" markerHeight="6" refX="5.2" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="'+teal+'"/></marker></defs>')
  put('<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, Hiragino Sans GB, sans-serif">')
  rect(0,0,W,H,paper); rect(42,36,22,22,teal,5)
  label(81,57,'架构师怎么做抽象   /   Stripe',26,teal,650)
  end(858,57,'图  '+id.slice(0,2)+'   /   04',26,muted,600)
  label(40,130,title,46,navy,700)
}
function finish(tip){
  line(pad,H-92,858,H-92)
  mid(450,H-36,tip,31,teal,650)
  put('</g></svg>')
  const s=marks.join('\n')+'\n'
  fs.writeFileSync(path.join(__dirname,name+'.svg'),s)
  if(process.argv.includes('--png')){
    const sharp=require('sharp')
    jobs.push(sharp(Buffer.from(s),{density:144}).png({palette:true,colours:256,compressionLevel:9}).toFile(path.join(__dirname,name+'.png')))
  }
}

start('01-matrix',870,'收款前和收款后，各要等谁？',
  '以早期 Charge 为界。普通卡、ACH、旧版 iDEAL 和历史比特币支付分别覆盖四种组合。')
label(43,185,'按 Stripe 早期接口比较，以创建 Charge 为界。',31,muted)
rect(240,225,618,79,navy,14)
mid(549,277,'创建后，多久知道收款结果？',33,white,650)
mid(390,361,'通常立即知道',32,teal,650)
mid(708,361,'还要等结果',32,teal,650)
mid(124,275,'创建前',31,navy,700)
mid(124,319,'还需要',30,muted)
mid(124,359,'顾客行动吗？',28,muted)
rect(43,393,174,162,white,15,rule)
rect(43,572,174,162,white,15,rule)
mid(130,487,'不用',37,navy,700)
mid(130,666,'需要',37,navy,700)
;[
  [240,393,navy,white,sea,'早期普通卡','提交后看结果'],
  [558,393,ice,navy,blue,'ACH 扣款','等银行处理'],
  [240,572,mint,navy,teal,'旧版 iDEAL','先去银行确认'],
  [558,572,peach,navy,orange,'早期比特币','先转账，再等确认']
].forEach(([x,y,b,t,c,h,a])=>{
  rect(x,y,300,162,b,15)
  mid(x+150,y+68,h,36,t,700)
  mid(x+150,y+119,a,29,c,550)
})
finish('最早的普通卡，恰好把两段等待都省掉了。')

start('02-handoff',1285,'顾客在银行授权后，谁接着收款？',
  '旧版 iDEAL 需等书店向 Stripe 创建 Charge。自动确认流程中，书店网页先向 Stripe 确认付款意图，顾客再去银行授权，随后由 Stripe 继续处理。')
label(43,187,'只有书店的通知处理程序在 10:00 至 17:00 停机。',30,muted)
const tracks=[238,662]
;[['旧版 iDEAL','书店在授权后发起收款',peach,orange],
  ['新版 iDEAL','采用自动确认',mint,teal]].forEach(([t,a,b,c],i)=>{
  rect(tracks[i]-196,224,392,115,b,17)
  mid(tracks[i],271,t,36,c,700)
  mid(tracks[i],315,a,30,c,550)
})
line(450,345,450,1168,rule,2,'6 8')
;[
 ['跳转银行前    /    书店向 Stripe 发了什么？',
  ['书店 → Stripe','只创建 Source'],
  ['书店 → Stripe','创建意图并提交确认']],
 ['10:00    /    顾客在银行授权付款',
  ['Stripe 等书店提交','创建 Charge 的请求'],
  ['Stripe 继续处理','无需书店再次确认']],
 ['16:00    /    旧版收款窗口到期',
  ['书店未发起收款','Stripe 自动发起退款'],
  ['假设收款已成功','书店还没处理通知']],
 ['17:00    /    书店程序恢复，核查结果',
  ['若仍要购买','顾客需重新付款'],
  ['核对收款记录','书店补办发货']]
].forEach(([when,oldV,newV],i)=>{
  const y=364+i*203
  rect(42,y,816,56,'#E5EBEC',8)
  mid(450,y+39,when,30,ink,630)
  tracks.forEach((x,k)=>{
    const [first,second]=k?newV:oldV
    const c=k?teal:orange
    if(i===3) rect(x-196,y+69,392,128,c,13)
    mid(x,y+115,first,31,i===3?white:muted,540)
    mid(x,y+167,second,34,i===3?white:c,680)
  })
})
finish('书店向 Stripe 提交确认，顾客向银行授权。')

start('03-attempts',935,'第一张卡失败，订单还可以继续付',
  '同一张订单 O7 关联同一收款意图 P1，保留卡 A 失败与卡 B 成功两次尝试。')
label(43,188,'顾客只买一本书，约定全额收款一次。编号为示意。',30,muted)
rect(42,229,816,94,navy,18)
label(71,289,'书店订单 O7',36,white,700)
end(827,289,'应收 10.99 欧元',35,sea,650)
trace('M450 325 V372',teal,4,true)
rect(42,381,816,148,mint,18)
mid(450,439,'同一收款意图 P1',38,teal,700)
mid(450,494,'第一次被拒后可以换卡，最后收款成功',31,teal,520)
trace('M450 530 V565 H238 V608',teal,4,true)
trace('M450 565 H662 V608',teal,4,true)
;[[42,peach,orange,'第一次 · 卡 A','C1  被拒绝','收款 0 欧元'],
  [466,ice,blue,'第二次 · 卡 B','C2  成功','收款 10.99 欧元']].forEach(([x,b,c,t,r,n])=>{
  rect(x,618,392,183,b,18)
  mid(x+196,666,t,30,muted,550)
  mid(x+196,724,r,38,c,700)
  mid(x+196,775,n,30,c,580)
})
finish('一笔购买，两次尝试，保留两条 Charge 记录。')

start('04-retry',975,'同样说“再试一次”，该换哪个编号？',
  '比较创建响应丢失、换卡继续支付、新购第二单三种情况。K1 为一次创建调用的幂等键。')
label(43,187,'O7 是订单，P1 是收款意图，K1 是创建 P1 的幂等键。',29,muted)
;[
 ['01','创建成功，返回途中断网','保留 O7，复用 K1 找回 P1','幂等键有效期内，按原参数重试创建。',mint,teal],
 ['02','卡 A 明确被拒，顾客换卡','保留 O7 和 P1，换成卡 B','确认是新的操作，不能沿用创建时的 K1。',ice,blue],
 ['03','顾客决定另下一单','新订单 O8，新意图 P2','创建 P2 用新键。即便书名和金额都一样。',peach,orange]
].forEach(([no,t,r,d,b,c],i)=>{
  const y=227+i*213
  rect(42,y,816,193,b,17)
  rect(65,y+23,65,52,c,10)
  mid(97,y+60,no,30,white,700)
  label(152,y+62,t,34,ink,650)
  label(68,y+117,r,34,c,700)
  label(68,y+165,d,30,muted,520)
})
finish('分别认清这次购买、这笔收款、这一次调用。')

Promise.all(jobs).catch(e=>{console.error(e); process.exitCode=1})
