# AN5W3R NetDisk 2.0

一套 Python 源码，目标为 Windows x64、Linux x64 和 WSL2。现网 1.x 继续独立运行。开发和测试在单独的目录及端口完成。旧版 Apache、systemd、sudoers 配置与部署脚本仅作历史参考，请勿与 2.0 混装。

## 快速开始

推荐 Python 3.10–3.12 x64，需 pip、venv、首次联网。Ubuntu 先执行 `sudo apt install python3-venv`。Linux 下将下列 python 换成 python3。Windows 需完整 Python，并启用 pip。进入仓库根目录，运行：

```text
python install.py --check
python install.py --test
python install.py
python main.py
```

测试使用临时目录、临时虚拟环境和回环端口，覆盖 9000 项、预览、下载、只读访问和公网授权。不连接现网 FRP。默认安装只在本机 127.0.0.1:8080 提供 /share 和 /admin。现网并行测试建议用 28080。启动前确认端口可用。运行时须保留源码。

| 环境 | 示例 |
|---|---|
| Windows | `python install.py --share "E:\share" --port 28080` |
| Linux | `python3 install.py --share /data/photos --port 28080` |
| WSL2 | `python3 install.py --share 'E:\share' --port 28080` |

可重复指定 --share，多次传入形成新的目录清单。WSL 调用 wslpath，Linux 使用实际挂载路径。禁止根目录、重叠目录和与程序或状态目录重叠的路径。已保存的离线目录会保留。快捷方式、符号链接的目标需要位于共享范围内。

## 网络与管理

直接绑定指定网卡。例如 `python install.py --host 192.168.1.5 --allow 192.168.1.0/24 --port 8080`。热点对应 192.168.137.1 和 192.168.137.0/24。地址须实际存在于运行环境。WSL 若未镜像热点网卡，可使用本地监听和 Windows 端口转发。转发时来源可能变为回环地址，务必在 Windows 防火墙限制可信来源。2.0 不修改现网转发规则。

管理器和相册在局域网免密码。允许访问的所有人能管理用户、修改共享路径、下载原件。仅在完全可信的网络启用，使用 --no-admin 可禁用控制台。不要映射 8080 到公网。Windows 桌面工具可运行 `powershell.exe -STA -File .\windows\manager.ps1 -Setup`。默认读取当前用户的设置，可传 -Server 指定地址，账号权限跳转本地 Web 管理。WSL 的 Windows 管理器需指定 -Server 及 Windows 可读的 -StateDir 才能显示对应二维码。

## 配置与功能

默认数据存放于用户目录 .an5-netdisk，需迁移时通过 NETDISK_HOME 指定绝对路径。请使用独立私有目录，避免放进网盘或 Git。安装后生成 settings.json，修改需重启。settings.db 保存共享列表、账号和权限，gallery.db 保存索引，cache 保存派生预览，qr.png 为相册入口。

| 参数 | 默认值与用途 |
|---|---|
| host、port、allow | 回环地址、8080、可信网段列表 |
| thumb、preview、page | 320、1920、60，每页按目录分页 |
| cache_gb、interval | 缓存约 5 GiB，每轮扫描后等待 30 秒 |
| admin、public、auto_start | 本地管理开，公网及自启关 |
| gateway_port、tunnel_port、public_port | 本地认证 18888、FRP 控制 7000、云端相册 8080 |

相册支持网格、列表、瀑布流、滑动预览、EXIF、下载原件及断点续传。RAW 优先读取内嵌图，缺失时交给 rawpy。仅预览用户仍能截图。Windows Dufs 和可选 frpc 从 GitHub 下载并核对 SHA-256，Linux 使用仓库内已核验的 x64 程序。

## 可选公网

先准备独立测试云端。现网端口和密钥不要直接复用。首次安装用 `python install.py --relay 192.0.2.1`，将示例换成云 IPv4。已有 FRP 服务可用 --token-file 指定本机私有令牌文件，双方端口必须一致。防止覆盖现网代理。设置与密钥须单独备份。

安装生成含密钥的 AN5Relay.zip。新云端 Windows Server 解压后以管理员 PowerShell 运行 install.ps1。限制安全组 7000 仅允许家庭出口地址，8080 仅允许测试来源。启动本机 main.py 后在 /admin 添加用户名、6–128 位密码和每个目录的权限，默认隐藏。公网认证后才可浏览。管理接口不经公网转发。FRP 隧道之外的公网 HTTP 仍为明文，长期使用前配置 HTTPS。未启用公网时用户面板隐藏，无需账号或 FRP。

## 启动与卸载

- 默认前台运行。停止当前实例后加 --auto-start 安装后台服务。Windows 用管理员 PowerShell，服务名 AN5NetDisk，LocalService 需要对程序和 Python 有读取执行权限、对专用状态目录有写权限、对原片有读取权限。请使用所有用户可访问的 Python，避免授权访问整个个人目录。
- Linux 使用 systemd 用户服务 an5-netdisk 和 loginctl enable-linger。WSL 需启用 systemd 和 Windows 互操作，登录后由启动项保持 WSL 运行。不要以 root 运行安装器。
- 停止前台程序后执行 `python uninstall.py`，自动启动版使用原安装身份。保留照片、配置、账号、索引及密钥。云端服务、网络规则、手动创建的桌面快捷方式单独管理。
- 回滚时停止新版，保留现有服务及 Git 标签 pre-refactor。旧版用户与配置不会自动导入，请重新指定路径并配置账号。当前验证环境为 WSL2，Windows 原生和独立 Linux 的系统服务、重启及真实局域网仍需实机验收。
