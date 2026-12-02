# browser-agent-kit

一个**教 AI agent 操作浏览器**的可复用脚手架。核心是一套通用手艺——怎么"看"网页、怎么"点"、怎么"回看确认"、怎么处理弹窗和窗口休眠——外加一个真实落地案例。

**不是某个游戏的专属工具**，游戏只是其中一个案例。任何"要让 agent 操作网页"的任务，都能拿这套手艺直接套用。

---

## 三步上手

1. **读方法论**：先看 `METHODOLOGY.md`，用大白话搞懂 agent 是怎么看、怎么点的。
2. **起浏览器**：`python core/start_browser.py 9222 mytask`（每个任务一个独立端口+profile，互不顶号）。
3. **写你的任务**：`from core.browser import Browser`，用它看、点、截图，套上你自己任务的规则。

---

## 目录结构

| 路径 | 是什么 |
|---|---|
| `METHODOLOGY.md` | 大白话方法论：怎么看、怎么点、怎么回看（必读） |
| `docs/pitfalls.md` | 通用踩坑清单：现象 → 原因 → 解法 |
| `core/browser.py` | 核心封装：连接、看、点、敲键盘、截图、关弹窗、防休眠（零业务逻辑） |
| `core/start_browser.py` | 启动一个或多个带调试端口的 Chrome，独立 profile |
| `examples/milkyway-idle/` | 一个真实落地案例（仅作示范，不展开游戏细节） |
| `deps/` | 自带的 websocket-client，无需 pip install |

---

## 依赖

- Python 3.9+，Google Chrome（找不到时设环境变量 `CHROME_BIN`）。
- 无需 pip install（依赖已自带）。

---

## 核心思想：分层

| 层 | 是什么 | 能否迁移 |
|---|---|---|
| **手艺层**（`core/` + `METHODOLOGY.md` + `docs/`） | 怎么看、怎么点、怎么回看、怎么处理弹窗和休眠 | ✅ 完全通用 |
| **规则层**（每个任务自己的红线） | 哪些能点、哪些不能点、业务优先级 | ❌ 每个任务另写 |

拿它去干别的网页活：手艺直接拿走，规则换成那件活的规则即可。

---

## 一个最小示例

```python
from core.browser import Browser

b = Browser(9222)                 # 连上 localhost:9222 的 Chrome
print(b.eval("document.title"))   # 看：读标题
b.close_modals()                  # 关掉挡路的弹窗
b.click("text=登录")              # 点：点「登录」按钮
b.screenshot("out.png")           # 看：截图（读 DOM 读不到时用）
b.close()
```

完整选择器语法和所有能力，见 `core/browser.py` 里的注释和 `docs/pitfalls.md`。

---

## 安全红线（对所有使用此脚手架的 agent 通用）

- 不读取、不输出密码、cookie、token、Authorization 头、浏览器 profile 内容。
- 不绕过验证码、2FA、付费墙、风控。
- 账号、密码、登录态绝不写进代码或文档，更不要提交到仓库。
