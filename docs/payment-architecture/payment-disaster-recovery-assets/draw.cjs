// From this directory: node draw.cjs (SVG only) or node draw.cjs --png.
// PNG export uses Playwright with Chromium and a Chinese sans-serif font.
// Set CHROME_PATH to use an installed Chromium browser.
const fs = require('node:fs')
const path = require('node:path')
const base=__dirname, W=960
const ink='#102e43', muted='#446073', teal='#006f63', line='#486578', navy='#11364a',
      green='#e3f6ef', blue='#16539a', sky='#edf4ff', amber='#984115', cream='#fff1df',
      grey='#f3f6f8', rule='#cddbe3', white='#ffffff'
const conf={
    gray:[grey,rule,ink,muted], mint:[green,teal,'#064d46',teal],
    blue:[sky,'#88b4e3','#103e75',blue], active:[teal,teal,white,'#d2fff2'],
    amber:[cream,'#e4b78c',amber,amber], paper:[white,rule,ink,muted]
}
const xml=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
let parts, height, file, files=[]
function r(x,y,w,h,fill,stroke='none',rad=16,extra=''){
    parts.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rad}" fill="${fill}" stroke="${stroke}" stroke-width="2.5" ${extra}/>`)
}
function txt(x,y,t,size=32,fill=ink,weight=500,anchor='start',max=0){
    if (max) size = Math.min(size, Math.floor(max / [...String(t)].reduce((n,c)=>n+(/[ -~]/.test(c)?0.62:1),0)))
    if (size<25) console.warn(file,'small',size,t)
    parts.push(`<text x="${x}" y="${y}" fill="${fill}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" data-fit="${max}">${xml(t)}</text>`)
}
const mid=(x,y,t,s,c,w,m)=>txt(x,y,t,s,c,w,'middle',m)
function edge(d,arrow=true,color=line){
    parts.push(`<path d="${d}" fill="none" stroke="${color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="3.5" ${arrow?'marker-end="url(#head)"':''}/>`)
}
function tag(x,y,t,width,bg=white,s=29){
    r(x-width/2,y-22,width,43,bg,'none',9)
    mid(x,y+10,t,s,ink,550,width-4)
}
function begin(name,h,category,title,legend,desc){
    file=name; height=h
    parts=[`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${h}" viewBox="0 0 ${W} ${h}" role="img" aria-labelledby="title desc">
<title id="title">${xml(title)}</title><desc id="desc">${xml(desc)}</desc>
<defs><marker id="head" viewBox="0 0 12 12" refX="10.5" refY="6" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L12 6 L0 12 Z" fill="${line}"/></marker></defs>
<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">`]
    r(0,0,W,h,white,'none',0)
    r(36,26,10,30,teal,'none',3)
    txt(61,51,`图 ${name.slice(0,2)}   /   ${category}`,27,teal,700)
    txt(924,51,'架构图别再乱画   ·   支付容灾',25,muted,550,'end')
    txt(36,116,title,46,ink,720,'start',888)
    txt(37,165,legend,28,muted,500,'start',886)
}
function end(tip){
    r(36,height-102,888,78,navy,'none',14)
    mid(W/2,height-51,tip,32,white,620,854)
    parts.push('</g></svg>')
    fs.writeFileSync(path.join(base,file+'.svg'),parts.join('\n')+'\n')
    files.push([file,height])
}


function card(x,y,w,h,style,title,lines=[],size=36,sub=30){
    const [bg,border,tc,sc]=conf[style], cx=x+w/2
    r(x,y,w,h,bg,border,17)
    let top=y+h/2-lines.length*22
    mid(cx,top+size*.34,title,size,tc,700,w-14)
    lines.forEach((t,i)=>mid(cx,top+50+i*42+sub*.3,t,sub,sc,550,w-16))
}
function boundary(x,y,w,h,label){
    r(x,y,w,h,'#f6f9fb','#8ca8b7',21,'stroke-dasharray="12 8"')
    mid(x+w/2,y+43,label,29,muted,650,w-10)
}
function lineLabel(x,y,t,w){
    mid(x,y,t,29,muted,570,w)
}

