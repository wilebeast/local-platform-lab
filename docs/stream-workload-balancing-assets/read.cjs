// Render the local article for mobile preview. Only library dependency is marked.
const { readFileSync, writeFileSync } = require('node:fs')
const { join } = require('node:path')
const { pathToFileURL } = require('node:url')
async function main () {
  const { marked } = await import(pathToFileURL(require.resolve('marked')).href)
  const markdown = readFileSync(join(__dirname, '..', 'wechat-stream-workload-balancing.md'), 'utf8')
  const title = markdown.split('\n')[0].slice(2)
  const html = marked.parse(markdown)
    .replaceAll('src="stream-workload-balancing-assets/', 'src="')
    .replaceAll('href="../labs/', 'href="../../labs/')
  writeFileSync(join(__dirname, 'read.html'), `<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${title}</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#fff;color:#182f3d;font:17px/1.9 system-ui,"PingFang SC",sans-serif;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
main{width:min(100%,720px);margin:auto;padding:24px clamp(15px,4.5vw,30px) 65px}
header{font-size:13px;color:#006c65;font-weight:650;letter-spacing:.08em}
h1,h2,h3{color:#102b3c;line-height:1.4;text-wrap:pretty}
h1{font-size:clamp(26px,5vw,36px);margin:14px 0 30px}
h2{font-size:23px;margin:50px 0 22px;padding-top:15px;border-top:3px solid #00776c}
h3{font-size:20px;margin-top:32px}
p{margin:1.15em 0}
strong{color:#075b57}
ul,ol{padding-inline-start:1.42em}
li{margin-block:12px}
li::marker{color:#00776c}
img{width:100%;height:auto;display:block;margin:1.8em auto}
table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.55}
td,th{padding:10px 7px;border-bottom:1px solid #d0dcdb}
th{background:#e1f3ec;color:#075b57;text-align:left}
th[align=right]{text-align:right}
table:has(th:nth-child(3)) th:first-child{width:47%}
table:has(th:nth-child(3)) td:not(:first-child){white-space:nowrap}
table:not(:has(th:nth-child(3))) th:first-child{width:36%}
blockquote{padding:13px 16px;margin:1.3em 0;background:#f2f8f6;color:#075b57;border-left:3px solid #00776c}
blockquote p{margin:0}
hr{margin-top:42px;border:0;border-top:1px solid #d0dcdb}
hr~ul{font-size:15px}
a{color:#3057a1;text-underline-offset:3px}
@media(max-width:400px){td,th{font-size:14px;padding:9px 5px}}
</style>
<main>
<header>流式网关实验室　／　工程实践</header>
<article>${html}</article>
</main>
</html>\n`)
}
main().catch(e => { console.error(e); process.exitCode = 1 })
