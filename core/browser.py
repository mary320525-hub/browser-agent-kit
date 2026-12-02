#!/usr/bin/env python3
"""通用浏览器操作封装（零业务逻辑）。

这是「agent 操作浏览器」脚手架的核心：一个能"看"网页、能"点"、能"敲键盘"、
能"截图"、能处理弹窗和窗口休眠的浏览器遥控器。任何网页任务都能直接 import 使用。

依赖：本仓库自带的 deps/websocket-client（无需 pip install）；一个带调试端口的 Chrome。

用法示例：
    from core.browser import Browser
    b = Browser(9222)               # 连接 localhost:9222 的 Chrome
    print(b.eval("document.title")) # 看
    b.click("text=登录")            # 点（见 selector 语法）
    b.screenshot("out.png")         # 截图
    b.close()
"""
import base64
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
# deps 放在仓库根目录（core/ 的上一级）
sys.path.insert(0, os.path.join(HERE, "..", "deps"))
import websocket  # noqa: E402


def http_json(port, path):
    """读 CDP 的 HTTP 端点（/json/list、/json/version 等）。"""
    last_error = None
    for host in ("127.0.0.1", "[::1]"):
        try:
            with urllib.request.urlopen(f"http://{host}:{port}{path}", timeout=10) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as exc:
            last_error = exc
    raise last_error


def pick_page(port, url_contains=None):
    """从调试端口的页面列表里挑一个页面标签。可加 url_contains 过滤。"""
    targets = http_json(port, "/json/list")
    pages = [t for t in targets if t.get("type") == "page"]
    if url_contains:
        pages = [t for t in pages if url_contains in t.get("url", "")]
    if not pages:
        raise RuntimeError("没有匹配的页面标签")
    return pages[0]


class CDP:
    """最小 CDP 客户端：连上 websocket，发命令、等回包。"""

    def __init__(self, ws_url, timeout=30):
        self.ws = websocket.create_connection(ws_url, timeout=timeout)
        self.next_id = 0

    def call(self, method, params=None, timeout=30):
        self.next_id += 1
        rid = self.next_id
        self.ws.send(json.dumps({"id": rid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            raw = self.ws.recv()
            msg = json.loads(raw)
            if msg.get("id") == rid:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})
        raise TimeoutError(f"CDP 命令超时: {method}")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


class Browser:
    """一个"会看会点"的浏览器遥控器。

    能力（都是通用手艺，与具体网站无关）：
      - eval(js)        看：读页面文字 / 状态
      - click(sel)      点：真实鼠标三段点击（移过去 → 按下 → 松开）
      - type(sel, text) 敲：点击后输入文字
      - screenshot(p)   看：截图（读 DOM 读不到的东西）
      - close_modals()  关弹窗：按选择器关掉挡路的东西
      - 自动"叫醒"窗口（防 visibilityState=hidden 导致点击失效）
    """

    def __init__(self, port, url_contains=None, focus=True):
        page = pick_page(port, url_contains)
        self.client = CDP(page["webSocketDebuggerUrl"])
        if focus:
            # 窗口被别的窗口挡住 / 最小化时，页面进入 hidden 状态，
            # 点击、键盘、甚至有些 JS 都发不进去。这一下把它"叫醒"。
            try:
                self.client.call("Emulation.setFocusEmulationEnabled", {"enabled": True})
            except Exception:
                pass

    # ---- 看 ----
    def eval(self, expr):
        r = self.client.call("Runtime.evaluate", {
            "expression": expr, "returnByValue": True, "awaitPromise": True,
        })
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"])
        return r.get("result", {}).get("value")

    # ---- 点 ----
    def _point(self, expr, scroll=True):
        """把选择器表达式算成一个元素，返回其中心坐标。"""
        wrapped = """
        (() => {
          const e = (%s);
          if (!e) return null;
          %s
          const r = e.getBoundingClientRect();
          return {x: r.left + r.width / 2, y: r.top + r.height / 2,
                  text: (e.innerText || e.textContent || '').trim().slice(0, 80)};
        })()
        """ % (expr, "e.scrollIntoView({block:'center'});" if scroll else "")
        return self.eval(wrapped)

    def click(self, expr, scroll=True):
        p = self._point(expr, scroll=scroll)
        if not p:
            raise RuntimeError("找不到元素: " + expr)
        # 真实鼠标要分三段：先移过去，再按下、松开。少一段，有些按钮不认。
        self.client.call("Input.dispatchMouseEvent", {
            "type": "mouseMoved", "x": p["x"], "y": p["y"],
            "button": "none", "buttons": 0,
        })
        time.sleep(0.08)
        for event in ("mousePressed", "mouseReleased"):
            self.client.call("Input.dispatchMouseEvent", {
                "type": event, "x": p["x"], "y": p["y"],
                "button": "left", "buttons": 1 if event == "mousePressed" else 0,
                "clickCount": 1,
            })
            time.sleep(0.08)
        return p

    def type(self, expr, value):
        self.click(expr)
        # 全选后替换（Ctrl+A），再输入
        for ev in ("keyDown", "keyUp"):
            self.client.call("Input.dispatchKeyEvent", {
                "type": ev, "key": "a", "code": "KeyA",
                "windowsVirtualKeyCode": 65, "modifiers": 2,
            })
        self.client.call("Input.insertText", {"text": str(value)})
        time.sleep(0.2)

    # ---- 截图（读 DOM 读不到时，用眼睛看）----
    def screenshot(self, path):
        r = self.client.call("Page.captureScreenshot", {
            "format": "png", "captureBeyondViewport": False,
        })
        with open(path, "wb") as f:
            f.write(base64.b64decode(r["data"]))
        return path

    # ---- 关弹窗 ----
    def close_modals(self, selector_js="""[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='关闭')"""):
        """关掉挡路的弹窗。默认找一个写着「关闭」的按钮；可传自定义选择器。"""
        n = 0
        for _ in range(5):
            if not self.eval("!!(%s)" % selector_js):
                break
            self.click(selector_js)
            n += 1
            time.sleep(0.5)
        return n

    def close(self):
        self.client.close()