// Each figure owns a decision, with the same merchant scope and a single regional outage.
function dash(d,color=muted,arrow=false){
    parts.push('<path d="'+d+'" fill="none" stroke="'+color+'" stroke-width="3.5" stroke-dasharray="10 9" '+(arrow?'marker-end="url(#head)"':'')+'/>')
}
function ruleLine(x,y,x2,y2,color=rule,width=2){
    parts.push('<path d="M'+x+' '+y+' L'+x2+' '+y2+'" fill="none" stroke="'+color+'" stroke-width="'+width+'"/>')
}
function dot(x,y,radius,color,stroke='none'){
    parts.push('<circle cx="'+x+'" cy="'+y+'" r="'+radius+'" fill="'+color+'" stroke="'+stroke+'" stroke-width="3"/>')
}
function label(x,y,t,col=ink,max=820){
    txt(x,y,t,31,col,660,'start',max)
}
begin('01-loss',1190,'事故损失','受影响 1,000 万元，公司赔了多少？','按原始订单去重，跟踪 24 小时。以下均为教学假设。','按金额比较正常与实际支付率，收入和成本分别计算，补偿与应急开支另列。')
r(36,209,888,328,grey,rule,18)
;[['正常预计付成','98%','980 万元',.98,blue],['这次实际付成','90%','900 万元',.90,teal]].forEach(([t,p,m,k,c],i)=>{
    const y=271+i*116
    label(62,y,t)
    txt(898,y,p+'   /   '+m,34,c,700,'end')
    r(62,y+21,836,30,'#dce7ed','none',6)
    r(62,y+21,836*k,30,c,'none',6)
})
mid(480,501,'同一批订单，估计少成交 80 万元',34,ink,670,840)
edge('M480 537 V592')
card(36,595,418,146,'blue','少收 4,800 元',['80 万 × 0.6% 服务费'],36,31)
mid(480,680,'−',44,ink,650)
card(506,595,418,146,'mint','省下 3,200 元',['80 万 × 0.4% 通道费'],36,31)
r(36,776,888,275,cream,'#edc193')
;[['少赚的交易贡献','1,600 元'],['合同补偿（超过 5 分钟）','80,000 元'],['新增应急处置费用','20,000 元']].forEach(([k,v],i)=>{
    const y=842+i*90
    if(i)ruleLine(67,y-57,893,y-57,'#efdabd')
    label(71,y,k,ink,485)
    txt(885,y,v,38,amber,690,'end',313)
})
end('平台本次损失估计为 101,600 元。')

begin('02-boundaries',1210,'应用依赖','门店能收款，哪些系统得先恢复？','本例收款链路 · 实线是必要依赖，虚线是可延后处理的工作。','收银台依赖支付服务的收款与查单。渠道与账本参与成功判定。商户可以主动查单，异步通知可延后。')
card(173,206,614,137,'active','门店收银台',['收款、查单、按结果交货'],37,30)
edge('M480 343 V422')
tag(480,382,'商户订单号、金额',336)
boundary(36,425,888,473,'目标 4 分钟内恢复   ·   关键记录 RPO 为 0')
card(114,494,732,133,'mint','支付服务',['持有订单、渠道操作号、结果与待发任务'],36,30)
edge('M259 627 V724')
edge('M701 627 V724')
tag(259,677,'扣款、确认结果',286)
tag(701,677,'请求入账、查凭证',320)
card(62,725,395,145,'paper','外部支付渠道',['提供实扣凭证'],35,30)
card(503,725,395,145,'paper','账本',['确认该笔钱已入账'],35,30)
dash('M114 560 H49 V930 H244 V965',muted,true)
dash('M846 560 H911 V930 H716 V965',muted,true)
card(36,966,416,113,'blue','商户通知',['30 分钟内恢复投递'],32,28)
card(508,966,416,113,'blue','经营看板',['4 小时内恢复展示'],32,28)
end('换成只靠回调开柜的设备，通知也得赶上交付。')

begin('03-layouts',1430,'部署架构','先看哪条线会断，再决定建几座城','实线为日常业务流量，虚线为备用路径。图中省略数据复制。','单机房、同城两机房、异地温备、异地双活的应用部署与流量分工。')
function setup(y,n,t,w,caption,mode){
    r(36,y,888,261,grey,rule,16)
    label(58,y+48,n+'   '+t,ink,606)
    txt(898,y+48,w,27,muted,560,'end',325)
    card(65,y+85,233,96,mode===2?'amber':'paper',mode===2?'共用出口':'门店入口',[],33)
    const route=mode===3?'备用':''
    if(mode<=2){
        r(427,y+70,464,128,'#e4eef7','#92b5d9',15)
        mid(659,y+105,mode===1?'A 城  ·  一间机房':'A 城  ·  两间机房',28,blue,680)
        for(let i=0;i<2;i++)card(441+226*i,y+119,209,65,'paper',(mode===1?'节点 ':'机房 ')+(i+1),[],30)
        edge('M298 '+(y+133)+' H422')
    }else{
        card(435,y+64,454,67,'mint',mode===3?'A 城  ·  接全部订单':'A 城  ·  接甲组订单',[],31)
        card(435,y+145,454,67,mode===3?'gray':'blue',mode===3?'B 城  ·  小规模待命':'B 城  ·  接乙组订单',[],31)
        edge('M298 '+(y+133)+' H355 V'+(y+98)+' H430')
        const d='M355 '+(y+133)+' V'+(y+178)+' H430'
        if(route)dash(d,muted,true)
        else edge(d)
    }
    mid(480,y+243,caption,28,mode===2?amber:muted,580,847)
}
setup(201,'01','单机房高可用','防单节点故障','任一节点可接单。机房断电时，两个节点一起停。',1)
setup(478,'02','同城双机房','防单机房故障','本例两个机房共用区域出口，出口断开就都收不了款。',2)
setup(755,'03','异地温备','跨地域接管','B 平时运行验证交易，故障时还要扩容、接管。',3)
setup(1032,'04','异地双活','两地日常接单','两个地域都服务真实订单。接管后，单城要扛全部峰值。',4)
end('两地仍共用的依赖，要另外验证它失效时怎么办。')

