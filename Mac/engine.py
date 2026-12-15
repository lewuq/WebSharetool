"""Install a verified cloudflared release without system-wide changes."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
BASE = "https://github.com/cloudflare/cloudflared/releases/download/"


def architecture():
    machine = platform.machine().lower()
    if machine in ("arm64", "aarch64"):
        return "arm64"
    if machine in ("amd64", "x86_64"):
        return "amd64"
    raise SystemExit(f"暂不支持 {machine}")


def executable():
    return ROOT / "bin" / ("cloudflared-" + architecture())


def install(asset, digest, destination):
    if "sha256:" + hashlib.sha256(asset.read_bytes()).hexdigest() != digest:
        raise ValueError("cloudflared SHA-256 校验失败")
    if asset.name.endswith(".tgz"):
        with tarfile.open(asset, "r:gz") as archive:
            member = next(m for m in archive if m.isfile() and Path(m.name).name == "cloudflared")
            candidate = asset.parent / "engine"
            with archive.extractfile(member) as src, candidate.open("wb") as out:
                shutil.copyfileobj(src, out)
    else:
        candidate = asset
    candidate.chmod(0o755)
    os.replace(candidate, destination)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args()
    dst = executable()
    if dst.is_file() and not args.update:
        if not os.access(dst, os.X_OK):
            dst.chmod(0o755)
        return
    system = platform.system().lower()
    suffix = ".tgz" if system == "darwin" else ""
    name = f"cloudflared-{system}-{architecture()}{suffix}"
    with urlopen("https://api.github.com/repos/cloudflare/cloudflared/releases/latest", timeout=15) as response:
        release = json.load(response)
    digest = next(a["digest"] for a in release["assets"] if a["name"] == name)
    dst.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        asset = Path(tmp) / name
        with urlopen(BASE + release["tag_name"] + "/" + name, timeout=60) as src, asset.open("wb") as out:
            shutil.copyfileobj(src, out)
        install(asset, digest, dst)
    print("cloudflared", release["tag_name"])


if __name__ == "__main__":
    main()
