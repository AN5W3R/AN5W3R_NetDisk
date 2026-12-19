# AN5W3R NewDisk · 拾光相册

这是 Windows 热点 + WSL Ubuntu 相册的部署副本。当前电脑已部署，无需重新安装。修改 E 盘副本不会自动更新运行中的服务。归档不含照片、真实账号、隧道密钥、数据库、缓存或 Python 虚拟环境。

## 功能与入口

**纯局域网部署只需完成第 1～3 步。** 热点访客免登录，可浏览并下载全部共享目录的文件。公网部署完成后才使用账号、密码、用户管理和按目录授权，这些权限只对公网入口生效。

| 入口 | 功能 |
|---|---|
| http://192.168.137.1:8080/share | 热点免登录，浏览、搜索、下载原件 |
| http://192.168.137.1:8080/admin | 完整部署后可在热点内免密码管理服务、目录和公网账号 |
| Windows 桌面 AN5W3R 相册管理 | 本地管理目录、二维码和缓存，公网部署后可管理用户权限 |
| http://云服务器IP:8080/share | 可选的独立登录入口，按用户授权 |

相册提供网格、列表、瀑布流、全屏滑动和原图下载。SQLite 每页查询 60 项，约每 30 秒重新扫描。预览缓存约 5 GiB。支持常用图片、浏览器可播放的视频、PDF 和 LibRaw 支持的 RAW，已在当前机器测试 D780、D7200 的 NEF。RAW 优先读取内嵌图，预览颜色与专业软件显影可能有差异。Windows 文件夹快捷方式仅允许跳转到已授权的本地目录。

**访问边界**　启用免密码管理后台后，所有热点访客均可管理目录和公网账号。只向可信设备提供热点密码。仅预览仍允许保存预览图。公网 HTTP 会明文传输密码、会话和照片，FRP 加密只覆盖隧道。仅建议在限制来源的测试环境使用，长期对外服务应先配置 HTTPS。不要将 Apache、管理页或后端端口直接开放到公网。

## 项目目录

| 源码目录 | 主要文件 | 部署位置 |
|---|---|---|
| album/ | gallery.py、rawview.py、index.html、manage.py、Dufs 0.47.0、Vue 3.5.13、依赖和安装脚本 | /opt/an5w3r-share |
| admin/ | console.html、localadmin.py、受限管理助手、Apache 和 sudoers 配置 | /opt/an5-admin |
| windows/ | manager.ps1、qr.png | %LOCALAPPDATA%\AN5Share |
| relay/ | gateway.py、accounts.py、FRP 0.72.1、setup.py、云端 install.ps1 | 本地 /opt/an5-relay，云端 C:\Program Files\AN5Relay |
| tests/ | bench.py 模拟 9000 项，verify.py 集成测试 | 仅测试环境使用 |

运行时目录清单在 /opt/an5w3r-share/shares.json，索引和缩略图在 /var/lib/an5w3r-share/。Apache 配置在 /etc/apache2/conf-available/an5-*.conf，服务在 /etc/systemd/system/an5-*.service。原件留在 Windows 共享目录。当前默认 E:\share 对应 /mnt/e/share。归档只含默认目录示例。

## 新机部署

### 1. 准备环境

使用 x64 Windows、WSL2 Ubuntu 22.04、Python 3.10、Windows PowerShell 5.1。需要管理员权限和 Ubuntu sudo 权限。随附 x86-64 程序，首次安装仍需联网下载 apt 和 pip 依赖。桌面管理器使用发行版名 Ubuntu-22.04。用 PowerShell 检查或按需安装。

```powershell
wsl --list --verbose
wsl --install -d Ubuntu-22.04
```

已安装时跳过第二条。完成 Ubuntu 初始化，确认 /etc/wsl.conf 的 [boot] 下有 systemd=true。若修改过，请保存其他 WSL 工作后执行 wsl --shutdown 并重开 Ubuntu。创建 E:\share 或修改 album/shares.json。每个共享路径是一个 JSON 字符串，反斜杠写两次。避免重叠目录。

