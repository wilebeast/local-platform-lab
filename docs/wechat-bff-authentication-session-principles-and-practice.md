# 一次登录之后，系统究竟做了什么？

> 从密码校验、JWT、Session、Refresh Token、Cookie、CSRF 到二次认证，完整拆解一套 BFF 认证体系。

![认证信任链总览](./wechat-bff-authentication-assets/auth-trust-chain.svg)

用户在登录页面输入邮箱和密码，点击“登录”。

从用户视角看，这只是一次普通的 HTTP 请求；但在一套完整的认证系统中，背后至少发生了以下过程：

```text
密码校验
  ↓
创建登录 Session
  ↓
签发 Access JWT
  ↓
生成 Refresh Token
  ↓
写入安全 Cookie
  ↓
BFF 验证 JWT 与 Session
  ↓
CSRF 防护
  ↓
二次认证与恢复机制
```

本文不从孤立的术语开始，而是沿着一次真实登录的完整生命周期，解释每个组件解决的问题、数据存在哪里、凭证怎样失效，以及实践中暴露出的设计边界。

---

## 一、认证系统究竟要解决什么问题？

一套认证系统至少要回答五个问题：

1. 你是谁？
2. 这次登录是否仍然有效？
3. 当前请求是不是你主动发起的？
4. 内部请求是否真的经过可信网关？
5. 凭证泄漏、密码修改或设备丢失后，如何撤销权限？

对应的安全机制并不相同：

| 问题 | 主要机制 |
| --- | --- |
| 你是谁 | 密码、TOTP、Passkey |
| 登录是否仍有效 | Session、Access JWT、用户版本 |
| 请求是否由用户主动发起 | CSRF Token、Origin 校验 |
| 请求是否来自可信网关 | Gateway Signature |
| 请求内容是否被修改 | Ed25519、HMAC、Body Hash |
| 请求是否被重放 | Timestamp、Request ID、Challenge |
| 长期会话如何延续 | Refresh Token Rotation |
| 凭证如何撤销 | Session 状态、用户版本、凭证状态 |

第一个重要结论是：

> JWT 验签成功，不等于请求没有被重放；Cookie 安全，不等于没有 CSRF；使用 HTTPS，也不等于应用层请求签名已经覆盖了请求正文。

---

## 二、先画清楚整条信任链

```mermaid
flowchart LR
    U[浏览器] -->|Cookie + CSRF Header| G[API 网关]
    G -->|Gateway Signature| B[BFF]
    B -->|gRPC / 内部请求| A[用户服务]
    A --> P[(PostgreSQL)]
    A --> R[(Redis)]
    B --> R

    U1[Access JWT] -.保存在.-> U
    U2[Refresh Token] -.保存在.-> U
    U3[CSRF Token] -.保存在.-> U

    P1[密码哈希 / TOTP / Passkey / 审计] -.长期事实.-> P
    R1[Session / Refresh 摘要 / Challenge] -.短期状态.-> R
```

各层职责应保持清晰：

| 组件 | 主要职责 | 不应该负责 |
| --- | --- | --- |
| 浏览器 | 保存安全 Cookie，携带请求 | 决定用户身份是否可信 |
| API 网关 | 路由、限流、来源控制、网关签名 | 代替用户服务保存密码 |
| BFF | 验证网关、JWT、Session、CSRF，生成可信 Actor | 自己发明认证事实 |
| 用户服务 | 密码/TOTP/Passkey 认证、Session 生命周期、JWT 签发 | 把长期凭证散落到业务服务 |
| PostgreSQL | 保存长期、可审计的身份凭证事实 | 承担高频短期 Challenge |
| Redis | 保存可过期、可原子消费的认证状态 | 作为长期凭证唯一存储 |

---

## 三、第一关：密码究竟保存在哪里？

系统绝不能保存用户的明文密码。

推荐把用户身份和密码凭证拆成两张表：

```text
users
  ├─ id
  ├─ normalized_email
  ├─ status
  └─ version
       │
       │ 1 : 1
       ▼
user_password_credentials
  ├─ user_id
  ├─ password_hash
  ├─ status
  ├─ credential_version
  └─ changed_at
```

数据库保存的是 Argon2id 密码哈希，形态类似：