begin('04-ownership',1280,'写入归属','两座城都接单，同一笔钱谁能动？','双活示例 · 应用按资金分区路由，三地各存完整数据副本。','甲组的最后一笔记录落在 A 和 C。A 失联，B 需要从 C 补齐后再接手。')
card(36,210,425,132,'mint','A 城支付应用',['甲组的退款请求'],35,30)
card(499,210,425,132,'blue','B 城支付应用',['乙组的退款请求'],35,30)
edge('M248 342 V438')
edge('M712 342 V438')
tag(248,391,'申请动用甲组余额',294)
tag(712,391,'申请动用乙组余额',294)
boundary(36,441,888,362,'关键交易存储   ·   每个分区至少两地持久化才提交')
;[147,410,676].forEach((x,i)=>{
    card(x-84,513,304-56,209,['mint','paper','blue'][i],['A 副本','C 副本','B 副本'][i],
       [['甲组主写','乙组副本'],['甲、乙副本','存完整记录'],['乙组主写','甲组副本']][i],33,29)
})
mid(480,775,'举例   /   甲组最后一笔已存入 A 和 C，B 还没收到。',29,muted,620,841)
edge('M480 803 V902')
tag(480,853,'A 失联，甲组停止旧写入',430)
card(36,906,888,118,'amber','先恢复甲组的已提交记录',['B 与 C 按协议选主，补齐缺失的那一笔'],35,29)
edge('M480 1024 V1069')
card(36,1070,888,85,'mint','B 安全接管甲组，旧任期写入被拒绝',[],34)
end('只会投票的第三地，补不回丢失的交易记录。')

begin('05-unknown',1324,'故障时序','80 元已扣，另一座城还要再扣吗？','订单 O81  ·  渠道扣款号 K17  ·  箭头按时间从上往下读。','旧站已提交扣款意图。银行扣款响应丢失，新站按原号查询，凭据只入账一次。')
;[[155,'A 城旧站','gray'],[480,'B 城接管站','mint'],[805,'支付渠道','blue']].forEach(([x,t,k])=>{
    card(x-118,205,236,91,k,t,[],34)
    dash('M'+x+' 298 V1126','#95acb7')
})
function msg(x1,x2,y,t,span){
    edge('M'+x1+' '+y+' H'+x2)
    tag((x1+x2)/2,y-32,t,span,white,30)
}
card(42,326,540,100,'paper','O81 和 K17 已跨地域提交',[],32)
msg(155,805,517,'旧站提交 K17，渠道实际扣款 80 元',563)
dash('M805 616 H203',amber)
tag(506,583,'响应丢失，旧站没有拿到结果',488,white,30)
ruleLine(179,604,201,628,amber,5);ruleLine(201,604,179,628,amber,5)
card(36,660,888,105,'amber','旧站失联并被隔离，新站接管后保留“确认中”',[],32)
msg(480,805,860,'按原号 K17 查单',300)
msg(805,480,969,'确认实扣 80 元',290)
card(42,818,317,208,'gray','门店再点一次',['仍用 O81 查进度','不重复发起扣款'],33,29)
card(36,1062,888,127,'mint','核对凭据，只入账一次',['按 O81 补出小票，门店也要防止重复交货'],35,30)
end('旧站不能再写库，已经发出去的扣款仍然有效。')

