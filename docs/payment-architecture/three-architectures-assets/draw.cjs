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
function begin(name,h,category,title,legend,desc){
    file=name; height=h
    parts=[`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${h}" viewBox="0 0 ${W} ${h}" role="img" aria-labelledby="title desc">
<title id="title">${xml(title)}</title><desc id="desc">${xml(desc)}</desc>
<defs><marker id="head" viewBox="0 0 12 12" refX="10.5" refY="6" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L12 6 L0 12 Z" fill="${line}"/></marker></defs>
<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">`]
    r(0,0,W,h,white,'none',0)
    r(36,26,10,30,teal,'none',3)
    txt(61,51,`图 ${name.slice(0,2)}   /   ${category}`,27,teal,700)
    txt(924,51,'架构图别再乱画   ·   通知中心',25,muted,550,'end')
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

begin('01-evidence',1160,'一封邮件的时序','“发送成功”，是哪一步成功了？',
    '示例 · 实线代表发生过的交互，时间为通知中心记录时间。','两轮调用，第二次服务商接收。没有收件服务器回执。')
for(const [x,who,style] of [[248,'资金系统','gray'],[526,'通知中心','mint'],[818,'邮件服务商','blue']]){
    card(x-107,211,214,78,style,who,[],32)
    parts.push(`<path d="M${x} 290 V858" stroke="#8da8b9" stroke-width="3" stroke-dasharray="8 8"/>`)
}
function message(x1,x2,y,label,time){
    edge(`M${x1} ${y} H${x2}`)
    mid((x1+x2)/2,y-17,label,30,ink,620,Math.abs(x2-x1)-8)
    if(time)txt(39,y+8,time,31,teal,670,'start',172)
}
message(248,526,375,'委托发信')
message(526,248,461,'受理，返回 701','12:00:01')
message(526,818,562,'首轮提交')
message(818,526,649,'限流，未接收','12:00:04')
message(526,818,756,'第二轮提交')
message(818,526,843,'接收并给凭证','12:00:41')
card(36,895,428,126,'mint','通知中心有记录',['701 保留，待办 901 删除'],33,29)
card(487,895,437,126,'amber','还缺一份证据',['收件服务器的接收回执'],33,29)
end('服务商接下了信，用户有没有看到仍需核实。')

begin('02-ownership',1176,'三案共用的职责图','谁能回答客服的哪一个问题？',
    '通知查询 · 箭头从发起查询或调用的一方指向提供方。','F42 由资金系统维护，701 由通知中心管理。工作台只读，邮件服务商出具通道凭证。')
card(36,208,888,137,'mint','客服工作台',['核对工单权限，展示脱敏结果，记录谁查过'],39,31)
edge('M214 345 V497')
edge('M736 345 V497')
tag(214,419,'① 用 F42 查关联号',327)
tag(736,419,'② 用 701 查进度',302)
card(36,500,362,229,'blue','资金系统',['提现结果','F42 → 邮件 701','维护两者的关联'],37,29)
card(460,500,464,229,'blue','通知中心',['持有邮件 701 和进度','管理待办 901 与尝试记录','保存服务商的接收证据'],37,29)
edge('M692 729 V891')
tag(692,811,'发信时取回凭证',322)
card(460,894,464,128,'gray','邮件服务商',['提供通道消息号和回执'],35,29)
r(36,785,362,237,cream,'none',17)
txt(60,838,'只读查询的边界',32,amber,700)
;['不重提提现','不重发邮件','不修改收件地址'].forEach((s,i)=>txt(60,893+45*i,s,30,ink,560))
end('客服把两份事实放在一起看，写入权留在原处。')

// All three alternatives have the same frame and external actors.
function compare(which){
    const i='ABC'.indexOf(which),single=i===0, split=i===2
    const config=[
        ['03-single','甲','一个应用，后台从任务表领取待办','一个进程内的两个模块','受理与查询','后台投递','写邮件和待办','领任务，记结果','共享通知库','701 和 901 在同一事务提交，完成后保留尝试记录。','进程重启，后台从待办继续。'],
        ['04-worker','乙','独立投递程序，按需扩容','两个进程，仍在一个服务内','受理与查询','投递 Worker','写邮件和待办','核对轮次并写结果','共享通知库','701 和 901 在同一事务提交。队列传任务号和轮次。','队列确认不能更新为“服务商已接收”。'],
        ['06-services','丙','两边各管自己的写入','两个服务，各有本地事务','委托服务','投递服务','写邮件及进度','写任务与尝试',null,'先存 701 与待发事件，交接后才会有 901。','执行暂停时可以受理，发信时效另行验证。']
    ][i]
    const [fileName,n,title,scope,left,right,writeA,writeB,db,note,comment]=config
    begin(fileName,1248,n+'  /  部署候选',title,'虚线框圈出一个进程。底部箭头表示对数据库的读写。',scope+'。'+note)
    card(36,211,349,108,'gray','资金系统、工作台',[],32)
    card(575,211,349,108,'gray','邮件服务商',[],32)
    edge('M210 319 V420')
    edge('M749 420 V319')
    tag(210,370,'委托或查询',197)
    tag(749,370,'提交邮件',167)
    if(single)boundary(36,423,888,309,'一个通知应用进程')
    else {
        boundary(36,423,320,309,split?'独立发布':'通知服务 · 前台')
        boundary(604,423,320,309,split?'独立发布':'通知服务 · 后台')
    }
    card(52,494,288,208,'mint',left,
        split?['生成邮件号','同步投递结果']:single?['生成邮件号','建立投递待办']:['生成邮件号','发布到期任务'],35,30)
    card(620,494,288,208,'blue',right,split?['建立待办','调用服务商']:single?['领取到期任务','调用服务商']:['核对待办','调用服务商'],35,30)
    if(single){
        mid(480,579,'共用数据库',31,ink,650,241)
        mid(480,627,'按待办协作',30,muted,500,241)
    }else if(!split){
        edge('M356 592 H401')
        edge('M559 592 H604')
        card(403,527,154,130,'amber','队列',['任务事件'],34,28)
    }else{
        lineLabel(480,529,'投递请求',226)
        edge('M356 555 H604')
        lineLabel(480,625,'每轮结果',226)
        edge('M604 651 H356')
        mid(480,703,'异步交接',28,amber,650,220)
    }
    edge('M195 732 V853')
    edge('M765 732 V853')
    tag(195,792,writeA,277)
    tag(765,792,writeB,278)
    if(split){
        card(36,856,428,140,'mint','委托库',['邮件、进度、待交接事件'],35,28)
        card(496,856,428,140,'blue','投递库',['待办、尝试、待发结果'],35,28)
    }else card(36,856,888,140,'gray',db,['邮件和状态　/　待办　/　每一轮的尝试与凭证'],38,30)
    mid(480,1079,note,32,ink,610,880)
    end(comment)
}
compare('A')
compare('B')

begin('05-isolation',1180,'容量对照','同样每秒发 80 封，谁多等了？',
    '两分钟内每秒来 95 封提醒、5 封验证码。估算队尾等待。','混排时两类都是 30 秒。分配 70 和 10 的额度之后，普通邮件约 42.9 秒，验证码不积压。')
function chart(y,name,limit,delay,explainer){
    r(36,y,888,352,grey,'none',22)
    txt(60,y+59,name,36,ink,700)
    txt(898,y+59,'预算 '+limit+' 秒',32,muted,620,'end')
    const start=242,span=9.1
    ;[30,delay].forEach((n,i)=>{
        const yy=y+96+82*i
        txt(62,yy+39,['混排','分开排'][i],32,muted,600)
        r(start,yy,span*60,50,white,rule,7)
        r(start,yy,Math.max(5,n*span),50,n>limit?amber:teal,'none',6)
        txt(start+n*span+14,yy+37,(Math.round(n*10)/10)+' 秒',32,n>limit?amber:teal,710)
    })
    let x=start+span*limit
    parts.push(`<path d="M${x} ${y+82} v164" stroke="${navy}" stroke-width="4" stroke-dasharray="9 6"/>`)
    txt(62,y+311,explainer,31,ink,570,'start',835)
}
chart(216,'登录验证码',10,0,'每秒预留 10 次，匀速到达时没有持续排队。')
chart(599,'普通资金提醒',60,3000/70,'每秒还剩 70 次，峰末积压从共用的 2,400 变为 3,000。')
mid(480,1023,'虚线标出各自的等待预算。只计算首次调用前的排队。',30,muted,550,892)
end('验证码等得更短，普通提醒多等了约 13 秒。')
compare('C')

begin('07-comparison',1280,'三案对照','三位架构师各自想避免什么损失？',
    '同一通知中心。虚线框内为一个进程，箭头表示依赖或交接。','从共享进程、共享数据库到分库交接，对照业务举证、容量和独立发布的条件。')
;[
    ['甲','共用进程','客服等研发查单','补证据与查询','一起扩容发版','高峰下查询','还能按时吗？'],
    ['乙','独立进程','高峰拖慢前台','投递单独扩容','要管消息积压','不用消息队列','直领达标吗？'],
    ['丙','独立服务','改表互相等待','各自管写入','要核对交接','投递库停机','能兑现承诺吗？']
].forEach(([id,name,loss,benefit,cost,q1,q2],i)=>{
    let x=36+301*i,c=x+143
    r(x,206,286,929,white,rule,18)
    r(x+1,207,284,87,navy,'none',15)
    mid(c,264,id+' · '+name,33,white,700,270)
    if(!i)r(x+11,341,264,145,grey,line,12,'stroke-dasharray="8 6"')
    for(let k=0;k<2;k++){
        let xx=x+22+147*k, cx=xx+47
        if(i)r(xx-9,341,112,145,grey,line,12,'stroke-dasharray="8 6"')
        r(xx,361,94,105,k?sky:green,'none',12)
        mid(cx,426,k?'投递':'受理',31,k?blue:teal,650,92)
        edge(`M${cx} 486 V554`)
        if(i==2)card(xx-9,557,112,88,'gray',k?'投递库':'委托库',[],29)
    }
    if(i===1){
        edge(`M${x+125} 407 h34`)
        mid(c,330,'队列',26,amber,650,265)
    }
    if(i===2){
        edge(`M${x+125} 391 h34`)
        edge(`M${x+159} 436 h-34`)
        mid(c,330,'请求与结果',26,amber,650,265)
    }
    if(i<2)card(x+17,557,252,88,'gray','共享通知库',[],31)
    ;[['担心',loss],['收益',benefit],['代价',cost]].forEach(([a,b],j)=>{
        let y=705+j*97
        mid(c,y,a,26,muted,550,260)
        mid(c,y+43,b,31,ink,670,264)
    })
    r(x+10,979,266,137,green,'none',13)
    mid(c,1035,q1,31,teal,650,257)
    mid(c,1081,q2,31,teal,650,257)
})
end('先确认损失，再判断哪条边界值得拆。')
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