### 2. 安装相册和 Apache

以下命令在 Ubuntu 执行。先检查端口 80 未被其他网站占用。使用现有 Apache 时先备份配置。

```bash
cd /mnt/e/WorkSpace/AN5W3R_NewDisk
sha256sum -c SHA256SUMS
sudo apt-get update
sudo apt-get install -y apache2 curl python3-venv libraw20 sudo
sudo systemctl enable --now apache2
(cd album && sudo bash deploy.sh)
curl --noproxy '*' -fsS http://127.0.0.1/share/api/list
```

校验适用于未修改的副本。首次安装复制 shares.json，再次部署保留运行目录清单。Apache 代理 /share 到本机 18766，Dufs 使用回环 18765 及 18768 起的端口。Windows 本机先访问 http://127.0.0.1/share 确认可用。

### 3. 配置路由器局域网或 Windows 热点

手机和电脑连同一路由器即可，电脑可以接网线，无需开启热点。两种入口可单独配置，也可同时使用。无需重装相册或修改云端 FRP。

| 入口 | Windows 监听地址示例 | 相册 | 管理后台（安装第 6 步后） |
|---|---|---|---|
| 路由器 | 192.168.1.5 | http://192.168.1.5:8080/share | http://192.168.1.5:8080/admin |
| 移动热点 | 192.168.137.1 | http://192.168.137.1:8080/share | http://192.168.137.1:8080/admin |

**两种入口均免登录。** 允许连接的设备能下载全部共享文件，启用后台后还能修改目录和公网账号。仅在可信网络使用。不要在路由器上设置公网端口映射，也不要监听 0.0.0.0。

在管理员 PowerShell 中检查网卡和已有规则。使用热点时先开启热点。

```powershell
Get-NetIPAddress -AddressFamily IPv4 | Select-Object InterfaceAlias,IPAddress,PrefixLength
netsh interface portproxy show all
Start-Service iphlpsvc
```

**可调参数**

- `$listenIP` 填电脑对应网卡的 IPv4，不填路由器网关。建议在路由器 DHCP 设置里为电脑保留固定地址。
- `$listenPort` 默认 8080，可改为空闲 TCP 端口。不同本地地址可复用同一端口。
- `connectaddress=127.0.0.1` 和 `connectport=80` 对应本机 Apache。仅改外部访问端口时保留这两项。
- 防火墙如需放行，限定本地地址、TCP 端口和可信来源。前缀长度为 24 时，上表示例对应 192.168.1.0/24 和 192.168.137.0/24。可进一步限定到指定设备 IP。

仅在该地址与端口尚无转发规则时执行。双开时分别设置两次，已有的热点规则可保留。

```powershell
$listenIP = '192.168.1.5'
$listenPort = 8080
netsh interface portproxy add v4tov4 listenaddress=$listenIP listenport=$listenPort connectaddress=127.0.0.1 connectport=80
netsh interface portproxy show all
```

用手机打开对应的相册地址验证。若电脑可访问而手机不行，检查防火墙、访客 Wi-Fi 和客户端隔离。桌面管理器的打开网页按钮及提示文字使用 `windows/manager.ps1` 中的固定地址，二维码为 `windows/qr.png`。切换默认入口后同步修改脚本、重新生成二维码并更新 `%LOCALAPPDATA%\AN5Share` 中的副本。

**撤销或换地址**　将变量设为旧地址和旧端口，仅删除对应规则。需要换地址时再用新值执行添加命令。

```powershell
netsh interface portproxy delete v4tov4 listenaddress=$listenIP listenport=$listenPort
```

## 可选公网部署

### 4. 安装公网登录和隧道组件

以下步骤仅供需要公网访问的用户执行。将示例地址 `192.0.2.1` 换成云服务器实际 IPv4。先在 Ubuntu 初始化账号和隧道配置，暂不启动公网入口。