```text
$argon2id$v=19$m=65536,t=3,p=2$<salt>$<digest>
```

它包含：

- Argon2id 算法版本；
- 内存成本；
- 迭代次数；
- 并行度；
- 每个密码独立的随机 Salt；
- 最终摘要。

登录时并不存在“解密数据库密码”的过程：

```mermaid
flowchart TD
    P[用户提交密码] --> H[读取哈希中的 Salt 与参数]
    H --> A[重新执行 Argon2id]
    A --> C{常量时间比较}
    C -->|一致| OK[认证通过]
    C -->|不一致| NO[统一返回 invalid credentials]
```

### 为什么用户不存在时也要计算一次假哈希？

如果“用户不存在”立即返回，而“密码错误”需要执行昂贵的 Argon2id，攻击者可以通过响应时间判断邮箱是否已注册。

因此即使用户不存在，也应执行一次参数相同的假密码哈希验证，让两条失败路径耗时接近。

### 安全观察点

- 日志不能打印明文密码；
- 数据库不能保存可逆密码；
- 修改密码必须提升凭证版本或用户版本；
- 密码错误和用户不存在应返回相同错误；
- 密码策略不能代替慢哈希。

---

## 四、第二关：登录成功后为什么还要创建 Session？

密码校验只证明：

> 用户在登录的那个瞬间提供了正确凭证。

它不能回答：

- 用户后来是否退出登录；
- 密码是否已经修改；
- 当前设备是否已被管理员踢下线；
- 这次登录是否完成 TOTP；
- 这次会话是否已经撤销。

因此登录成功后，系统创建 Session：

```json
{
  "id": "session-A",
  "user_id": "user-001",
  "user_version": 1,
  "auth_methods": ["pwd", "totp"],
  "authenticated_at": 1793000000,
  "status": "active"
}
```

Redis Key：

```text
auth:session:<sid>
```

例如：

```text
auth:session:session-A
```

Session 是一次登录的服务端状态，也是注销、强制下线和设备管理的控制点。

---

## 五、第三关：JWT 中的 `sub`、`sid`、`jti`、`ver` 分别是什么？

Access JWT 可以包含：

```json
{
  "sub": "user-001",
  "sid": "session-A",
  "jti": "token-002",
  "ver": 1,
  "amr": ["pwd", "totp"],
  "auth_time": 1793000000,
  "iat": 1793000000,
  "exp": 1793001800,
  "iss": "identity-service",
  "aud": "api-bff"
}
```

| Claim | 含义 |
| --- | --- |
| `sub` | 当前用户是谁 |
| `sid` | 属于哪一次登录会话 |
| `jti` | 这是哪一枚具体 JWT |
| `ver` | 签发时的用户会话版本 |
| `amr` | 本次认证使用了哪些方式 |
| `auth_time` | 用户真正完成认证的时间 |
| `iat` / `exp` | Token 签发与到期时间 |
| `iss` / `aud` | 谁签发、发给谁使用 |

一次 Session 可以产生多枚 JWT：

```text
Session：sid=session-A
        │
        ├── JWT 1：jti=token-001
        ├── JWT 2：jti=token-002
        └── JWT 3：jti=token-003
```

刷新时：

```text
旧 JWT：sid=session-A，jti=token-001
新 JWT：sid=session-A，jti=token-002
```

`sid` 保持不变，`jti` 每次重新生成。

![JWT、Session 与 Refresh Token 的映射](./wechat-bff-authentication-assets/auth-token-redis-map.svg)

### 当前 Redis 映射

```text
JWT
├─ sub = user-001
├─ sid = session-A ───────────→ auth:session:session-A
├─ jti = token-002             当前不建立独立 Redis Key
└─ ver = 1 ───────────────────→ auth:user-version:user-001

Refresh Token
└─ SHA-256(raw token) ────────→ auth:refresh:<hash>
                                    │
                                    └─ user-001|session-A
```

这里的设计选择是：

- 使用 `sid` 撤销整次登录；
- 使用用户版本让全部旧会话统一失效；
- 不为每一枚 `jti` 建立高频 Redis 黑名单；
- `jti` 仍用于审计、追踪和必要时的单 Token 拒绝策略。

---

## 六、第四关：为什么选择 Ed25519 签发 JWT？

