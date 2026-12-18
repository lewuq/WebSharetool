#!/bin/sh
set -eu
hold_on_failure() {
    status=$?
    if [ "$status" -ne 0 ] && [ -t 0 ]; then
        printf '\n启动未完成，请查看上方日志。按回车键退出…' >&2
        read -r answer || :
    fi
    exit "$status"
}
trap hold_on_failure EXIT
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
echo "控制页 http://127.0.0.1:8888/，公网访问验证通过后启动程序自动退出。"
.venv/bin/python WebShareTool.py --launch
