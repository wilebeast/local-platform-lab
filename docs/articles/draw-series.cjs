// Pass the article's asset directory. Omit --png to regenerate SVG only.
// PNG export uses Playwright with Chromium and a Chinese sans-serif font.
// Set CHROME_PATH to use an installed Chromium browser.
const fs = require('node:fs')
const path = require('node:path')
// From docs/articles use node draw-series.cjs ../agent-payment-delegation-assets --png
const base=path.resolve(process.argv[2]), W=960
const info=require(path.join(base,'figures.json'))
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
    const em=[...String(t)].reduce((n,c)=>n+(/^[ -~]$/.test(c)?0.645:1),0)
    if(max && em>0)size=Math.min(size,Math.floor(max/em))
    if(size<25)console.warn(file, 'check font size',size,t)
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
function table({name,title,subtitle,columns,rows,tip}){
    const step=rows.length>6?102:123
    const w=888/columns.length
    begin(name,433+step*rows.length,'对照表',title,subtitle,tip)
    r(36,209,888,83,navy,'none',12)
    columns.forEach((c,i)=>mid(36+w*(i+.5),263,c,33,white,670,w-12))
    rows.forEach((row,j)=>{
        if(row.length!==columns.length)throw Error('Bad column count')
        const y=303+j*step
        r(36,y,888,step-8,j%2?grey:'#f8fafc','none',10)
        r(36,y,w-5,step-8,j%2?green:sky,'none',10)
        row.forEach((s,i)=>mid(36+w*(i+.5),y+step/2+8,s,34,i===0?(j%2?teal:blue):ink,i?550:680,w-18))
    })
    end(tip)
}
function steps({name,title,subtitle,rows,tip,kind}){
    begin(name,350+rows.length*161,kind==='cases'?'分别核对':'逐步核对',title,subtitle,tip)
    rows.forEach(([k,t,s],i)=>{
        let y=213+i*161
        const last=i===rows.length-1
        if(!last && kind!=='cases')edge(`M138 ${y+113} v64`)
        r(36,y+18,204,97,last?teal:navy,'none',15)
        mid(138,y+79,k,34,white,670,184)
        r(257,y,667,134,last?green:grey,'none',17)
        txt(278,y+54,t,35,ink,680,'start',627)
        txt(278,y+102,s,30,muted,530,'start',627)
    })
    end(tip)
}
function mapDiagram({name,title,subtitle,rows,arrows,tip}){
    if(arrows.length!==rows.length-1)throw Error('Missing arrow')
    let y=210
    const height=rows.length>4?126:147, gap=rows.length>4?90:109
    begin(name,352+rows.length*height+(rows.length-1)*gap,'关系图',title,subtitle,tip)
    function centers(a){return a.map((_,i)=>36+(i+.5)*906/a.length-9)}
    rows.forEach((row,k)=>{
        const w=906/row.length-18, last=k===rows.length-1
        row.forEach(([t,n],i)=>card(36+i*(w+18),y,w,height,last?'mint':k%2?'gray':'blue',t,[n],36,30))
        if(last)return
        const a=centers(row), b=centers(rows[k+1])
        if(name==='03-evidence' && k===2)a.shift() // Only customer charges flow to the invoice.
        const top=y+height, bottom=top+gap
        a.forEach(x=>edge(`M${x} ${top} v17 H480`,false))
        edge(`M480 ${top+17} V${bottom-22}`,false)
        b.forEach(x=>edge(`M480 ${bottom-22} H${x} V${bottom-2}`))
        tag(480,top+gap/2-2,arrows[k],Math.min(880,arrows[k].length*31+40))
        y=bottom
    })
    end(tip)
}
function lanes({name,title,subtitle,tip,rows,kind}){
    const money=kind==='flow'
    begin(name,1180,money?'资金流':'责任边界',title,subtitle,tip)
    rows.forEach(([t,a,b,c,d,e,f],i)=>{
        let x=36+302*i, cx=x+142
        r(x,215,284,825,grey,rule,20)
        r(x,215,284,83,navy,'none',16)
        mid(cx,269,t,35,white,680,260)
        const box=(y,h,which,title,note)=>card(x+12,y,260,h,which,title,[note],32,29)
        if(money){
            box(336,144,'paper','顾客付 100','收单扣 2')
            edge('M'+cx+' 480 v86')
            box(568,148,'blue',a,c)
            edge('M'+cx+' 716 v78')
            box(796,178,'mint',b+'留 '+d,'平台留 '+e)
        }else{
            box(334,152,'blue',a,b)
            edge('M'+cx+' 486 v74')
            box(562,151,'paper',c,d)
            edge('M'+cx+' 713 v81')
            box(796,175,'mint',e,f)
        }
    })
    end(tip)
}

info.forEach(f=>{
    if(!/^[0-9]{2}-[a-z0-9-]+$/.test(f.name))throw Error('Invalid name')
    const draw={steps,cases:steps,table,map:mapDiagram,flow:lanes,roles:lanes}[f.kind]
    draw(f)
})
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