用户服务使用 Ed25519 私钥签发：

```text
JWT Header + Claims
        ↓
Ed25519 私钥签名
        ↓
Access JWT
```

BFF 只持有公钥：

```text
Access JWT
    ↓
Ed25519 公钥验签
    ↓
确认签发者与内容完整性
```

公钥可以验签，但不能伪造新 JWT。这使 BFF 不必持有 JWT 私钥，降低私钥泄漏面。

不过，公钥验签通过只是第一步。BFF 还应继续检查：

```text
alg / kid
iss / aud
iat / exp
sub / sid / jti
ver / auth_time / amr
Session 状态
用户当前版本
```

### Ed25519 是否需要 Nonce？

Ed25519 算法本身只需要私钥签名、公钥验签，不强制要求 Nonce。它证明的是真实性和完整性，不自动解决重放。

不同场景需要不同的防重放手段：

| 场景 | 防重放方式 |
| --- | --- |
| 短期 Access JWT | `exp`、Session、用户版本，必要时 `jti` 拒绝表 |
| API 请求签名 | Timestamp + Request ID/Nonce |
| Passkey/WebAuthn | 一次性 Challenge |
| Webhook | Event ID + Timestamp + 幂等落库 |

---

## 七、第五关：Refresh Token 为什么需要单独保存？

Access JWT 通常只有较短有效期，例如 30 分钟。为了避免用户频繁输入密码，系统签发 Refresh Token：

```text
Access Token：短期访问业务
Refresh Token：长期换取新的 Access Token
```

Refresh Token 通常不是 JWT，而是密码学安全的随机字符串。

服务端只保存它的 SHA-256：

```text
auth:refresh:<SHA-256(refresh-token)>
        ↓
user-001|session-A
```

原始 Token 只返回给浏览器，并存入 HttpOnly Cookie。

```mermaid
sequenceDiagram
    participant Browser as 浏览器
    participant BFF
    participant User as 用户服务
    participant Redis

    Browser->>BFF: refresh_token Cookie
    BFF->>User: 原始 Refresh Token
    User->>User: SHA-256(raw token)
    User->>Redis: GETDEL auth:refresh:<hash>
    Redis-->>User: userID|sid
    User->>Redis: GET auth:session:<sid>
    Redis-->>User: active Session
    User->>User: 新 jti + 新 JWT + 新 Refresh Token
    User->>Redis: SET 新 auth:refresh:<hash>
    User-->>BFF: 新 Token Pair
    BFF-->>Browser: 覆盖两个 Cookie
```

`GETDEL` 让旧 Refresh Token 在被读取后立即失效，实现 Refresh Token Rotation。

### 为什么不能只把 Refresh Hash 放进 Session？

刷新请求只有原始 Token。服务端计算 Hash 后，如果没有以 Hash 为 Key 的反向索引，就不知道该读取哪个 Session；扫描全部 Session 显然不可行。

```text
auth:refresh:<hash> → sid
```

提供了 O(1) 定位和原子消费能力。

### 为什么 Access JWT 里不保存 Refresh Token Hash？

Access Token 和 Refresh Token 应保持隔离：

- Access Token 会频繁出现在业务请求；
- Refresh Token 只应发送到认证接口；
- Access Token 泄漏不应帮助攻击者定位长期凭证；
- 下游服务无需知道 Refresh Token 的任何信息。

---

## 八、第六关：JWT 和 Refresh Token 都是 Cookie 吗？

准确地说：

> JWT 和 Refresh Token 是认证凭证，Cookie 是浏览器保存和传输凭证的载体。

当前模型包含三个 Cookie：

```text
浏览器 Cookie Jar
├─ access_token  = Access JWT
├─ refresh_token = 随机 Refresh Token
└─ csrf_token    = CSRF 随机值
```

推荐属性：

```http
Set-Cookie: access_token=<JWT>;
            Path=/;
            HttpOnly;
            Secure;
            SameSite=Strict
```

```http
Set-Cookie: refresh_token=<random>;
            Path=/api/v3/auth;
            HttpOnly;
            Secure;
            SameSite=Strict
```

路径隔离非常重要：

```text
GET /api/v3/profile
  → 携带 access_token
  → 不携带 refresh_token

POST /api/v3/auth/refresh
  → 携带 refresh_token
```

