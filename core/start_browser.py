#!/usr/bin/env python3
"""通用：启动一个或多个带调试端口的 Chrome 实例。

每个实例一个独立 profile、独立端口，互不顶号、登录态各自保存。
适合「一个 agent 同时维护多个账号 / 多个任务」的场景。

用法：
    python start_browser.py 9222 mytask          # 起一个，profile 放 profiles/mytask
    python start_browser.py 9222 a 9223 b        # 起两个

环境变量（可选）：
    CHROME_BIN    Chrome 可执行文件路径（找不到时手动指定）
    PROFILE_ROOT  profile 根目录（默认本仓库 profiles/）
    START_URL     启动后打开的网址（默认 about:blank）
"""
import glob
import os
import subprocess
import sys


def find_chrome():
    env = os.environ.get("CHROME_BIN")
    if env and os.path.exists(env):
        return env
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe"),
        "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    hits = glob.glob(r"C:\Program Files\Google\Chrome*\Application\chrome.exe")
    if hits:
        return hits[0]
    raise SystemExit("找不到 Chrome。用环境变量 CHROME_BIN 指定 chrome 可执行文件路径。")


def main():
    args = sys.argv[1:]
    if not args or len(args) % 2 != 0:
        print("用法: python start_browser.py <端口> <profile名> [<端口> <profile名> ...]")
        return 1
    chrome = find_chrome()
    root = os.environ.get("PROFILE_ROOT") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "profiles")
    os.makedirs(root, exist_ok=True)
    url = os.environ.get("START_URL") or "about:blank"

    for i in range(0, len(args), 2):
        port, name = args[i], args[i + 1]
        profile = os.path.join(root, name)
        os.makedirs(profile, exist_ok=True)
        cmd = [chrome, "--remote-debugging-port=%s" % port,
               "--user-data-dir=" + profile, "--no-first-run",
               "--no-default-browser-check", url]
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0)
        else:
            kwargs["start_new_session"] = True
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)
        print("已启动 端口 %s -> profile %s" % (port, profile))
    print("首次使用请在窗口里手动登录（验证码本人点），登录态会保存。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
