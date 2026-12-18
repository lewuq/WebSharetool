<h1 align="center"><img src="docs/hero.svg" width="100%" alt="WebShareTool · 把本地网页，分享给远方的同事。支持 Windows、macOS 和 Linux"></h1>

<p align="center">
  你在电脑上跑网页，WebShareTool 通过 Cloudflare Tunnel 生成临时链接。<br>
  <strong>同事点开就能看，无需安装软件，也不用连同一个 Wi-Fi。</strong>
</p>

<p align="center">
  <a href="https://github.com/lewuq/WebSharetool/archive/refs/heads/main.zip"><img src="docs/download.svg" width="212" alt="下载 WebShareTool ZIP"></a>
</p>

<p align="center">
  <a href="#快速启动">🚀 快速启动</a>　 ·　 <a href="#生成分享链接">🖥️ 网页演示</a>　 ·　 <a href="#常见问题">💬 常见问题</a>　 ·　 <a href="#更新与技术说明">🛠️ 更新指南</a>
</p>

## 快速启动

假设你刚改好一个页面，想请同事看一眼。先在自己的浏览器里打开它，比如 `http://localhost:3000`。能看到页面，就可以开始了。

准备好 [Python 3.9+](https://www.python.org/downloads/)，[下载 ZIP](https://github.com/lewuq/WebSharetool/archive/refs/heads/main.zip) 并解压。在能看到三个系统文件夹的目录打开终端，**复制对应系统的命令**。首次启动会联网安装依赖。

**Windows**　直接双击 `Windows` 文件夹里的 `Start.bat`，也可以用 PowerShell。

```powershell
.\Windows\Start.bat
```

**macOS**　Apple Silicon 和 Intel 通用

```sh
sh Mac/Start.sh
```

**Linux**　支持 x86_64 和 ARM64

```sh
sh Linux/Start.sh
```

浏览器会自动打开控制页。如果没有弹出，请在 90 秒内打开 [127.0.0.1:8888](http://127.0.0.1:8888/)。

## 生成分享链接

**想让同事预览半小时？** 把本地网页地址粘贴到第一栏，第二栏填 `0.5`，点击 **立即生成分享链接**。

![左侧设置本地地址和半小时有效期，右侧验证通过后可点击蓝色框复制链接](docs/web-control.png)

看到 **公网访问已验证**，点击蓝色框全选链接，用 `Ctrl + C` 或 `⌘ + C` 复制，发给同事。图中的链接仅作示例。

> [!TIP]
> 验证通过后，启动窗口会关闭，已有终端会返回命令提示符。分享还在继续，记得让本地服务保持运行，并留一个控制页标签。

> [!IMPORTANT]
> **仅限公司内部分享。** 拿到链接的人都可能访问这个服务。请勿分享敏感内容、管理后台或工具自身的控制页。

## 停止分享

| 想做什么 | 怎么操作 |
| --- | --- |
| 结束这次预览 | 点击 **停止分享**，链接立即断开，控制页留着下次用。 |
| 结束分享并退出工具 | 关闭最后一个控制页标签，后台收到通知后等待 5 秒退出。 |
| 让链接自动到期 | 保持服务和控制页开启，到设定时间后链接自动失效。 |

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

启动时请保留终端窗口。三个平台都会在终端显示本次后台启动和隧道错误，并将后台日志追加到同目录的 `webshare.log`。只有公网验证通过后，启动程序才会自动结束。若控制页仍在，可直接在页面重试。若后台已退出，交互式终端会等待按键确认。超过 90 秒仍未通过，工具会停止本次尝试。查看对应系统文件夹中的 `webshare.log`，排查后在控制页重新生成链接。

| 错误 | 建议 |
| --- | --- |
| 502 | 在本机打开填写的地址，检查服务、端口和 HTTP / HTTPS 协议。 |
| 1033 | 检查控制页是否仍在运行，确认访问的是最新链接。 |
| 429 / 1015 | 暂停重复创建隧道，等待限流解除后再试。 |

</details>

<details>
<summary>为什么会被限流（HTTP 429 / Cloudflare 1015）？</summary>

如果 `webshare.log` 在创建临时隧道时出现 `Error unmarshaling QuickTunnel response: error code: 1015`，说明 **Cloudflare 暂时限制了创建请求**。单凭“cloudflared 已退出（1）”无法判断是否限流。

每次重新生成链接，工具都会向 Cloudflare 申请一个新的临时隧道。短时间内反复停止、重新生成，或断线后频繁重试，都可能触发限流。本地控制页的心跳和公网链接验证不会申请新隧道。

即使你只点了一次，也可能遇到限流。公司网络或代理节点可能让多人共用一个公网出口 IP。如果这条限流规则按 IP 计数，多人的请求就可能累计。仅凭 1015 无法确认具体计数规则或触发阈值。

**先暂停重试。** 如果响应中有 `Retry-After`，请按提示等待。否则稍后再试，避免连续点击。已有链接仍能访问时，直接复用即可。详见 [Cloudflare 官方限流说明](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/error-1015/)。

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