begin('06-cliff',1136,'单次损失','超过五分钟，赔付多了 8 万元','仅比较同一商户组。中断就花 2 万元，另每分钟少赚 160 元。','现状十分钟损失 101600 元。温备四分钟 20640 元。双活一分钟 20160 元。')
{
    const x=n=>150+n*71, y=n=>758-n*.0043
    ;[[0,'0'],[20000,'2 万'],[60000,'6 万'],[100000,'10 万']].forEach(([v,s])=>{
        ruleLine(150,y(v),874,y(v))
        txt(129,y(v)+10,s,27,muted,520,'end')
    })
    label(41,243,'单次损失（元）',muted)
    ruleLine(150,272,150,758,muted,2)
    ruleLine(150,758,882,758,muted,2)
    ;[0,1,4,5,10].forEach(v=>{
        ruleLine(x(v),758,x(v),768,muted)
        mid(x(v),802,String(v),28,ink,540)
    })
    txt(876,852,'连续中断（分钟）',28,muted,540,'end')
    function segment(a,b,c,d,col){ruleLine(x(a),y(b),x(c),y(d),col,7)}
    dash('M150 758 V672',teal);dot(150,758,6,teal);dot(150,672,7,white,teal)
    segment(.08,20013,5,20800,teal)
    segment(5,100800,10,101600,amber)
    dash('M505 '+y(100800)+' V'+y(20800),amber)
    dot(x(5),y(20800),8,teal);dot(x(5),y(100800),8,white,amber)
    dot(x(10),y(101600),10,amber)
    txt(869,282,'10 分钟   101,600 元',32,amber,700,'end')
    txt(546,418,'刚超过 5 分钟',30,amber,650)
    txt(546,469,'＋ 80,000 元',39,amber,720)
    mid(319,429,'正好 5 分钟',30,ink,560)
    mid(319,477,'还不用赔',32,teal,700)
    ;[[1,20160,'1 分钟','20,160 元',-7,582],[4,20640,'4 分钟','20,640 元',4,582]].forEach(([m,v,t,u,dx,yy])=>{
        dot(x(m),y(v),10,teal)
        mid(x(m)+dx,yy,t,27,ink,580)
        mid(x(m)+dx,yy+46,u,28,teal,700)
    })
}
card(36,889,427,120,'amber','10 → 4 分钟',['省 80,960 元'],33,30)
card(497,889,427,120,'mint','4 → 1 分钟',['再省 480 元'],33,30)
end('先找出合同里的赔付门槛，再给每一分钟定价。')

begin('07-budget',1255,'预算决策','同一份报价，三次不同的选择','投产后三年，假设一次同类故障。金额为相对现状净增（元）。','本例每组方案须满足资金安全等前提。无合同暂缓，合同 A 选温备，合同 A 与 B 同时确认且只有双活满足两分钟则选双活。')
;[
    ['没有新增合同','只算这一次少赔的钱','暂缓两案','−1,119,040','−2,918,560',0],
    ['新增合同 A','5 分钟达标，每年多 50 万元','选温备','+380,960','−1,418,560',1],
    ['新增合同 A 与 B','另有 2 分钟合同，每年再多 70 万元','选双活','+380,960','+681,440',2]
].forEach(([t,s,chosen,w,a,k],i)=>{
    const y=204+i*312
    r(36,y,888,290,grey,rule,17)
    txt(65,y+56,t,36,ink,720,'start',552)
    r(686,y+20,204,62,i?teal:navy,'none',12)
    mid(788,y+62,chosen,31,white,660,190)
    txt(65,y+110,s,30,muted,560,'start',816)
    card(61,y+137,410,130,k===1?'mint':'paper',w,['温备  /  4 分钟'],37,28)
    card(489,y+137,410,130,k===2?'mint':'paper',a,['双活  /  1 分钟'],37,28)
})
end('前提是达标且能签约。温备若也能达标，重新算。')

async function render(){
    const {chromium}=require('playwright')
    const browser=await chromium.launch({executablePath:process.env.CHROME_PATH})
    try{
        const page=await browser.newPage({offline:true,deviceScaleFactor:3})
        for(const [key,h] of files){
            await page.setViewportSize({width:W,height:h})
            const svg = fs.readFileSync(path.join(base,key+'.svg'),'utf8')
            await page.setContent('<!DOCTYPE html><meta charset="utf-8"><style>body{margin:0}svg{display:block}</style>'+svg)
            const invalid=await page.evaluate(async()=>{
                await document.fonts.ready
                return [...document.querySelectorAll('text')].flatMap(t=>{
                    const lim=Number(t.dataset.fit)
                    const {x,y,width:w,height:h}=t.getBBox()
                    if ((lim && w>lim+1)||x<5||x+w>955||y<0||y+h>window.innerHeight)
                        return [[t.textContent,Math.ceil(w),lim]]
                    return []
                })
            })
            console.log(key,invalid.length?JSON.stringify(invalid):'OK')
            if(invalid.length) process.exitCode=1
            const url = await page.evaluate(async ({svg,w,h})=>{
                const image = new Image()
                image.src = 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg)
                await image.decode()
                const canvas=document.createElement('canvas')
                canvas.width=w*3
                canvas.height=h*3
                const ctx=canvas.getContext('2d')
                ctx.drawImage(image,0,0,canvas.width,canvas.height)
                return canvas.toDataURL('image/png')
            },{svg,w:W,h})
            fs.writeFileSync(path.join(base,key+'.png'),Buffer.from(url.split(',')[1],'base64'))
        }
    } finally {await browser.close()}
}
if(process.argv.includes('--png'))render().catch(err=>{console.error(err);process.exitCode=1})