```bash
cd /mnt/e/WorkSpace/AN5W3R_NewDisk/relay
sudo chmod +x frpc frps
sudo python3 setup.py 192.0.2.1
sudo python3 /opt/an5-relay/accounts.py migrate
sudo systemctl daemon-reload
```

### 5. 安装云端代理

1. 将 /opt/an5-relay/AN5Relay.zip 安全复制到 Windows Server 2025 桌面。包中含隧道密钥，禁止放入共享目录。可在 Ubuntu 中执行下列命令复制到本地 Windows 桌面。
```bash
sudo cp /opt/an5-relay/AN5Relay.zip "$(wslpath "$(powershell.exe -NoProfile -Command '[Environment]::GetFolderPath("Desktop")' | tr -d '\r')")/"
```

2. 云端确认 7000 和 8080 端口空闲。腾讯云安全组 TCP 7000 限家庭出口 IP，TCP 8080 限测试设备出口 IP。云端管理员 PowerShell 执行以下命令。

```powershell
Expand-Archive "$HOME\Desktop\AN5Relay.zip" -DestinationPath "$HOME\Desktop\AN5Relay"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$HOME\Desktop\AN5Relay\install.ps1"
```

### 6. 安装本地管理工具

当前 Web 后台读取服务状态时会调用 `relay/accounts.py`，请先完成第 4 步。管理工具留在本地，云服务器只转发相册登录入口。

```bash
cd /mnt/e/WorkSpace/AN5W3R_NewDisk/admin
sudo bash install.sh
```

后台通过 Apache 的 /admin 访问，服务仅监听 127.0.0.1:18891。安装脚本创建 an5admin 和专用 sudo 规则。Windows PowerShell 执行以下步骤。

```powershell
$dest = Join-Path $env:LOCALAPPDATA AN5Share
New-Item -ItemType Directory -Force -Path $dest
Copy-Item E:\WorkSpace\AN5W3R_NewDisk\windows\* $dest
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "$dest\manager.ps1" -Setup
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "$dest\manager.ps1" -Test
```

桌面快捷方式打开管理器，启动文件夹快捷方式保持 Ubuntu 运行。二维码预设为 192.168.137.1:8080/share，地址变化后需重新生成。

### 7. 启用并验证公网入口

云端安装脚本注册 AN5Relay 计划任务及防火墙规则。先保持云端 8080 入站关闭，在 Ubuntu 执行以下命令。

```bash
sudo systemctl enable --now an5-gate an5-tunnel
sudo journalctl -u an5-tunnel -n 15 --no-pager
```

### 8. 配置公网账号与目录权限

公网服务启动后，打开桌面管理器或热点内的 `/admin`，选中默认用户 `album`，设置 6～128 位独立密码。按共享目录选择「隐藏」「仅预览图片」或「预览和下载」。新增用户默认隐藏全部目录。保存后公网用户需重新登录，热点仍免登录且可下载全部共享内容。

确认授权后再向测试设备放行云端 8080。公网链路为云端 8080 → FRP → 本地登录服务 18888 → 相册 18766。验证未登录的 /share/api/list 返回 401，/admin 返回 404。不要把隧道直接指向 Apache。

## 维护与迁移

- 服务状态可用 systemctl status an5-share an5-admin an5-gate an5-tunnel 检查。运行 sudo apache2ctl configtest 检查代理配置。
- 更新照片后等待扫描并刷新。tests/verify.py 会写入临时测试照片并重启服务，仅在独立测试环境运行。tests/bench.py 以临时硬链接测试分页，不代表真实磁盘速度。
- 换机前另行加密备份原片、运行中的 shares.json、/opt/an5-relay/account 和 token。保留权限并在新机生成 FRP 配置前恢复。索引、缓存和虚拟环境可重建。
- 停止公网可执行 sudo systemctl disable --now an5-tunnel an5-gate，并关闭云端入站规则和计划任务。彻底停用时还需停用 an5-admin 和 Apache 的 an5-admin 配置。album/uninstall.sh 仅卸载相册核心，删除索引和缓存，保留 Windows 原片。
