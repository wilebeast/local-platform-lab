// node draw.cjs           输出 SVG
// node draw.cjs --png     同时导出 2 倍分辨率 PNG（需 sharp 和中文字体）
const fs = require('node:fs')
const path = require('node:path')
const paper = '#FAF8F1', ink = '#122F39', muted = '#48606A', edge = '#CCD9D6'
const green = '#006658', mint = '#DBF1E6', amber = '#963B1E', peach = '#FBE7D9'
const blue = '#245183', sky = '#E2ECF7', white = '#FFFFFF', light = '#A6E8CE'
const jobs = []
let parts, name, height
function put(s){parts.push(s)}
function esc(s){return s.replaceAll('&','&amp;').replaceAll('<','&lt;')}
function box(x,y,w,h,bg,r=0,stroke='none'){
  put(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${bg}" stroke="${stroke}" stroke-width="2"/>`)
}
function draw(d,c=ink,w=3,more=''){
  put(`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${more}/>`)
}
function text(x,y,t,z=32,c=ink,b=500,a='start'){
  put(`<text x="${x}" y="${y}" fill="${c}" font-size="${z}" font-weight="${b}" text-anchor="${a}">${esc(t)}</text>`)
}
function mid(x,y,t,z,c,b){text(x,y,t,z,c,b,'middle')}
function circle(x,y,r,c){put(`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`)}
function down(x,y,y2,c=green){draw(`M${x} ${y} V${y2} m-10 -11 l10 11 10 -11`,c,4)}
function seal(x,y,t,c){
  put(`<g transform="translate(${x},${y}) rotate(-8)">`)
  box(-74,-31,148,62,'none',7,c);mid(0,11,t,31,c,700);put('</g>')
}
function begin(id,h,title,subtitle,desc){
  parts=[];name=id;height=h
  put(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 ${h}" width="900" height="${h}" role="img" aria-labelledby="title description"><title id="title">${esc(title)}</title><desc id="description">${esc(desc)}</desc><g font-family="PingFang SC, Hiragino Sans GB, Noto Sans CJK SC, Microsoft YaHei, sans-serif">`)
  box(0,0,900,h,paper)
  box(39,30,30,31,green,3);draw('M47 39 h14 M47 46 h14 M47 53 h8',paper,2)
  text(84,57,'校刊印刷室   /   mTLS',27,green,700)
  text(858,57,'P42     ·     '+id.slice(0,2)+' / 05',27,muted,650,'end')
  draw('M41 85 H859',ink,2)
  text(38,150,title,45,ink,700)
  text(40,202,subtitle,30,muted,500)
}
function end(tip){
  const y=height-100
  draw('M42 '+y+' H858',edge,2)
  mid(450,y+61,tip,32,green,700)
  put('</g></svg>')
  const data=parts.join('\n')+'\n', base=path.join(__dirname,name)
  fs.writeFileSync(base+'.svg',data)
  if(process.argv.includes('--png')){
    const sharp=require('sharp')
    jobs.push(sharp(Buffer.from(data),{density:144}).png({palette:true,colours:256,compressionLevel:9}).toFile(base+'.png'))
  }
}

begin('01-files',994,'同一份 ca.crt，两种不同身份','把排版和发布的证书目录并排放在一起。','两个服务分别持有自己的证书和私钥，都信任同一个 CA。印刷服务用自己的 CA 信任库核验两者。')
;[[42,'排版服务','layout','A',blue,sky],[464,'发布服务','publisher','B',green,mint]].forEach(([x,t,id,k,c,b])=>{
  const mx=x+197
  box(x,250,394,426,white,17,edge)
  box(x,250,394,79,c,16);box(x,303,394,26,c)
  mid(mx,302,t,38,white,700)
  text(x+26,382,'app.crt',30,muted,600)
  text(x+26,433,id+'  ·  公钥 '+k,33,c,700)
  draw('M'+(x+26)+' 465 h342',edge,2)
  text(x+26,516,'app.key',31,muted,600)
  text(x+370,516,'私钥 '+k,32,ink,700,'end')
  box(x+16,555,362,98,b,11)
  mid(mx,616,'ca.crt  ·  学校 CA',32,c,650)
  mid(mx,722,'出示 '+id+' 证书',29,c,650)
})
box(42,752,816,118,ink,14)
mid(450,801,'印刷服务用自己信任的学校 CA 验证',33,white,600)
mid(450,846,'分别认出 layout 和 publisher',31,light,600)
end('证书交给对方看，私钥留在自己手里。')

begin('02-signatures',1080,'一张真证书，为什么还要再验一次？','跟着发布服务的公钥 B，看看它在哪一步被用上。','CA 签证书，发布服务签握手记录。核验第一份签名得到可信公钥 B，再用公钥 B 核验第二份签名。')
;[[248,'01','签发时','学校 CA','证书内容','发布身份与公钥 B 的对应关系','CA 公钥','这张证书可信吗？',blue,sky],
  [625,'02','握手时','发布服务','本次握手记录','包含此次新产生的随机信息','证书里的公钥 B','对方持有私钥 B 吗？',green,mint]].forEach(([y,n,stage,who,what,detail,key,q,c,b])=>{
  box(42,y,816,329,white,18,edge)
  box(63,y+21,186,56,c,9);mid(156,y+60,n+'  '+stage,28,white,700)
  text(274,y+62,q,36,c,700)
  text(70,y+132,who+' 签署'+what,36,ink,650)
  text(70,y+182,detail,30,muted,500)
  box(61,y+215,778,91,b,12)
  text(82,y+272,'印刷服务用',31,c,600)
  text(272,y+272,key,35,c,730)
  text(808,y+272,'来验证',31,c,600,'end')
})
down(450,583,615)
end('复制证书能得到公钥 B，得不到私钥 B。')

begin('03-approval',998,'办证时，谁来核对申请表上的名字？','假设排版服务直接向集群提交证书申请。','集群确认申请者是 layout-sa。审批策略只允许其申请 layout 身份，不允许申请 publisher 身份。')
box(42,246,816,160,ink,17)
mid(450,301,'集群认证过的申请者',31,light,600)
mid(450,366,'排版服务的账号  layout-sa',40,white,700)
draw('M450 406 V445 M239 445 H661',ink,4)
;[[42,'layout',green,mint,'身份匹配','允许签发'],[464,'publisher',amber,peach,'身份不符','拒绝签发']].forEach(([x,id,c,b,desc,res])=>{
  const mx=x+197
  down(mx,445,483,ink)
  box(x,494,394,222,white,16,edge)
  text(x+23,543,'申请的证书身份',30,muted)
  text(x+23,607,id,41,ink,700)
  draw('M'+(x+23)+' 637 h346',edge,2,'stroke-dasharray="6 7"')
  mid(mx,690,desc,32,c,650)
  box(x,736,394,123,b,15)
  seal(mx,798,res,c)
})
end('申请上的签名能证明持有私钥，名字还得另核。')

begin('04-results',983,'四次下单，只有一次创建了任务','同一张印单 P42，批准印 100 份。各次独立运行。','未带证书未通过握手。排版申请被授权拦截。发布申请 101 份被业务拦截。发布申请 100 份成功。')
box(42,248,816,97,ink,13)
;[[158,'申请'],[361,'握手'],[496,'权限'],[631,'份数'],[777,'新任务']].forEach(([x,t])=>mid(x,308,t,30,white,650))
;[['无证书','100 份',0],['排版','100 份',1],['发布','101 份',2],['发布','100 份',3]].forEach(([a,b,n],i)=>{
  const y=359+122*i
  box(42,y,816,112,i===3?mint:white,12,edge)
  mid(158,y+45,a,32,ink,700)
  mid(158,y+87,b,30,b==='101 份'?amber:muted,600)
  ;[361,496,631].forEach((x,j)=>{
    if(j>n){mid(x,y+66,'—',36,'#85989C',500);return}
    const c=j===n?amber:green
    circle(x,y+56,30,c)
    if(n===j){draw('M'+(x-11)+' '+(y+45)+' l22 22 m0 -22 l-22 22',white,5)}
    else{draw('M'+(x-14)+' '+(y+56)+' l10 10 18 -22',white,5)}
  })
  mid(777,y+70,n===3?'1':'0',44,n===3?green:ink,700)
})
mid(450,877,'✓ 通过　　　 × 拒绝　　　 — 未执行',29,muted,560)
end('只看任务数，分不出前三次分别停在哪一步。')
begin('05-mounts',1118,'Secret 里没有 app.crt，文件哪来的？','从印刷服务的 Pod 看两组挂载。路径均为示例。','程序从挂载目录读取三份文件。Secret 里的 tls.crt 改名为 app.crt，tls.key 改名为 app.key。Kubernetes API 有自己独立的信任根。')
box(42,246,816,522,white,16,edge)
box(42,246,816,81,green,16);box(42,300,816,27,green)
mid(450,300,'校刊服务间通信   ·   应用证书卷',35,white,650)
text(78,386,'Secret 字段',32,muted,600)
text(461,386,'容器中的文件名',32,muted,600)
;[['ca.crt','ca.crt','信任根'],['tls.crt','app.crt','服务证书'],['tls.key','app.key','服务私钥']].forEach(([src,dst,t],i)=>{
  const y=407+i*83
  box(64,y,772,72,i===1?mint:paper,10)
  text(88,y+48,src,35,ink,650)
  draw('M317 '+(y+36)+' h92 m-13 -11 l13 11 -13 11',green,4)
  text(466,y+48,dst,35,green,700)
  text(809,y+47,t,29,muted,600,'end')
})
mid(450,723,'只读挂载目录    /etc/magazine',32,ink,640)
box(42,801,816,178,sky,16)
text(69,856,'访问 Kubernetes API   ·   集群提供的卷',34,blue,650)
text(70,920,'kube-root-ca.crt',32,ink,620)
draw('M398 910 h65 m-12 -11 l12 11 -12 11',blue,4)
text(500,920,'另一个目录的 ca.crt',31,ink,600)
end('看卷的来源和挂载路径，才能知道用的是哪一份。')
Promise.all(jobs).catch(error=>{console.error(error);process.exitCode=1})