长期凭证只发送给认证接口，减少暴露范围。

---

## 九、第七关：为什么 Cookie Token 与 Header Token 相等可以防 CSRF？

Cookie 会被浏览器自动携带。攻击者即使不知道用户的 Access Token，也可能诱导浏览器替他提交请求。

双提交 Cookie 的防护条件是：

```text
csrf_token Cookie
        ==
X-CSRF-Token Header
```

![双提交 Cookie 的 CSRF 防护](./wechat-bff-authentication-assets/auth-csrf-defense.svg)

合法页面与恶意页面的能力不同：

| 能力 | 合法同源页面 | 恶意跨站页面 |
| --- | ---: | ---: |
| 浏览器自动携带目标站 Cookie | 是 | 可能是 |
| 读取目标站 CSRF Cookie | 是 | 否 |
| 设置正确的自定义 Header | 是 | 否 |
| 通过服务端相等校验 | 是 | 否 |

普通 HTML 表单不能自定义 `X-CSRF-Token`。跨站 JavaScript 如果设置自定义 Header，会触发 CORS 预检；只要服务端没有错误地允许恶意 Origin，正式请求就不会发出。

### 双提交模式必须满足的前提

1. CSRF Token 足够随机；
2. Cookie 使用 `Secure`；
3. 认证 Cookie 使用合理的 `SameSite`；
4. 不允许任意 Origin 携带凭证；
5. 服务端验证 `Origin`；
6. 高风险接口只接受预期 Content-Type；
7. CSRF Cookie 使用 Host-only 范围，避免不可信子域注入。

需要特别强调：

> CSRF Token 防跨站伪造，不防同源 XSS。攻击脚本一旦进入真实页面，就能读取 CSRF Token。

---

## 十、第八关：网关签名为什么必须覆盖 Body？

如果 Gateway HMAC 只签：

```text
Method
Path
Timestamp
User ID
```

它只能证明网关允许调用这个路径，不能证明请求正文没有被替换。

生产级规范化请求应至少包含：

```text
version
method
path
canonical query
timestamp
request_id
user_id
SHA-256(raw body)
```

```mermaid
flowchart LR
    B[Raw Body] --> H[SHA-256]
    H --> C[Canonical Request]
    M[Method] --> C
    P[Path + Query] --> C
    T[Timestamp] --> C
    R[Request ID] --> C
    U[User ID] --> C
    C --> S[HMAC-SHA256]
    S --> V[X-Gateway-Signature]
```

各字段解决的问题：

| 字段 | 作用 |
| --- | --- |
| Body Hash | 防止正文被替换 |
| Timestamp | 限制签名有效时间 |
| Request ID | 防止合法请求被原样重放 |
| Method / Path / Query | 防止把签名移植到另一接口 |
| User ID | 防止身份头被替换 |
| Key ID / Version | 支持密钥轮换与协议升级 |

本地端口转发直接访问 BFF 时，网络路径确实绕过了 API 网关；手动生成 Gateway HMAC 的目的，是模拟网关原本应添加的可信身份，而不是绕过 BFF 的业务认证。

---

## 十一、第九关：Session 与 Refresh Token 的过期时间怎么设计？

本地实践暴露了一个很有价值的时间边界。

假设：

```text
Session TTL = 7 天
Refresh Token TTL = 7 天
```

用户第 0 天登录：

```text
Session 在第 7 天到期
```

用户第 6 天刷新：

```text
新 Refresh Token 理论上在第 13 天到期
但 Session 第 7 天已经消失
```

结果是 Refresh Token Key 还存在，但刷新必然失败。

### 方案 A：绝对会话有效期

```text
Session 最大 7 天
新 Refresh Token TTL = Session 剩余时间
```

这是第一阶段最清晰、最容易审计的方案。

### 方案 B：滑动会话 + 绝对上限

```text
Idle Timeout：24 小时
Absolute Timeout：30 天
```

每次有效活动可以延长空闲期限，但永远不能超过绝对上限。

```mermaid
flowchart LR
    L[登录时刻] --> I1[24h Idle Window]
    I1 -->|第 20h 活跃| I2[重新获得 24h Idle Window]
    I2 -->|持续活跃| A[最多到 30 天 Absolute Limit]
```

