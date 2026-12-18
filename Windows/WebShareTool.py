import sys
import tempfile
from collections import deque
from pathlib import Path
import math
import re
import subprocess
import threading
import time
import webbrowser
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.error import HTTPError
from http.client import HTTPException

from flask import Flask, jsonify, render_template_string, request
from werkzeug.serving import make_server


def executable():
    return Path(__file__).resolve().with_name("cloudflared.exe")


def launch():
    # The child owns the server. Only the first successful URL releases the launcher.
    background = ({"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32"
                  else {"start_new_session": True})
    log_path = Path(__file__).resolve().with_name("webshare.log")
    # Keep the server's output independent of the terminal after launch.
    with tempfile.TemporaryDirectory() as directory, log_path.open("ab") as log:
        ready = Path(directory, "ready")
        with log_path.open("rb") as reader:
            reader.seek(0, 2)
            child = subprocess.Popen(
                [sys.executable, "-u", "-X", "utf8", str(Path(__file__).resolve()),
                 "--server", str(ready)],
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                **background,
            )
            while True:
                status = child.poll()
                for line in reader:
                    print(line.decode("utf-8", "replace").rstrip(), flush=True)
                if status is not None:
                    print(f"公网验证未完成，后台已退出（{status}）。日志：{log_path}", flush=True)
                    return 1
                if ready.exists():
                    print("公网访问已验证，分享正在后台运行。", flush=True)
                    return 0
                time.sleep(0.2)


def log_failure(message):
    print(time.strftime("[%H:%M:%S] ") + message, file=sys.stderr, flush=True)


ready_file = Path(sys.argv[2]) if len(sys.argv) == 3 and sys.argv[1] == "--server" else None
app = Flask(__name__)
process = None
url = error = ""
started = deadline = 0
tabs = {}
quit_at = time.monotonic() + 90
lock = threading.RLock()


def stop(reason=""):
    global process, url, error
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    if reason:
        log_failure(reason)
    process, url, error = None, "", reason


def monitor():
    global quit_at
    now = time.monotonic()
    for tab, seen in list(tabs.items()):
        if now - seen >= 120:
            del tabs[tab]
    if not tabs and now >= quit_at:
        stop()
        return True
    if process is not None:
        if process.poll() is not None:
            # Drain the final diagnostics before reporting an early exit.
            process.reader.join(timeout=1)
            tail = list(process.diagnostics)
            if any(re.search(r"\b(1015|429)\b", line) for line in tail):
                reason = "Cloudflare 限流（429 / 1015），请稍后重试，避免频繁创建链接"
            else:
                reason = tail[-1][:400] if tail else "未收到错误详情，请检查 webshare.log"
            stop(f"cloudflared 已退出（{process.returncode}） | {reason}")
        elif now >= deadline:
            stop("分享已到期")
        elif not url and now - started >= 90:
            stop("公网验证超时，请检查本地服务和网络后重试")
    return False


class LocalRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        before, after = urlsplit(req.full_url), urlsplit(newurl)
        if (before.scheme, before.netloc) != (after.scheme, after.netloc):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def probe(candidate):
    try:
        req = Request(candidate, headers={"Cache-Control": "no-cache", "Accept": "text/html"})
        with build_opener(LocalRedirects()).open(req, timeout=5) as response:
            response.read(1)
            return "" if 200 <= response.status < 300 else f"HTTP {response.status}"
    except HTTPError as exc:
        with exc:
            detail = f"HTTP {exc.code} {exc.reason}"
            if exc.code == 530:
                try:
                    if b"1033" in exc.read(16384):
                        detail += " / Cloudflare 1033：隧道尚未连接"
                except (OSError, HTTPException):
                    pass
            elif exc.code == 502:
                detail += "：请检查本地服务、端口和协议"
            return detail
    except (OSError, HTTPException, ValueError) as exc:
        return f"{type(exc).__name__}: {exc}"


def verify(child, candidate):
    global url, ready_file
    successes = attempts = 0
    while True:
        with lock:
            if process is not child or child.poll() is not None:
                return
        attempts += 1
        failure = probe(candidate)
        successes = 0 if failure else successes + 1
        with lock:
            if process is not child or child.poll() is not None:
                return
            now = time.monotonic()
            if now >= deadline or now - started >= 90:
                return
            if failure:
                log_failure(f"第 {attempts} 次公网验证失败，准备重试 | {failure}")
            if successes >= 2:
                url = candidate
                if ready_file is not None:
                    try:
                        ready_file.touch()
                    except OSError as exc:
                        log_failure(f"无法通知启动窗口：{exc}")
                    ready_file = None
                return
        time.sleep(1)


def read_stream(child):
    checking = False
    with child.stdout as stream:
        for line in stream:
            detail = re.sub(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com\b",
                            "[临时链接]", line.strip())
            if detail and detail != "[临时链接]" and " INF " not in line and " DBG " not in line:
                child.diagnostics.append(detail)
                log_failure(detail)
            if not checking:
                match = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com\b", line)
                if match:
                    checking = True
                    threading.Thread(target=verify, args=(child, match.group()), daemon=True).start()


@app.get("/")
def index():
    global quit_at
    with lock:
        quit_at = time.monotonic() + 15
    return render_template_string(HTML_TEMPLATE, color="#8FC31F")


def state(status="ok"):
    return jsonify(status=status, running=process is not None, url=url, message=error)


@app.get("/api/status")
def status():
    with lock:
        return state()


@app.post("/api/<action>")
def control(action):
    global started, deadline, process, error, quit_at
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(message="请求格式错误"), 400
    tab = data.get("tab")
    with lock:
        if isinstance(tab, str) and tab:
            if action == "close":
                tabs.pop(tab, None)
                if not tabs:
                    quit_at = time.monotonic() + 5
                return state()
            tabs[tab] = time.monotonic()
            quit_at = tabs[tab] + 120
        if action == "heartbeat":
            return state()
        if action == "stop":
            stop()
            return state("stopped")
        if action != "start":
            return state("error"), 404
        if process is not None:
            return state("error"), 409
        try:
            target = data["target"].strip()
            parsed = urlsplit(target)
            hours = float(data["hours"])
            if (parsed.scheme not in ("http", "https") or not parsed.hostname
                    or parsed.port == 0 or not 0 < hours or not math.isfinite(hours * 3600)):
                raise ValueError
        except (TypeError, AttributeError, KeyError, ValueError, OverflowError):
            error = "请填写有效的 HTTP(S) 地址和正数时长"
            log_failure(error)
            return state("error"), 400
        cmd = [str(executable()), "tunnel", "--no-autoupdate", "--protocol", "http2",
               "--metrics", "127.0.0.1:0", "--url", target]
        try:
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       encoding="utf-8", errors="replace",
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            started = time.monotonic()
            deadline = started + hours * 3600
            error = ""
            process.diagnostics = deque(maxlen=12)
            process.reader = threading.Thread(target=read_stream, args=(process,), daemon=True)
            process.reader.start()
        except (OSError, ValueError, RuntimeError) as exc:
            stop(str(exc))
            return state("error"), 500
        return state("success")


def run():
    import logging
    import signal
    logging.getLogger("werkzeug").setLevel(logging.ERROR)

    def shutdown(*args):
        raise SystemExit

    signal.signal(signal.SIGTERM, shutdown)
    with make_server("127.0.0.1", 8888, app, threaded=True) as server:
        server.timeout = 0.5
        threading.Thread(target=webbrowser.open, args=("http://127.0.0.1:8888",), daemon=True).start()
        try:
            while True:
                server.handle_request()
                with lock:
                    if monitor():
                        break
        finally:
            with lock:
                stop()


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>WebShareTool Web</title>
    <style>
        body { font-family: 'Segoe UI', sans-serif; background-color: #f4f4f4; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
        .card { background: white; width: 480px; padding: 30px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); }
        .header { background: {{ color }}; color: white; padding: 20px; border-radius: 8px 8px 0 0; text-align: center; margin: -30px -30px 20px -30px; }
        .input-group { margin-bottom: 15px; }
        label { display: block; margin-bottom: 5px; color: #666; font-weight: 500; }
        input { width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 6px; box-sizing: border-box; font-size: 14px; }
        button { width: 100%; padding: 12px; border: none; border-radius: 6px; font-size: 16px; font-weight: bold; cursor: pointer; transition: 0.2s; }
        .btn-start { background-color: {{ color }}; color: white; }
        .btn-stop { background-color: #ff4d4f; color: white; display: none; }
        .btn-stop:hover { background-color: #d9363e; }
        .status-box { margin-top: 20px; padding: 10px; background: #f9f9f9; border-radius: 6px; font-size: 13px; color: #555; min-height: 40px; display: flex; align-items: center; }
        .result-box { margin-top: 10px; }
        .url-display { width: 100%; padding: 10px; background: #e6f7ff; border: 1px solid #91d5ff; color: #0050b3; border-radius: 6px; font-weight: bold; text-align: center; cursor: text; display: none;}
        .loader { border: 3px solid #f3f3f3; border-top: 3px solid {{ color }}; border-radius: 50%; width: 16px; height: 16px; animation: spin 1s linear infinite; display: none; margin-right: 10px;}
        @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
    </style>
</head>
<body>
    <div class="card">
        <div class="header"><h2 style="margin:0">WebShareTool</h2></div>
        
        <div class="input-group">
            <label>本地地址 (Local Address)</label>
            <input type="text" id="target" value="http://localhost:3000">
        </div>

        <div class="input-group">
            <label>有效时长 (Hours)</label>
            <input type="number" id="hours" value="24">
        </div>

        <button id="btnStart" class="btn-start" onclick="startTunnel()">🚀 立即生成分享链接</button>
        <button id="btnStop" class="btn-stop" onclick="stopTunnel()">🛑 停止分享</button>

        <div class="result-box">
            <input type="text" id="urlResult" class="url-display" readonly value="" onclick="this.select()">
        </div>

        <div class="status-box">
            <div id="loader" class="loader"></div>
            <span id="statusText">准备就绪。</span>
        </div>
    </div>

    <script>

        const tab = crypto.randomUUID();
        let pending = false;
        let active = true;
        window.addEventListener('pagehide', () => {
            active = false;
            navigator.sendBeacon('/api/close', new Blob([JSON.stringify({tab})],
                {type: 'application/json'}));
        });
        window.addEventListener('pageshow', () => { active = true; sync(); });
        setInterval(() => sync(), 2000);

        async function sync(action = 'heartbeat') {
            if (!active || (pending && action === 'heartbeat')) return;
            const token = pending = {};
            const body = {tab};
            if (action === 'start') {
                body.target = document.getElementById('target').value;
                body.hours = document.getElementById('hours').value;
                toggleButtons(true);
                updateStatus('waiting', '正在建立隧道并验证公网访问...');
            }
            if (action === 'stop') updateStatus('waiting', '正在断开...');
            try {
                const response = await fetch('/api/' + action, {
                    method: 'POST', headers: {'Content-Type':'application/json'},
                    body: JSON.stringify(body), signal: AbortSignal.timeout(15000)
                });
                const data = await response.json();
                if (pending !== token) return;
                const result = document.getElementById('urlResult');
                if (result.value !== data.url) result.value = data.url || '';
                result.style.display = data.url ? 'block' : 'none';
                toggleButtons(data.running);
                if (data.message) updateStatus('error', data.message);
                else if (data.url) updateStatus('running', '✅ 运行中 | 公网访问已验证');
                else if (data.running) updateStatus('waiting', '正在建立隧道并验证公网访问...');
                else updateStatus('ready', '服务已停止');
            } catch(e) {
                if (pending === token) updateStatus('error', '无法确认服务状态，正在重试');
            } finally {
                if (pending === token) pending = false;
            }
        }
        function startTunnel() { sync('start'); }
        function stopTunnel() { sync('stop'); }

        function toggleButtons(isRunning) {
            document.getElementById('btnStart').style.display = isRunning ? 'none' : 'block';
            document.getElementById('btnStop').style.display = isRunning ? 'block' : 'none';
            document.getElementById('target').disabled = isRunning;
            document.getElementById('hours').disabled = isRunning;
        }

        function updateStatus(state, text) {
            document.getElementById('statusText').innerText = text;
            const loader = document.getElementById('loader');
            loader.style.display = state === 'waiting' ? 'block' : 'none';
        }
    </script>
</body>
</html>
"""


if __name__ == "__main__":
    if sys.argv[1:] == ["--launch"]:
        sys.stdout.reconfigure(errors="replace")
        sys.exit(launch())
    run()
