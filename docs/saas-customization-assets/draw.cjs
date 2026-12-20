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
    txt(924,51,'架构师的商业思维与工程实践',25,muted,550,'end')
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

// The examples cover three years of support.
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
begin('01-cost',1150,'合同预算','第 29 个月，成本超过合同额','金额为万元。先预留全部标准成本，再逐月累加专属维护费。','分支第 28 个月预算耗尽，第 29 个月超出，第 36 个月累计一百一十二万元。')
card(36,203,888,144,'mint','100 − 40 − 18 ＝ 42 万元',['总报价扣掉标准服务和改造费，能留给维护的预算'],39,29)
{
    const x=n=>117+n*20.8,y=v=>834-(v-50)*6.2
    label(51,410,'已预留成本与累计维护费（万元）',muted)
    ;[60,80,100].forEach(v=>{
        txt(99,y(v)+10,String(v),28,muted,500,'end')
        if(v===100)dash('M117 '+y(v)+' H891',amber)
        else ruleLine(117,y(v),891,y(v))
    })
    ruleLine(117,434,117,834,muted);ruleLine(117,834,895,834,muted)
    ;[0,12,24,28,36].forEach(t=>{
        mid(x(t),875,t,29,ink,560)
        ruleLine(x(t),834,x(t),844,muted)
    })
    ruleLine(x(0),y(58),x(28),y(100),teal,7)
    ruleLine(x(28),y(100),x(36),y(112),amber,7)
    dash('M'+x(28)+' '+y(100)+' V834','#92a3ad')
    dot(x(28),y(100),10,teal)
    dot(x(36),y(112),9,amber)
    label(151,496,'报价上限 100 万',amber,359)
    label(675,465,'112 万',amber,148)
    label(190,806,'起点 58 万',teal,251)
    txt(890,914,'维护月数',26,muted,580,'end')
    mid(477,962,'每月 1.5 万元 × 36 个月 ＝ 54 万元',35,ink,660,856)
}
end('第 28 个月刚好用完，最后 8 个月还要花 12 万元。')

begin('02-structure',1250,'代码与交付','修一个公共缺陷，要交付几遍？','同样支持两家企业。箭头表示补丁要进入哪些版本或模块。','上半图按客户长期维护版本。下半图主干修复通用问题，客户差异隔离在策略和适配器。')
boundary(36,199,888,390,'方案一   /   两条长期专属分支')
card(220,274,520,85,'blue','主产品修复重复导入问题',[],33)
edge('M480 359 V390 H266 V430')
edge('M480 390 H694 V430')
card(64,433,404,126,'amber','松桥专属版本',['合并、回归、发补丁'],32,29)
card(492,433,404,126,'amber','第二家专属版本',['合并、回归、发补丁'],32,29)
boundary(36,620,888,491,'方案二   /   一条主干，差异有明确入口')
card(87,692,786,106,'mint','公共核心统一修复、构建和验证',[],34)
edge('M480 798 V834 H263 V865')
edge('M480 834 H697 V865')
card(62,867,402,143,'paper','松桥的差异',['审批版本、ERP 适配器'],32,28)
card(496,867,402,143,'paper','第二家的差异',['审批版本、ERP 适配器'],32,28)
mid(480,1070,'分别跑各自的验收样本，按支持计划发布。',29,muted,570,821)
end('能共用修复，仍要验证每种受支持的组合。')

begin('03-midnight',1164,'版本与时间','都是 8,200 元，为什么只加签一张？','松桥零售   /   按门店当地时间选制度，达到门槛就加签。','E214 三月三十一日提交，E215 四月一日提交。审批版本在正式提交时选定，导出格式另外确认。')
card(36,210,888,118,'gray','4 月 1 日 00:00 切换制度',['从满 10,000 元加签，改为满 5,000 元加签'],34,29)
;[0,1].forEach(i=>{
    const x=36+i*457,c=x+215
    card(x,369,431,146,i?'mint':'blue',i?'E215  ·  8,200 元':'E214  ·  8,200 元',[i?'04-01   00:03 提交':'03-31   23:58 提交'],34,30)
    edge('M'+c+' 515 V610')
    tag(c,566,i?'按新制度':'按旧制度',192)
    card(x,612,431,158,i?'mint':'blue',i?'经理批后等加签':'经理批完即通过',[i?'8,200 ≥ 5,000':'8,200 ＜ 10,000'],34,30)
})
mid(480,827,'两张单都在 4 月 1 日早上 9 点处理。',32,ink,600,849)
card(36,870,888,158,'amber','ERP 多行格式 4 月 8 日才启用',['E215 审批完成后先等待，验收通过再创建导出任务。'],36,30)
end('审批看提交时的制度，导出看任务采用的格式。')

