#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -c 'import sys; sys.exit(sys.version_info < (3,9))' || {
    echo '需要 Python 3.9+ 和 venv。Debian/Ubuntu 请安装 python3 和 python3-venv。' >&2
    exit 1
}
if ! .venv/bin/python -c 'import flask' 2>/dev/null; then
    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
fi
.venv/bin/python engine.py "$@"
umask 077
nohup .venv/bin/python WebShareTool.py </dev/null >webshare.log 2>&1 &
pid=$!
sleep 1
if ! kill -0 "$pid" 2>/dev/null; then
    cat webshare.log >&2
    exit 1
fi
echo "控制页 http://127.0.0.1:8888 （可关闭终端）"
