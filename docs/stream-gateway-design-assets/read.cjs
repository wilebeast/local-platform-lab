// Offline reader for a trusted local article. Build with Node.js and marked.
const { readFileSync, writeFileSync } = require('node:fs')
const { join, posix } = require('node:path')
const { pathToFileURL } = require('node:url')

// The Markdown lives in docs/, the preview one directory deeper.
function relocate(href) {
  if (/^(?:[a-z][a-z0-9+.-]*:|[/#?]|$)/i.test(href)) return href
  const [path] = href.split(/[?#]/, 1)
  return posix.normalize('../' + path).replace(/^\.\.\/stream-gateway-design-assets\//, '') + href.slice(path.length)
}

async function main() {
  const { marked } = await import(pathToFileURL(require.resolve('marked')).href)
  const source = readFileSync(join(__dirname, '..', 'wechat-stream-gateway-design.md'), 'utf8')
  const sections = []
  const plain = s => s.replace(/<[^>]*>/g, '').trim()
  const article = marked.parse(source, {
    walkTokens(token) {
      if (token.type === 'image' || token.type === 'link') token.href = relocate(token.href)
    }
  }).replace(/<h2>(.*?)<\/h2>/gs, (_, heading) => {
    const id = 'section-' + String(sections.length + 1).padStart(2, '0')
    sections.push(`<li><a href="#${id}">${plain(heading)}</a></li>`)
    return `<h2 id="${id}">${heading}</h2>`
  })
  const title = plain(article.match(/<h1>(.*?)<\/h1>/s)?.[1] || '')
  if (!title || !sections.length) throw Error('正文缺少标题或章节')
  const menu = `<details id="contents">
<summary>文章目录</summary>
<nav aria-label="文章目录"><ol>${sections.join('\n')}</ol></nav>
</details>`
  writeFileSync(join(__dirname, 'read.html'), `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>${title}</title>
<style>
:root{--ink:#112f3d;--jade:#00766a;--blue:#2655ae;--line:#d3ded9;--paper:#f7f7f2}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.92 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere;-webkit-text-size-adjust:100%}
main{width:min(100%,748px);margin:auto;padding:clamp(26px,6vw,58px) clamp(16px,4.6vw,36px) 70px}
header{font-size:13px;font-weight:650;letter-spacing:.12em;line-height:1.5;color:var(--jade)}
header::before{content:"";display:inline-block;height:1em;width:.3em;vertical-align:-.13em;margin-right:.65em;background:var(--jade)}
h1,h2,h3{line-height:1.43;text-wrap:pretty}
h1{font-size:clamp(26px,5.9vw,36px);margin:15px 0 24px;letter-spacing:-.015em}
h2{border-top:2px solid var(--jade);padding-top:15px;margin:52px 0 24px;font-size:clamp(22px,4.5vw,26px);scroll-margin-top:24px}
h3{font-size:20px;margin:32px 0 14px}
p{margin:1.15em 0}
a{color:var(--blue);text-underline-offset:.22em;text-decoration-thickness:1px}
a:focus-visible,summary:focus-visible{outline:2px solid var(--blue);outline-offset:4px}
strong{color:#005f55;font-weight:680}
ol,ul{padding-inline-start:1.5em}
li{margin:.55em 0}
li::marker{color:var(--jade);font-weight:650}
details{border-block:1px solid var(--line);font-size:15px;margin-bottom:28px}
summary{cursor:pointer;color:var(--jade);font-weight:600;line-height:24px;padding:11px 0}
nav ol{list-style:none;padding:0;margin:0 0 10px}
nav li{margin:0;border-top:1px dashed var(--line)}
nav a{display:block;line-height:1.6;padding:10px 0;color:var(--ink);text-decoration:none}
nav a:hover{color:var(--jade)}
blockquote{margin:1.45em 0;border-left:3px solid var(--jade);padding:5px 0 5px 17px;color:#185247}
blockquote p{margin:.25em 0}
img{display:block;max-width:100%;height:auto;margin:1.75em auto}
pre,code{font: .89em/1.65 ui-monospace,"SFMono-Regular",Consolas,monospace}
code{background:#e6eeeb;border-radius:4px;padding:.1em .22em}
pre{white-space:pre-wrap;margin:1.5em 0;padding:16px 18px;background:var(--ink);color:#e9f5f1;border-radius:7px;tab-size:2}
pre code{background:none;color:inherit;padding:0;font-size:inherit}
table{border-collapse:collapse;width:100%;margin:1.6em 0;font-size:15px;line-height:1.6}
th,td{padding:10px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#e1eee9;color:#005f55;font-weight:650}
th:not([align]){text-align:left}
hr{width:58px;margin:42px auto;border:none;border-top:2px solid var(--line)}
footer{border-top:1px solid var(--line);margin-top:42px;padding-top:14px;font-size:14px;text-align:right}
@media(max-width:480px){table{font-size:14px}th,td{padding:9px 5px}pre{padding:13px 12px;font-size:14px}h2{margin-top:40px}}
@media print{body{background:white;font-size:11pt}main{padding:0}details,footer{display:none}h1,h2,h3{break-after:avoid}img,pre,tr{break-inside:avoid}img{max-height:84vh}}
</style>
</head>
<body>
<main>
<header>流式网关设计　／　工程实践</header>
<article>${article.replace('</h1>', () => '</h1>\n' + menu)}</article>
<footer><a href="#contents">回到目录 ↑</a></footer>
</main>
</body>
</html>
`)
}
main().catch(e => { console.error(e); process.exitCode = 1 })