begin('04-extension',1368,'应用架构','换一套 ERP，哪段代码需要动？','实线表示调用或委托。虚线表示返回结果。','核心控制流程、金额和归属。规则只给路径，适配器转换文件，受控出口核实投递。')
boundary(36,210,888,430,'报销产品   /   负责金额、审批和归属')
card(60,299,402,161,'mint','报销核心',['选择流程、保存依据','核对分摊与总金额'],34,28)
card(615,299,282,161,'blue','审批规则',['只返回路径','没有付款权'],32,28)
edge('M462 340 H612')
tag(536,339,'条件',88,'#f6f9fb',26)
dash('M615 420 H465',muted,true)
tag(536,418,'路径',86,'#f6f9fb',26)
edge('M261 460 V500')
card(60,502,837,106,'paper','已确认的 E215   /   门店 4,920 元 ＋ 总部 3,280 元',[],31)
edge('M479 608 V706')
tag(478,667,'X215   ·   格式与映射已确定',410)
card(168,708,624,100,'mint','按客户选择一个适配器',[],34)
edge('M480 808 V842 H246 V883')
edge('M480 842 H714 V883')
card(36,885,426,127,'blue','松桥 ERP 适配器',['门店编码 WX017'],32,29)
card(498,885,426,127,'blue','另一家 ERP 适配器',['门店编码 006017'],32,29)
dash('M249 1012 V1053 H480 V1094',muted,true)
dash('M711 1012 V1053 H480')
tag(480,1054,'最终导出文件',250)
card(36,1096,888,134,'mint','平台解析最终文件，逐行复核后发送',['ERP 回执另存。适配器不直接修改报销数据。'],34,29)
end('客户能换编码，不能借此改变报销金额和归属。')


begin('05-migration',1250,'数据迁移','哪一天开始，旧程序不能再接管？','按单据逐笔核对。图中的每一步都要保留旧单的金额和归属。','从单行到多行，先兼容旧数据再迁移和开放能力。存入多行后，只能回退到能保护新数据的版本。')
card(36,202,888,145,'gray','第一步  ·  旧字段仍然有效',['过渡版把同一笔单行数据写到旧字段和新明细。'],34,29)
edge('M480 347 V391')
card(36,394,888,146,'blue','第二步  ·  旧写入程序全部退出',['补齐历史单，逐笔比对。差异清零后，改读明细。'],34,29)
edge('M480 540 V588')
card(36,591,888,125,'mint','第三步  ·  允许一张单分给两个部门',['E215  /  门店 4,920 元  ＋  总部 3,280 元'],34,29)
dash('M39 770 H920',amber)
tag(480,770,'第一张多行单已经保存',360,cream,29)
card(36,825,428,151,'amber','原版无法表达两行',['单个字段放不下','两个部门的分摊'],32,28)
card(496,825,428,151,'mint','可以退回兼容版',['暂停新增多行','保留已有的两行'],32,28)
mid(480,1067,'第四步  ·  旧依赖退出，恢复演练通过，才删旧字段。',31,ink,650,870)
end('先看哪份数据需要保护，再决定能退到哪个版本。')

begin('06-deployment',1274,'部署架构','共用一条主干，也能分开发版','实线表示部署选择。虚线框表示运行环境的隔离范围。','共享应用按租户隔离数据，专属环境独立安排发布窗口。两个环境都从同一产品主干取得支持版本。')
card(36,210,888,134,'mint','一条产品主干',['同一套发布流程，保留受支持版本和补丁'],37,30)
edge('M480 344 V383 H252 V428')
edge('M480 383 H708 V428')
card(36,430,430,95,'gray','标准版 3.3',[],35)
card(494,430,430,95,'gray','标准版 3.2',[],35)
boundary(36,621,430,494,'共享环境')
boundary(494,621,430,494,'松桥专属环境')
;[0,1].forEach(i=>{
    const x=55+i*458,c=x+196
    edge('M'+c+' 525 V615')
    tag(c,570,i?'按约定窗口部署':'按常规计划部署',256)
    card(x,704,392,129,i?'blue':'mint',i?'松桥专用应用':'多家共用应用',[i?'独立计算资源':'按企业身份授权'],32,28)
    edge('M'+c+' 833 V887')
    card(x,890,392,100,'paper',i?'松桥专属数据库':'共享库，隔离租户',[],31)
    mid(c,1060,i?'单独巡检和恢复':'逐户核对访问边界',29,muted,570,376)
})
end('独立环境要另算钱。旧版本也要约定支持期限。')

begin('07-economics',1230,'增量成本','再签一家，哪笔钱不用再花？','单位为万元。每户服务 36 个月，均按共享基础资源报价。','每户专属分支需要一百一十二万，共用主干首户九十四万，此后每户六十六万，第二户复用二十八万公共开发。')
{
    const colors=[navy,blue,teal,amber]
    ;['标准交付','公共开发','客户适配','三年维护'].forEach((t,i)=>{
        r(45+i*223,219,26,26,colors[i],'none',5)
        txt(82+i*223,242,t,29,ink,590)
    })
    function cost(y,title,items){
        txt(46,y+55,title,30,ink,670)
        let x=201
        items.forEach((v,i)=>{
            if(!v)return
            const w=v*5.55
            r(x,y,w-1,86,colors[i],'none',3)
            mid(x+w/2,y+55,v,29,white,650,w-3)
            x+=w
        })
        txt(913,y+56,items.reduce((a,b)=>a+b),34,ink,700,'end')
    }
    label(43,328,'第一家   /   主干方案承担全部公共开发费',muted)
    cost(367,'专属分支',[40,0,18,54])
    cost(468,'共用主干',[40,28,8,18])
    ruleLine(42,609,916,609)
    label(43,677,'再签一家   /   沿用已验收的分摊与导出能力',muted)
    cost(711,'专属分支',[40,0,18,54])
    cost(812,'共用主干',[40,0,8,18])
}
card(36,956,888,133,'mint','两家共收 200 万元，主干方案结余 40 万元',['200 − 94 − 66 ＝ 40   /   假设两家只需不同适配'],32,29)
end('下一家若要重写核心流程，66 万元就得重新估。')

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