无论选择哪一种，Session 应明确保存：

```text
created_at
last_activity_at
idle_expires_at
absolute_expires_at
status
```

刷新时，新的 Redis TTL 与 Cookie Max-Age 都应从同一生命周期模型计算，而不是各自硬编码。

---

## 十二、第十关：TOTP、恢复码和 Passkey 应该放在哪里？

认证数据应按生命周期分类。

### PostgreSQL：长期凭证事实

适合保存：

- 密码哈希；
- 加密后的 TOTP Secret；
- 恢复码摘要；
- Passkey Credential ID 与公钥；
- 凭证状态与版本；
- 认证安全审计。

### Redis：短期运行状态

适合保存：

- Session；
- Refresh Token 摘要；
- TOTP 设置 Challenge；
- TOTP 登录 Challenge；
- Passkey Ceremony；
- Request ID 防重放记录；
- 短期失败计数和限流状态。

划分原则：

```text
服务重启后仍必须长期存在的认证事实
        → PostgreSQL

短期、可过期、需要原子消费的运行状态
        → Redis
```

### TOTP Secret 为什么要加密而不是哈希？

密码验证只需比较哈希；但 TOTP 服务端需要取回 Secret 并计算当前动态码，因此不能使用不可逆哈希。

正确做法是：

```text
TOTP Secret
    ↓ AES-GCM
加密后保存 PostgreSQL
```

### 恢复码为什么只存摘要？

恢复码像一次性备用密码，服务端只需验证用户输入是否匹配，不需要还原原文，因此应保存不可逆摘要。

一次生成多枚，例如 10 枚：

```text
10 枚
  ↓ 消费一枚
9 枚
  ↓ 消费一枚
8 枚
```

每枚只能成功使用一次。

### Passkey 为什么必须有 Challenge？

```text
服务端生成随机 Challenge
        ↓
Authenticator 用私钥签名
        ↓
服务端用公钥验签
        ↓
Challenge 原子消费并失效
```

Challenge 本质上就是一次性 Nonce；没有它，旧签名可能被重放。

---

## 十三、一次完整登录的时序

```mermaid
sequenceDiagram
    participant Browser as 浏览器
    participant Gateway as API 网关
    participant BFF
    participant User as 用户服务
    participant PG as PostgreSQL
    participant Redis

    Browser->>Gateway: POST /auth/login + 邮箱/密码
    Gateway->>Gateway: 限流、Body Hash、Gateway HMAC
    Gateway->>BFF: 转发可信网关请求
    BFF->>User: Login(email, password)
    User->>PG: 查询 users + password credential
    PG-->>User: Argon2id hash + status
    User->>User: Argon2id 常量时间验证
    User->>Redis: 创建 auth:session:<sid>
    User->>User: Ed25519 签发 Access JWT
    User->>Redis: 保存 auth:refresh:<hash>
    User-->>BFF: Access JWT + Raw Refresh Token
    BFF-->>Browser: Set-Cookie access/refresh/csrf

    Browser->>BFF: 后续业务请求 + Cookies + CSRF Header
    BFF->>BFF: JWT 公钥验签
    BFF->>Redis: 检查 Session + User Version
    Redis-->>BFF: active + version matched
    BFF-->>Browser: 执行业务并返回响应
```

---

## 十四、实践观察清单

为了真正理解认证系统，不应只看接口返回 `200 OK`。建议逐层观察以下证据。

### 1. PostgreSQL

观察：

- 用户状态；
- 凭证状态；
- 哈希算法名称；
- 哈希长度；
- 凭证版本；
- 密码修改时间。

不要输出：

- 完整密码哈希；
- TOTP Secret；
- 恢复码原文；
- Passkey 私钥——它本来就不应到达服务端。

### 2. Redis

观察：

```text
TYPE auth:session:<sid>
TTL  auth:session:<sid>

TYPE auth:refresh:<hash>
TTL  auth:refresh:<hash>

GET  auth:user-version:<user-id>
```

不要在聊天、日志或截图中展示完整 Session ID、Refresh Token 或 Cookie。

### 3. 浏览器 Cookie

重点检查：

