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
function node(x,y,w,h,style,tit,typ,note){
    let [bg,border,tc,sub]=conf[style]
    r(x,y,w,h,bg,border,18)
    let cx=x+w/2,cy=y+h/2
    mid(cx,cy-(note?34:9),typ,26,sub,600,w-18)
    mid(cx,cy+(note?12:37),tit,37,tc,700,w-14)
    if(note)mid(cx,cy+53,note,29,tc,500,w-18)
}
function group(x,y,w,h,tit){
    r(x,y,w,h,'#f7fafc','#89a3b3',20,'stroke-dasharray="11 9"')
    txt(x+22,y+40,tit,28,muted,650,'start',w-42)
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
    txt(924,51,'架构师的商业思维   ·   01',25,muted,550,'end')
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

function bar(y,values,max=15){
    let x=40
    for (const [n,col] of values){
        const weight=880*n/max
        r(x,y,weight-3,54,col,'none',6)
        mid(x+(weight-3)/2,y+38,n+'',31,white,700)
        x+=weight
    }
}
begin('01-targets',1168,'经营目标','三句话放在一起，难度变了','同一业务范围  ·  今年第四季度与明年第四季度  ·  教学假设','订单去重，创建后24小时内计成功，欺诈净损失按支付满60天比较。')
;[
  ['01','成功收款笔数','9 万笔','18 万笔','按创建季度归组，24 小时内成功的订单只计一次。'],
  ['02','支付成功率','90%','93%','成功订单 ÷ 有效业务订单。同单重试不增加分母。'],
  ['03','已确认欺诈净损失','9 万元','6.3 万元','同批成功订单满 60 天，确认损失扣除已追回金额。']
].forEach(([n,name,a,b,d],i)=>{
    const y=207+219*i
    r(36,y,888,196,i===1?sky:grey,'none',18)
    txt(61,y+48,n,29,blue,700)
    txt(125,y+48,name,34,ink,660)
    txt(61,y+115,a,48,ink,735)
    edge(`M326 ${y+100}H433`)
    txt(500,y+115,b,48,teal,735)
    txt(61,y+168,d,29,muted,515,'start',837)
})
r(36,870,432,168,green)
r(489,870,435,168,green)
mid(252,931,'按 93% 倒推订单量',31,teal,600)
mid(252,1000,'约 19.35 万单',43,ink,720)
mid(706,931,'每笔成功订单平均净损失',29,teal,600)
mid(706,1000,'1 元 → 0.35 元',40,ink,720)
end('笔数翻倍、总损失降三成，每笔就要少损失 65%。')

begin('02-first-payment',1138,'价值流','签约到首收，15 天花在哪儿？','同一商户，按顺序经过四段时间。每格数字为自然日，长度等比。','橙色为等待资料，依次是开发、联调和开通到首收。对比平台理想上限、流程优化、模板复用。')
const sand='#ac5525', ocean='#275d99', lake='#007c6d', steel='#5e6d82'
;[['等待资料',sand],['开发配置',ocean],['双方联调',lake],['开通至首收',steel]].forEach(([t,c],i)=>{
    r(40+216*i,211,28,28,c,'none',5)
    txt(81+216*i,236,t,29,ink,600)
})
;[
   ['当前工单',15,[[10,sand],[2,ocean],[2,lake],[1,steel]],'商户分两轮补材料，资料收齐后才开始配置。'],
   ['假设开发和联调全部消失',11,[[10,sand],[1,steel]],'仍要等资料和第一位顾客付款，离 3 天很远。'],
   ['只改流程，资料等 1 天',6,[[1,sand],[2,ocean],[2,lake],[1,steel]],'这时开发与联调占 4 天，开始值得投入。'],
   ['再复用模板，取较乐观值',4,[[1,sand],[1,ocean],[1,lake],[1,steel]],'假设两段各省 1 天，仍要留 1 天等首单。']
].forEach(([t,days,parts,note],i)=>{
    const y=310+i*191
    txt(40,y,t,34,ink,680)
    txt(920,y,days+' 天',39,i<2?amber:teal,720,'end')
    bar(y+24,parts)
    txt(40,y+125,note,29,muted,530,'start',879)
})
end('先找最长的等待，再看提案能改变其中哪几天。')

begin('03-capabilities',1194,'业务能力','同一个“开通慢”，谁来改？','共同目标是让商户更早收到第一笔款。每行是一项可单独验收的责任。','运营、接入团队与商户成功团队分别负责一次性收齐资料、复用配置联调、跟进首笔收款。')
r(36,215,888,109,navy)
mid(480,283,'商户从签约到首笔成功收款',39,white,690)
edge('M65 324V942',false)
;[
 ['进件运营','一次告知缺件','销售先预检，运营汇总渠道要求。','首轮之后还要补几次？总共等了几天？'],
 ['接入团队','复用已有接入能力','把相同的字段转换和联调用例提取出来。','第二家同类商户还要重复多少工作？'],
 ['商户运营','跟踪开通后的首单','找出已开通但迟迟没有交易的商户。','签约满 30 天仍未首收的商户有多少？']
].forEach(([owner,title,act,kpi],i)=>{
    const y=364+i*233
    edge(`M65 ${y+102}H114`)
    r(118,y,805,209,i===1?sky:green,'none',18)
    txt(143,y+57,title,36,ink,710)
    r(718,y+20,184,52,white,'none',11)
    mid(810,y+57,owner,29,i===1?blue:teal,670)
    txt(143,y+114,act,31,ink,510,'start',744)
    txt(143,y+171,kpi,30,i===1?blue:teal,650,'start',744)
})
end('把结果交给能改变它的人，不能只看平均开通时间。')

begin('04-application-data',1296,'应用与数据','查一封邮件，需要建几个系统？','客服工作台只读查询。实线表示访问，虚线框标出原有系统的职责。','客服经授权核对提现单与通知记录，工作台根据关联邮件号查询投递状态，不能发起资金操作和重发。')
node(242,215,476,110,'gray','一线客服','工单处理人')
edge('M480 326V437')
tag(480,376,'输入提现单号 F42',290)
node(106,440,748,161,'active','客服工作台','现有应用 · 增加一个只读入口','核对工单权限，组合结果，脱敏并留痕')
edge('M265 601V724')
edge('M695 601V724')
tag(265,658,'① 查 F42 的关联邮件号',359)
tag(695,658,'② 按 701 查投递证据',334)
;[
 [36,'资金系统','提现单 F42','提现已成功','关联邮件号 701'],
 [497,'通知中心','邮件 701','本地受理时间','服务商接收凭证']
].forEach(([x,app,object,a,b])=>{
    group(x,728,427,293,app+'  ·  既有应用')
    r(x+22,795,383,202,sky,'#a4c4e6',15)
    mid(x+213,851,object,37,blue,700)
    mid(x+213,908,a,32,ink,570)
    mid(x+213,959,b,32,ink,570)
})
r(36,1052,888,110,cream,'none',12)
mid(480,1095,'只有受理记录，就显示“已受理”。',30,amber,620)
mid(480,1138,'服务商已接收，也不能断言已进收件箱。',30,amber,620)
end('不开放数据库给客服，不提供重新提现或批量重发。')


begin('05-two-decisions',1216,'试点复盘','同一组数据，两次决定','假设试点结束后只能全量推广或恢复人工。先不计新增维护成本。','立项时比较全部720小时，试点结束后是否继续只需要比较未来新增的240小时与增量收益。')
r(36,212,888,126,grey)
mid(480,262,'每季 1,200 张工单，原先 75% 转给研发',34,ink,660)
mid(480,309,'每单 20 分钟，转交率每降 1 个百分点就省 4 小时',29,muted,540,843)
;[
 [36,blue,sky,'立项前','试点 4 ＋ 推广 2 人月','720 小时','180 小时','30%','全案收回建设投入'],
 [492,teal,green,'试点后','只算追加的 2 人月','240 小时','60 小时','60%','收回新增推广投入']
].forEach(([x,c,b,t,n,total,h,rate,sub])=>{
    r(x,373,432,525,b,'none',22)
    mid(x+216,436,t,41,c,720)
    mid(x+216,489,n,31,ink,560)
    mid(x+216,545,'需收回 '+total,33,ink,670)
    edge('M'+(x+33)+' 581h366',false,'#bad2da')
    mid(x+216,637,'四季内每季需省 '+h,29,ink,570,403)
    mid(x+216,695,'转交率降到',29,muted,530)
    mid(x+216,782,rate,78,c,740)
    mid(x+216,853,sub,31,c,640)
})
r(36,928,888,156,cream,'none',15)
txt(65,983,'如果试点转交率为 45%',36,amber,680)
txt(65,1039,'四季省 480 小时，低于 720 小时，高于 240 小时。',31,ink,550,'start',835)
end('试点的钱已经花了。下一笔钱，单独算一遍。')
begin('06-tradeoffs',1336,'研发投入取舍表','同一个问题，给出三种做法','数字为全年研发人月上限。框内的收益都是待验证的假设。','比较继续现状、局部改造和全量建设，三项局部上限共48人月，全量共84人月。')
;[
    ['商户进件与渠道','观察不足','等资料 10 天，开发与联调占 4 天。','18','先改流程，再做模板，技术环节省 1～2 天。','36','统一平台。每次多省半个人月，需接入 36 次。'],
    ['风控规则与验证','把握较低','旧规则可能漏掉一类高风险交易。','24','补证据做回放，预计每季少损失 0.6～1.2 万元。','32','重写引擎。须证明旧引擎限制了有效规则。'],
    ['客服通知查询','把握中等','研发每季花 300 小时协助查邮件。','6','复用工作台，预计每季省 160～200 小时。','16','独立后台。再降 10 个百分点只多省 40 小时。']
].forEach(([name,flag,now,small,q,big,p],i)=>{
    const y=209+i*322
    r(36,y,888,301,grey,'none',18)
    txt(59,y+55,name,36,ink,730)
    mid(799,y+52,flag,28,muted,600)
    edge(`M59 ${y+79}H900`,false,rule)
    ;[['维持现状',now,muted],['局部  '+small,q,teal],['全量  '+big,p,amber]].forEach(([a,b,c],j)=>{
        txt(59,y+131+j*67,a,29,c,710)
        txt(227,y+131+j*67,b,29,ink,510,'start',678)
    })
})
txt(43,1205,'每项只选一种做法。支付失败治理和机动预留另计。',29,muted,560)
end('三项局部投入合计 48 人月，完整建设要 84 人月。')
begin('07-roadmap',1320,'季度路线图','72 人月投到哪里？','每季 30 人月，减去 6 人月运维值班和 6 人月承诺交付，可排 18。','季度可排18人月，四个工作包和机动预留合计正好72人月，后续季度需重新确认。')
const xs=[415,525,635,745,863]
r(36,220,888,79,navy,'none',12)
txt(56,271,'投入方向',32,white,650)
;['一季','二季','三季','四季','全年'].forEach((l,i)=>mid(xs[i],270,l,30,white,620))
;[
  ['商户进件与渠道',2,6,6,4],
  ['风控规则与验证',4,6,8,6],
  ['客服通知查询',4,2,0,0],
  ['支付失败治理',6,2,2,4],
  ['机动预留',2,2,2,4],
  ['合计（人月）',18,18,18,18]
].forEach(([title,...v],i)=>{
    const y=307+i*79
    r(36,y,888,73,i===5?green:i%2===1?grey:'#f8fafc','none',8)
    txt(56,y+48,title,31,i===5?teal:ink,650)
    ;[...v,v.reduce((a,b)=>a+b,0)].forEach((num,j)=>{
        if(i!==5 && j===0)r(xs[j]-47,y+4,94,65,sky,'none',6)
        mid(xs[j],y+50,num,35,j===4||i===5?teal:(j===0?blue:ink),j===4||i===5?720:580)
    })
})
txt(42,847,'每季评审时，下一笔钱要看什么？',35,ink,700)
;[
   ['一季','查清等待、失败与损失原因，试点客服查询。'],
   ['二季','用试点结果算推广增量，决定模板能否扩面。'],
   ['三季','换一批商户和规则，检查能否复用。'],
   ['四季','对照实际订单、成熟损失和维护工时。']
].forEach(([t,l],i)=>{
   let y=884+78*i
   r(38,y,107,58,i?grey:green,'none',10)
   mid(91,y+41,t,29,i?muted:teal,710)
   txt(171,y+41,l,30,ink,520,'start',749)
})
end('第一季度排到人，后续季度达成条件再投入。')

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
