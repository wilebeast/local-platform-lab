const fs = require('node:fs')
const path = require('node:path')
const { marked } = require('marked')
const md = fs.readFileSync(path.join(__dirname, '../wechat-mtls-service-identity.md'), 'utf8')
const title = md.match(/^# (.+)$/m)[1]
const article = marked.parse(md).replace(/src="mtls-service-identity-assets\/([a-z0-9-]+\.png)"/g, (_, name) =>
  'src="data:image/png;base64,' + fs.readFileSync(path.join(__dirname, name)).toString('base64') + '"'
)
fs.writeFileSync(path.join(__dirname, 'read.html'), `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${title}</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#faf9f4;color:#19363d;font:17px/1.9 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
main{max-width:740px;margin:auto;padding:clamp(18px,5vw,48px);background:#fff;overflow-wrap:anywhere}
header{display:flex;justify-content:space-between;color:#006658;border-bottom:2px solid #006658;font-size:14px;font-weight:650;letter-spacing:1px;padding:8px 0}
h1,h2,h3{line-height:1.45;text-wrap:balance}
h1{font-size:clamp(26px,4vw,36px);margin:1em 0}
h2{font-size:1.35em;color:#006658;margin:2.2em 0 1em;padding-top:.7em;border-top:1px solid #bddad1}
h3{font-size:1.13em;margin:1.75em 0 .5em}
p{margin:1em 0}ul,ol{padding-left:1.45em}li{margin:.4em 0}strong,a{color:#006658}a{text-underline-offset:4px}
img{display:block;max-width:100%;height:auto;border-radius:9px;margin:1.5em auto}
code{font: .9em/1.65 ui-monospace,monospace;background:#eef5f3;padding:.07em .15em;border-radius:.22em}
pre{background:#122f39;color:#e0fff6;border-radius:8px;padding:1em;white-space:pre-wrap;overflow-wrap:anywhere}
pre code{background:transparent;padding:0}
table{border-collapse:collapse;width:100%;margin:1.45em 0;font-size:clamp(14px,2vw,16px);line-height:1.6;table-layout:fixed}
th,td{padding:.65em .45em;border:1px solid #ccdad7;text-align:left;vertical-align:top}
th{background:#e1f4eb;color:#005547}tr:nth-child(even){background:#faf9f4}
@media print{main{max-width:none;padding:0}tr,img{break-inside:avoid}h2,h3{break-after:avoid}img{max-height:75vh}}
</style></head>
<body><main><header><span>校刊印刷室</span><span>技术实践　/　P42</span></header>
<article>${article}</article></main></body></html>\n`)
