from pathlib import Path
import secrets,os,zipfile,subprocess,shutil
import sys, ipaddress
address=ipaddress.IPv4Address(sys.argv[1])
os.umask(0o077)
base=Path('/opt/an5-relay')
base.mkdir(exist_ok=True)
base.chmod(0o755)
desktop=base
token=base/'token'
if not token.exists():
    token.write_text(secrets.token_hex(32))
secret=token.read_text()
account=base/'account'
if not account.exists():
    account.write_text('ALBUM_PASSWORD='+secrets.token_urlsafe(18))
(base/'frpc.toml').write_text(f"""serverAddr = "{address}"
serverPort = 7000
auth.token = "{secret}"
transport.tls.enable = true
loginFailExit = false
[[proxies]]
name = "album"
type = "tcp"
localIP = "127.0.0.1"
localPort = 18888
remotePort = 8080
""")
(base/'frps.toml').write_text(f"""bindPort = 7000
auth.token = "{secret}"
transport.tls.force = true
allowPorts = [{{single = 8080}}]
""")
for tool in ('frpc','frps'):
    subprocess.run(['./'+tool,'verify','-c',base/(tool+'.toml')],check=True)
with zipfile.ZipFile(desktop/'AN5Relay.zip','w',zipfile.ZIP_DEFLATED) as package:
    for file in (Path('install.ps1'),base/'frps.toml',Path('frps.exe')):
        package.write(file,file.name)
for file in ['frpc','gateway.py','accounts.py']:
    shutil.copy(file,base/file)
for file in ['an5-gate.service','an5-tunnel.service']:
    shutil.copy(file,Path('/etc/systemd/system')/file)
