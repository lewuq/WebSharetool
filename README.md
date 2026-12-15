# WebShareTool

🌐 通过 Cloudflare Tunnel 把本机网页临时分享给同事，对方用浏览器打开链接即可访问。

**[📦 下载 ZIP](https://github.com/lewuq/WebSharetool/archive/refs/heads/main.zip)**　·　[🖥️ 网页操作示意](#生成分享链接)　·　[❓ 常见问题](#常见问题)　·　[🛠️ 更新与技术说明](#更新与技术说明)

## 快速启动

先确认电脑已安装 [Python 3.9 或更高版本](https://www.python.org/downloads/)，并在浏览器里打开要分享的本地网页，例如 `http://localhost:3000`。

下载并解压 ZIP，在能看到 `Windows`、`Mac`、`Linux` 三个文件夹的目录打开终端。**只运行自己系统对应的命令**，首次启动需要联网安装依赖。

### Windows

直接双击 `Windows` 文件夹里的 **Start.bat**，或在 PowerShell 中运行以下命令。

```powershell
.\Windows\Start.bat
```

### macOS

```sh
sh Mac/Start.sh
```

### Linux

```sh
sh Linux/Start.sh
```

启动后会自动打开 **[本机控制页](http://127.0.0.1:8888/)**。如果浏览器没有弹出，请在 90 秒内点击这个链接。

## 生成分享链接

![网页操作示意。左侧填写本地地址和分享时长，右侧在公网验证通过后复制蓝色框中的链接。](docs/web-control.png)

1. **填地址**　粘贴刚才在本机打开的网页地址，保留 `http://` 或 `https://` 和实际端口号。
2. **设时长**　单位为小时。例如输入 `0.5` 分享 30 分钟，输入 `2` 分享两小时。
3. **生成链接**　点击 **立即生成分享链接**，等待出现「公网访问已验证」。此时启动窗口会关闭，已有终端会返回命令提示符。
4. **复制发送**　点击蓝色链接框全选，按 `Ctrl+C`（Mac 用 `⌘C`），把自己的 `trycloudflare.com` 链接发给同事。图中链接仅作示例。

> **仅限公司内部分享。** 拿到公网链接的人都可能访问对应服务。请勿分享敏感内容、管理后台或本机控制页。

## 停止分享

分享期间，请保持本地网页服务运行，并保留至少一个控制页标签。

- **立即断开**　点击 **停止分享**。控制页会保留，可以再次生成链接。
- **退出工具**　关闭最后一个控制页标签。后台收到关闭通知后会等待 5 秒再退出，方便刷新页面。
- **到期停止**　达到设定时长后，公网链接自动失效。

## 常见问题

<details>
<summary>启动时提示找不到 Python、venv 或 Flask</summary>

Windows 安装 Python 时请勾选 **Add Python to PATH**，安装后重新打开终端。Debian 或 Ubuntu 缺少 Python 或 venv 时，可先运行以下命令。

```sh
sudo apt install python3 python3-venv
```

如果安装 Flask 时出现 `ProxyError` 或 `SSLEOFError`，请先检查网络和代理能否访问 PyPI，再重新运行启动命令。

</details>

<details>
<summary>控制页没有打开，或一直生成不了链接</summary>

先确认 [本机控制页](http://127.0.0.1:8888/) 能打开。如果启动时提示端口占用，请检查是否已运行 WebShareTool。

公网验证失败时，启动窗口会显示重试次数和错误信息。超过 90 秒仍未通过，工具会停止本次尝试。查看对应系统文件夹中的 `webshare.log`，排查后在控制页重新生成链接。

| 错误 | 建议 |
| --- | --- |
| 502 | 在本机打开填写的地址，检查服务、端口和 HTTP / HTTPS 协议。 |
| 1033 | 检查控制页是否仍在运行，确认访问的是最新链接。 |
| 429 / 1015 | 暂停重复创建隧道，等待限流解除后再试。 |

</details>

<details>
<summary>为什么控制页还在，分享却停止了？</summary>

检查分享是否已到期、电脑是否休眠或网络是否中断。浏览器冻结后台标签时，控制页可能无法发送心跳。后台连续 120 秒收不到任何控制页的心跳就会退出。重新启动后，请把新链接发给同事。

</details>

## 更新与技术说明

### 更新工具

使用 ZIP 的用户请[重新下载](https://github.com/lewuq/WebSharetool/archive/refs/heads/main.zip)并解压到新目录。使用 Git 克隆的用户可在仓库根目录执行以下命令。

```sh
git pull --ff-only
```

### 更新 macOS 或 Linux 引擎

先关闭所有控制页，等待后台退出。在仓库根目录执行对应命令，更新成功后工具会自动启动。

**macOS**

```sh
sh Mac/Start.sh --update
```

**Linux**

```sh
sh Linux/Start.sh --update
```

这两条命令只更新当前架构的 `cloudflared`。脚本从 Cloudflare 官方发布页下载引擎，核对 SHA-256 后再替换。下载或校验失败时，仍可用原启动命令运行已有引擎。

<details>
<summary>工作原理与验证方式</summary>

Python 和 Flask 在 `127.0.0.1:8888` 提供控制页，`cloudflared` 为本地服务建立临时隧道。macOS 和 Linux 随附 [cloudflared 2026.12.0](https://github.com/cloudflare/cloudflared/releases/tag/2026.12.0) 的 amd64 和 arm64 版本，启动时自动选择对应架构。

工具从本机向公网链接发起 HTTPS GET 请求。间隔 1 秒连续两次收到 2xx 响应后，才会显示链接并结束启动程序。验证仅跟随同源重定向，需要认证或跳转至外部登录页的服务可能无法通过。启动时验证通过不保证后续网络持续可用。

在已安装 Flask 的 Python 环境中，可从仓库根目录运行以下模拟测试。测试不会建立公网连接。

```sh
python3 test_lifecycle.py Windows
python3 test_lifecycle.py Mac
python3 test_lifecycle.py Linux
```

</details>
