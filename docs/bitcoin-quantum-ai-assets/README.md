# 比特币、量子计算与 AI：随文附件

正文：[比特币真的会被破解吗？从这轮恐慌，讲透密码学、量子计算与 AI](../wechat-bitcoin-quantum-ai-cryptography-panic.md)。

资料核对日期：2026 年 12 月 6 日。研究和提案状态可能继续变化，后续发表前应重新检查新闻时间线。

## 三组教学演算

从项目根目录执行，要求 Python 3.8 或以上，仅使用标准库：

```bash
python3 docs/bitcoin-quantum-ai-assets/toy_crypto_lab.py
```

| 演算 | 可核对的结果 | 解释边界 |
| --- | --- | --- |
| 玩具椭圆曲线与简化 Schnorr 等式 | 模 17 的曲线、基点阶 19；7G=(0,6)；sG=R+eQ；重复 nonce 的代数泄漏 | 参数很小，挑战值手工选取；不实现 secp256k1 或 BIP 340 |
| 15 的分解与周期 | 2ˣ mod 15 的周期为 4；最大公约数后处理得到 3、5 | 经典枚举周期，不实现 Shor 的量子子程序 |
| Grover 振幅演化 | N=8、一个标记项；0 至 3 次迭代的目标概率为 1/8、25/32、121/128、169/512 | 经典模拟振幅，预设标记项；不实现真实密码攻击的可逆判定电路 |

程序检查曲线关系、签名等式、篡改响应不通过、nonce 复用推导、因数乘积、概率归一化和过度迭代。成功运行时最后输出：

```text
All teaching checks passed. No real keys, networks or quantum hardware were used.
```

这些演算帮助理解数学关系，不能用于推算真实密钥的破解速度。程序不连接网络、不读取钱包、不接触真实凭据，也没有调用量子硬件。正文中 Hadamard 门的两次变换另以代数等式说明，不计入这三组程序演算。

## 原创配图

PNG 用于排版，SVG 用于后续修改。六张均为概念说明图，不是实验测量曲线。

| 图 | PNG | SVG |
| --- | --- | --- |
| 数学发现与实际盗币之间的环节 | [01](01-evidence-to-attack.png) | [源文件](01-evidence-to-attack.svg) |
| 签名、哈希与工作量证明 | [02](02-bitcoin-security-jobs.png) | [源文件](02-bitcoin-security-jobs.svg) |
| Shor 与 Grover 的区别 | [03](03-shor-versus-grover.png) | [源文件](03-shor-versus-grover.svg) |
| 逻辑电路与物理实现 | [04](04-algorithm-to-hardware.png) | [源文件](04-algorithm-to-hardware.svg) |
| AI 可能加速的研究与工程环节 | [05](05-ai-acceleration-paths.png) | [源文件](05-ai-acceleration-paths.svg) |
| 后量子迁移的工作范围 | [06](06-migration-and-reading-checklist.png) | [源文件](06-migration-and-reading-checklist.svg) |

SVG 生成脚本：[generate_diagrams.py](generate_diagrams.py)。

```bash
python3 docs/bitcoin-quantum-ai-assets/generate_diagrams.py
```

本轮 PNG 由 macOS Quick Look 按 1600 像素渲染，随后将 `.svg.png` 文件名改成 `.png`，并逐张检查文字和布局。生成脚本只更新 SVG，不自动重新渲染 PNG。

## 来源与核查范围

[公开来源核查表](source-verification.md)记录新闻、算法、资源估算和提案分别支持的结论，以及未完成的外部验证。

正文、图和代码均为本地稿件，尚未发布；阅读或演算通过不等于独立复现了被引用的密码分析研究。
