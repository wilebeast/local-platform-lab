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
  label(81,57,'技术方案怎么做抽象',26,teal,650)
  end(858,57,'图  '+id.slice(0,2)+'   /   05',26,muted,600)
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

start('01-decisions',886,'第 12 秒，三个人在等你答复','同一时刻，首页能展示参考价，另一位客户不能新试算，已锁价的小林可以确认。')
rect(42,174,816,180,navy,22)
label(78,229,'12:00:12',39,sea,650)
label(78,303,'1 美元  ≈  7.20 元',48,white,700)
end(818,228,'上次观测  12:00:00',30,white)
end(818,302,'已过去 12 秒',32,sea,600)
;[
  ['首页还能显示 7.20 吗？','展示期限为 60 秒','能',mint,teal],
  ['能给新客户试算吗？','新试算要求行情不足 5 秒','不能',peach,orange],
  ['小林还能确认 718 元吗？','第 2 秒锁价，第 32 秒到期','能',mint,teal]
].forEach(([q,a,ok,bg,c],i)=>{
  const y=386+i*133
  if(i)line(42,y-8,858,y-8)
  label(52,y+41,q,36,navy,650);label(52,y+89,a,30,muted)
  rect(699,y+6,152,89,bg,44)
  mid(775,y+65,ok,38,c,750)
})
finish('先问清楚，谁要拿这个价格做什么？')

start('02-observation',932,'同样的行情，两家报出不同的数字','统一的是市场参考口径和每单位汇率。两条观测仍保留各自的时间和来源。')
;[[42,'甲','7.20','每 1 美元','7.20 ÷ 1'],[470,'乙','720.00','每 100 美元','720 ÷ 100']].forEach(([x,id,v,u,f])=>{
  const cx=x+194
  rect(x,176,388,209,white,16,rule)
  mid(cx,229,'来源 '+id+'   /   '+u,30,muted,550)
  mid(cx,312,v,68,navy,700)
  mid(cx,360,'人民币元',28,muted)
  line(cx,385,cx,418,teal,4)
  mid(cx,456,f,33,teal,650)
  trace('M'+cx+' 478v49',teal,4,true)
})
rect(42,544,816,253,navy,20)
mid(450,603,'统一为每 1 美元的市场参考价',34,sea,600)
line(80,632,820,632,'#486273')
label(98,695,'甲',34,white,600);label(216,695,'7.20 元',37,white,650);end(805,695,'观测于 12:00:00',30,white)
label(98,759,'乙',34,white,600);label(216,759,'7.20 元',37,white,650);end(805,759,'观测于 12:00:00',30,white)
finish('统一报价单位，保留每条观测的来源。')

start('03-clocks',901,'行情和承诺，各有自己的钟','从十二点整开始计时，展示到第 60 秒，试算到第 5 秒，已签发的锁价凭证从第 2 秒有效到第 32 秒，不包含截止时刻。')
label(42,191,'从 12:00:00 起计秒，彩色区间不含右端点。',31,muted)
const X=t=>78+t*12.4
;[[0,60,'展示参考价','从观测时算 60 秒',teal],[0,5,'新客户试算','从观测时算 5 秒',orange],[2,32,'小林的锁价','从签发时算 30 秒',blue]].forEach(([a,b,n,f,c],i)=>{
  const y=295+i*174
  label(48,y-37,n,34,c,650); label(305,y-37,f,29,muted)
  rect(X(0),y,744,30,'#E0E6E7',8)
  rect(X(a),y,X(b)-X(a),30,c,7)
  mid(X(a),y+76,a,30,c,650)
  mid(X(b),y+76,b,30,c,650)
})
;[295,469,643].forEach((y,i)=>{
  const x=X(12)
  line(x,y-16,x,y+46,ink,3)
  circle(x,y+15,12,white);circle(x,y+15,8,ink)
  label(x+17,y+75,'第 12 秒',28,ink,600)
  end(852,y-37,['可展示','已超时','可确认'][i],30,i===1?orange:teal,650)
})
finish('第 31 秒，行情已旧，锁价还剩 1 秒。')

start('04-boundaries',1155,'确认兑换时，还需要再查行情吗？','逻辑模块和数据依赖。箭头表示交付内容。展示、试算使用市场观测，签发凭证时重验，确认用已签发的凭证。')
label(44,190,'锁价产品的职责图   /   箭头表示交给下游的数据',29,muted)
function box(x,y,w,h,bg,title,desc,c=navy,sub=muted){
  rect(x,y,w,h,bg,18,bg===white?rule:'none')
  mid(x+w/2,y+h/2-9,title,36,c,680)
  mid(x+w/2,y+h/2+42,desc,29,sub)
}
box(42,240,816,138,navy,'行情接入','统一方向、单位和观测时间',white,sea)
;[232,668].forEach(x=>{
  line(x,378,x,413,teal,4)
  mid(x,453,'市场观测',30,teal,600)
  trace('M'+x+' 472v39',teal,4,true)
})
box(42,525,380,146,mint,'首页展示','判断 60 秒展示期限',teal,teal)
box(478,525,380,146,ice,'报价与锁价','检查行情，计算金额',blue,blue)
mid(232,744,'可以继续显示 7.20',30,ink,600)
mid(232,792,'不授予交易权利',29,muted)
trace('M668 671v30',teal,4,true)
rect(480,712,376,104,white,12,teal)
mid(668,754,'锁价凭证 Q17',32,teal,680)
mid(668,795,'小林 · 100 美元 → 718 元',27,ink)
trace('M668 816v38',teal,4,true)
box(478,867,380,146,navy,'确认兑换','核对凭证，建立兑换单',white,sea)
label(49,931,'小林提交凭证号',32,ink,600)
label(49,980,'及本次请求号',29,muted)
trace('M325 944H461',teal,4,true)
finish('只有客户申请并成功锁价，才有一份可兑现的承诺。')

start('05-review',1160,'评审技术方案，先在纸上写五行','可复用的评审卡。补用途、找反例、认共同点、查变化、改需求，每一步用同一笔换汇验证。')
label(43,193,'一次只比较两个用例，一次只改一个条件。',31,muted)
;[
  ['把用途写完整','谁拿什么，准备做哪件事？','首页展示参考价，客户申请新试算。'],
  ['找到答案分开的那一刻','哪一个输入能让两边给出不同答案？','行情已有 12 秒，能展示，不能试算。'],
  ['找出真正可以共用的内容','换一家供应商，调用方还要改算法吗？','统一每美元报价，留下来源和观测时间。'],
  ['让两个东西各自变化一次','一个变了，另一个能保持不变吗？','行情跌到 7.10，旧凭证仍承诺 718 元。'],
  ['请产品经理改一条需求','谁必须改，谁应该完全不用动？','首页延长展示，试算仍守住 5 秒期限。']
].forEach(([h,q,a],i)=>{
  const y=240+i*163
  circle(83,y+30,33,navy)
  mid(83,y+42,String(i+1),34,white,700)
  label(142,y+38,h,36,navy,680)
  label(142,y+86,q,31,teal,600)
  label(142,y+129,a,29,muted)
  if(i<4)line(83,y+69,83,y+122,rule,3,'6 6')
})
finish('如果两边必须给出不同答案，就别共用同一个结论。')
Promise.all(jobs).catch(e=>{console.error(e); process.exitCode=1})
