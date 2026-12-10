# 公开来源核查表

核查日期：2026 年 12 月 6 日。此表服务于[正文](../wechat-bitcoin-quantum-ai-cryptography-panic.md)的编辑与后续更新。

## 当前消息与市场背景

| 来源 | 本文采用的内容 | 不能据此确认的内容 |
| --- | --- | --- |
| [NCSC：12 月 1 日研究评估](https://www.ncsc.gov.uk/news/ncsc-statement-on-recent-post-quantum-cryptography-research) | 对 11 月底四篇公开格密码论文的评估；其认为该研究不构成对已部署 ML-KEM、ML-DSA 的实际威胁 | 该判断不能自动推广到其他未公开发现，也不保证所有密码实现安全 |
| [12 月 2 日 ONCD、NSA、CISA 联合声明](https://www.whitehouse.gov/wp-content/uploads/2026/12/Encryption-Statement.pdf) | 部分现用密码体系受到企业研究发现影响；要求加速迁移，同时没有将威胁评为即时且广泛 | 没有点名 secp256k1 被实用攻破，不能代填具体算法、资源和受影响资产 |
| [12 月 5 日 OpenAI、Anthropic 联合声明](https://openai.com/index/joint-statement-recent-advances-cryptography/) | 发现底层数学弱点、具体方法未公开；声明称不影响 NIST 后量子标准，且与前述公开格密码论文无关 | 外界尚不能据声明独立复现攻击，不能证明已能恢复比特币私钥 |
| [CoinDesk：12 月 3 日市场报道](https://www.coindesk.com/markets/2026/12/03/bitcoin-sinks-to-lowest-since-2024-as-nsa-and-cloudflare-warnings-stoke-cryptography-fears) | 密码学担忧被报道为抛售催化因素，并有杠杆清算放大波动 | 新闻归因不是因果识别；不据此计算破解概率，也不认为它解释了全部跌幅 |

新闻时间线明确区分两组研究。本文对未公开发现只转述声明边界，不声称掌握内部方法。

## 密码学、量子算法与工程条件

| 来源 | 用途与核查要点 |
| --- | --- |
| [Bitcoin 交易开发指南](https://developer.bitcoin.org/devguide/transactions.html) | UTXO、输出花费条件与交易验证。单签用于教学，不将它推广为所有输出的完整授权条件 |
| [BIP 340](https://github.com/bitcoin/bips/blob/master/bip-0340.mediawiki) | Schnorr、secp256k1 与完整签名规范；正文给出简化代数关系，脚本不是协议实现 |
| [Shor 原论文](https://arxiv.org/abs/quant-ph/9508027) | 量子算法针对整数分解与离散对数的能力；不从算法复杂度直接推出现实破解日期 |
| [IBM：Shor 教程](https://quantum.cloud.ibm.com/learning/en/courses/fundamentals-of-quantum-algorithms/phase-estimation-and-factoring/shor-algorithm) | 整数分解、求周期的量子部分与经典后处理。分解 15 的手算只解释一条归约路线 |
| [Grover 原论文](https://arxiv.org/abs/quant-ph/9605043)、[IBM Grover 教程](https://quantum.cloud.ibm.com/learning/en/modules/computer-science/grovers) | 无结构搜索的平方根查询优势、相位标记与振幅放大；计算 oracle、纠错和运行时间要另计 |
| [Google：椭圆曲线密码资源估算](https://research.google/pubs/securing-elliptic-curve-cryptocurrencies-against-quantum-vulnerabilities-resource-estimates-and-mitigations/) | 2026 年论文页面摘要给出两组电路估算。正文只引用其中 `<1200` 逻辑量子比特、`<9000 万` Toffoli 门的一组，不混用另一组较低门数；这是研究估算，不是真机盗币证明 |
| [AlphaQubit 介绍](https://blog.google/innovation-and-ai/models-and-research/google-deepmind/alphaqubit-quantum-error-correction/) | AI 用于量子纠错解码的公开例子；不声称该成果已满足真实密码攻击的实时性和规模要求 |
| [Anthropic 格密码研究材料](https://github.com/anthropics/formal-math/tree/main/lattices)、[可读取的原始 README](https://raw.githubusercontent.com/anthropics/formal-math/main/lattices/README.md) | 四篇论文、Lean 4 材料与 AI 参与说明；仓库也列出形式化对应关系和限制。本文未运行 Lean 证明检查器，也未独立复核全部定理 |

通用数学关系、Hadamard 门的两次变换和玩具演算用于解释概念，不代表这些来源提供了可直接攻击现实系统的代码。脚本中的 Grover 概率由振幅模拟计算，再与相应分数核对，没有使用未经测量的硬件性能数据。

## 标准、提案与迁移

| 来源 | 用途与边界 |
| --- | --- |
| [NIST：后量子密码说明](https://www.nist.gov/cybersecurity-and-privacy/what-post-quantum-cryptography) | 后量子算法可运行在经典计算机上；它与量子通信、量子硬件是不同概念 |
| [NIST：2024 年首批标准说明](https://www.nist.gov/news-events/news/2024/08/nist-releases-first-3-finalized-post-quantum-encryption-standards) | FIPS 203 的 ML-KEM 是密钥封装；FIPS 204 的 ML-DSA、FIPS 205 的 SLH-DSA 是数字签名。不能将三者统称为可替换比特币签名的三种算法 |
| [BIP 360](https://github.com/bitcoin/bips/blob/master/bip-0360.mediawiki)、[原始文本](https://raw.githubusercontent.com/bitcoin/bips/master/bip-0360.mediawiki) | 核查日为 Draft；降低长期公钥暴露，不单独解决全部短期暴露与签名量子风险 |
| [BIP 361](https://github.com/bitcoin/bips/blob/master/bip-0361.mediawiki)、[原始文本](https://raw.githubusercontent.com/bitcoin/bips/master/bip-0361.mediawiki) | 核查日为 Draft；讨论迁移和旧签名退场，仍有待确定的前置签名提案。不是已部署的网络规则；其背景描述不替代 NIST 的标准用途说明 |

## 本地验证与未验证事项

本轮本地验证范围：标准库教学脚本的数学断言；六张 SVG 解析和 PNG 生成；逐张查看 PNG 文字布局；正文与附件相对链接、代码围栏和文件格式检查。

外部来源核查是阅读公开声明、规范与论文摘要等材料，不包括：独立证明未公开密码分析结果、重建全部研究电路、运行 Lean 仓库、使用量子硬件，或测量真实比特币私钥恢复。

发表前如出现后续论文、勘误、攻击演示或 BIP 状态变化，应重新核查时间线和结论。所有安全判断均以明确算法、参数、暴露条件和证据为范围，不由价格走势反推。
