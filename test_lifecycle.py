import io
import sys
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, sys.argv[1])
import WebShareTool as app

client = app.app.test_client()
assert client.get('/').status_code == 200


def post(action, tab="a", hours=1):
    return client.post('/api/' + action, json=dict(tab=tab, hours=hours, target="http://localhost:3000"))


with patch.object(app, "executable", return_value="cloudflared"), patch.object(app.subprocess, "Popen") as launch, patch.object(app.time, "monotonic") as now:
    now.return_value = 100
    child = launch.return_value
    child.poll.return_value = None
    child.stdout = io.StringIO("https://example.trycloudflare.com\n" + " INF logs\n" * 50000)
    assert post("start", hours=-1).status_code == 400
    checks = ["HTTP 530", "", "HTTP 502", "", ""]
    def check(candidate):
        assert not app.url
        return checks.pop(0)

    with patch.object(app, "probe", side_effect=check), patch.object(app.time, "sleep"):
        assert post("start").json["running"]
        for name in ("read_stream", "verify"):
            for thread in app.threading.enumerate():
                if name in thread.name:
                    thread.join(2)
        assert not checks
    assert post("start").status_code == 409
    assert launch.call_count == 1
    for thread in app.threading.enumerate():
        if "read_stream" in thread.name:
            thread.join(2)
    assert child.stdout.closed and post("heartbeat").json["url"]
    post("heartbeat", "b")
    post("close")
    now.return_value += 6
    assert not app.monitor()
    post("close", "b")
    now.return_value += 4
    assert not app.monitor()
    post("heartbeat", "c")
    now.return_value += 2
    assert not app.monitor()
    assert not post("stop", "c").json["running"]
    child.terminate.assert_called_once()
    for msg, expected in (("Error unmarshaling QuickTunnel response: error code: 1015", "限流"),
                          ("failed to connect: connection refused", "connection refused")):
        child.stdout = io.StringIO(msg + "\n")
        child.returncode = 1
        assert post("start", "c").json["running"]
        child.poll.return_value = 1
        assert not app.monitor()
        assert expected in post("heartbeat", "c").json["message"]
        child.poll.return_value = None
    for reason in ("expiry", "timeout", "exit", "close", "lost"):
        child.stdout = io.StringIO("")
        post("start", "c", 0.001 if reason == "expiry" else 1)
        if reason == "exit":
            child.poll.return_value = 1
        if reason == "close":
            post("close", "c")
        now.return_value += {"timeout": 91, "lost": 121}.get(reason, 6)
        assert app.monitor() == (reason in ("lost", "close"))
        assert app.process is None and not app.url
        child.poll.return_value = None
print(sys.argv[1], "OK")