- `HttpOnly`；
- `Secure`；
- `SameSite`；
- `Path`；
- `Max-Age`；
- 普通业务请求是否错误携带 Refresh Token。

### 4. JWT

可以观察 Claims 结构，但不要粘贴真实 JWT。重点确认：

```text
alg / kid
iss / aud
sub / sid / jti
ver / amr / auth_time
iat / exp
```

---

## 十五、当前实验实现与生产改进建议

本文既包含已经验证的实验行为，也包含从实践中推导出的生产改进，二者不能混为一谈。

| 领域 | 当前实验行为 | 生产建议 |
| --- | --- | --- |
| 密码 | PostgreSQL + Argon2id | 增加密码历史、泄漏密码检查与审计 |
| JWT | Ed25519，包含 `sid/jti/ver/amr` | 建立 `kid` 轮换与 JWKS 缓存策略 |
| Session | Redis，TTL 使用 RefreshTTL | 增加绝对/空闲到期字段，统一计算 TTL |
| Refresh Token | SHA-256 Key + `GETDEL` 轮换 | 增加 Token Family 与复用检测 |
| Gateway HMAC | 基础可信网关证明 | 纳入 Query、Body Hash、Request ID 与版本 |
| CSRF | Cookie/Header 双提交 | 同时校验 Origin、CORS 与 Host-only Cookie |
| TOTP 长期凭证 | 实验中仍可能保存在 Redis | 迁入 PostgreSQL，Secret 使用 AES-GCM |
| 恢复码 | 多摘要、单枚消费模型 | 增加生成批次、使用时间和安全通知 |
| Passkey | 公钥凭证 + 短期 Ceremony | 长期凭证迁 PostgreSQL，Challenge 留 Redis |
| 强制下线 | Session 状态 + 用户版本 | 密码重置、风险事件统一触发版本提升 |

### 一个值得补充的 Refresh Token 能力

只使用 `GETDEL` 可以保证旧 Token 一次性消费，但无法完整识别“旧 Token 被攻击者再次使用”。生产系统可增加 Token Family：

```text
family-A
├─ token-1：rotated
├─ token-2：rotated
└─ token-3：active
```

如果已经被轮换的 `token-1` 再次出现，说明可能发生泄漏。系统可以撤销整个 Family 和对应 Session。

---

## 十六、最值得记住的十五条原则

1. 密码只能保存慢哈希，不能保存明文或可逆密码。
2. JWT 表达短期身份声明，不等于 Session。
3. `sid` 标识登录会话，`jti` 标识具体 JWT。
4. Session 是注销、设备管理和强制下线的控制点。
5. Access Token 应短期，Refresh Token 应轮换。
6. Redis 保存 Refresh Token 摘要，不保存原文。
7. Refresh Token 不应放入 Access JWT。
8. Cookie 自动携带凭证，因此必须防 CSRF。
9. CSRF 防跨站伪造，但不能防同源 XSS。
10. 公私钥签名保证真实性与完整性，不自动防重放。
11. 请求签名应覆盖 Method、Path、Query、Body Hash 和 Request ID。
12. 长期凭证事实放 PostgreSQL，短期 Challenge 和 Session 放 Redis。
13. Session、Refresh Token 和 Cookie 必须共用同一生命周期模型。
14. 修改或重置密码后，应提升用户版本并撤销旧 Session。
15. 高风险操作应要求近期认证或二次验证，而不是只检查“当前已登录”。

---

## 结语

认证系统不是“登录成功后发一个 JWT”这么简单。

真正需要治理的是一整条信任链：

```text
密码证明初始身份
        ↓
Session 表达登录状态
        ↓
JWT 表达短期访问权
        ↓
Refresh Token 延续会话
        ↓
Cookie 安全传递凭证
        ↓
CSRF 防止跨站借用
        ↓
Gateway Signature 保护服务边界
        ↓
TOTP / Passkey 提升高风险操作可信度
```

一个成熟的认证系统，并不依赖某一个“足够安全”的算法，而是让不同机制各自解决一个明确问题，并让它们在生命周期、存储位置、验证责任和撤销模型上彼此配合。

本次实践最重要的结论是：

> 安全不是增加更多 Token，而是清楚每一种 Token 代表什么、存在哪里、由谁验证、何时失效，以及发生泄漏后如何撤销。
