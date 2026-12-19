import argparse
import hashlib
import ipaddress
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.request
import venv
import zipfile
from pathlib import Path
from core.runtime import binary,cfg,check_platform,home,project,read,settings,system,validate,windows,write

archives={
 'dufs':('sigoden/dufs/releases/download/v0.47.0/dufs-v0.47.0-x86_64-pc-windows-msvc.zip',
         '39a000b70de423b7200f17099fa734cb6e154d8c6ef6a7d4ec9b2961cb66d0f1'),
 'frpc':('fatedier/frp/releases/download/v0.72.1/frp_0.72.1_windows_amd64.zip',
         'a84999c49c57a6a984b294b569b4432529a526d3772e213da21eb8a2802f4e25')}
checks={'dufs':'25d56e3feecf14face7b3216abcfafdf327800177a74b1e47e3e4e06df1483d7',
        'frpc':'ff9b49e525437cd048a449eeb05cceef0e0242048772ce264d96aa71c7049542',
        'frps.exe':'19b609cf22836180c6727e05df3134d358290fe3ca148b7fa1debb747b2038bc'}

def verified(path,digest):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest

def fetch(name):
    dest=binary(name)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if windows:
        path,digest=archives[name]
        archive=home/(name+'.zip')
        if not verified(archive,digest):
            with urllib.request.urlopen('https://github.com/'+path,timeout=90) as response:
                archive.write_bytes(response.read())
        if not verified(archive,digest):
            raise ValueError('Archive verification failed')
        with zipfile.ZipFile(archive) as package:
            dest.write_bytes(package.read(next(item for item in package.namelist() if Path(item).name==dest.name)))
    else:
        source=project/('album' if name=='dufs' else 'relay')/name
        if not verified(source,checks[name]):
            raise ValueError('Binary verification failed')
        shutil.copyfile(source,dest)
        dest.chmod(0o755)

def relay(address,token):
    fetch('frpc')
    token_file=home/'token'
    if token:
        token_file.write_text(token.read_text().strip())
    if not token_file.exists():
        token_file.write_text(secrets.token_hex(32))
    secret=json.dumps(token_file.read_text().strip())
    client=home/'frpc.toml'
    client.write_text(f"""serverAddr = "{address}"
serverPort = {cfg['tunnel_port']}
auth.token = {secret}
transport.tls.enable = true
loginFailExit = false
[[proxies]]
name = "album"
type = "tcp"
localIP = "127.0.0.1"
localPort = {cfg['gateway_port']}
remotePort = {cfg['public_port']}
""")
    subprocess.run([binary('frpc'),'verify','-c',client],check=True)
    server=project/'relay/frps.exe'
    if not verified(server,checks['frps.exe']):
        raise ValueError('Server verification failed')
    with zipfile.ZipFile(home/'AN5Relay.zip','w',zipfile.ZIP_DEFLATED) as package:
        package.write(server,server.name)
        script=(project/'relay/install.ps1').read_text().replace('7000',str(cfg['tunnel_port'])).replace('8080',str(cfg['public_port']))
        package.writestr('install.ps1',script)
        package.writestr('frps.toml',f"""bindPort = {cfg['tunnel_port']}
auth.token = {secret}
transport.tls.force = true
allowPorts = [{{single = {cfg['public_port']}}}]
""")

def main():
    check_platform()
    parser=argparse.ArgumentParser()
    for name in ('check','test','auto-start','no-admin','interactive'):
        parser.add_argument('--'+name,action='store_true')
    parser.add_argument('--share',action='append')
    parser.add_argument('--host')
    parser.add_argument('--allow',action='append')
    parser.add_argument('--port',type=int)
    parser.add_argument('--relay')
    parser.add_argument('--token-file',type=Path)
    args=parser.parse_args()
    print(system,sys.version.split()[0],home)
    if not (10<=sys.version_info.minor<=13 and sys.version_info.major==3):
        sys.exit('Python 3.10–3.13 required')
    if args.check:
        print('Installed:',settings.exists(),'Automatic startup:',cfg['auto_start'])
        return
    if args.interactive or len(sys.argv)==1 and not settings.exists() and sys.stdin.isatty():
        folder=input('共享目录（回车跳过）: ').strip()
        if folder:
            args.share=[folder]
        args.host=input('本机 IPv4 [127.0.0.1]: ').strip() or '127.0.0.1'
        if args.host!='127.0.0.1':
            args.allow=[input('允许的可信网段 CIDR: ').strip()]
        args.port=int(input('端口 [8080]: ') or 8080)
        args.auto_start=input('开机启动 [y/N]: ').lower()=='y'
    if args.host:
        cfg['host']=str(ipaddress.IPv4Address(args.host))
    if cfg['host']=='0.0.0.0':
        sys.exit('Select a specific interface')
    if args.allow:
        cfg['allow']=[str(ipaddress.IPv4Network(net,strict=False)) for net in args.allow]
    if args.port is not None:
        cfg['port']=args.port
    if not 0<cfg['port']<65536:
        sys.exit('Invalid port')
    if not args.test:
        with socket.socket() as sock:
            sock.bind((cfg['host'],cfg['port']))
    os.umask(0o077)
    home.mkdir(parents=True,exist_ok=True)
    if args.no_admin:
        cfg['admin']=False
    if args.auto_start:
        cfg['auto_start']=True
    fetch('dufs')
    python=home/'venv'/('Scripts/python.exe' if windows else 'bin/python')
    if not python.exists():
        venv.create(home/'venv',with_pip=True)
    subprocess.run([python,'-m','pip','install','--disable-pip-version-check','-q','-r',project/'album/requirements.txt'],check=True)
    if args.test:
        for script in ('verify.py','access.py','bench.py'):
            subprocess.run([python,project/'tests'/script],check=True)
        return
    if args.share:
        folders=[]
        for folder in args.share:
            folders.append(validate(folder,folders+read('shortcuts',[])))
        write('folders',folders)
    if args.relay:
        cfg.update(public=True,server=str(ipaddress.IPv4Address(args.relay)))
    if cfg['public']:
        relay(cfg['server'],args.token_file)
    settings.write_text(json.dumps(cfg,indent=2),encoding='utf8')
    url='http://{}:{}/share'.format(cfg['host'],cfg['port'])
    subprocess.run([python,'-c','import qrcode,sys;qrcode.make(sys.argv[1]).save(sys.argv[2])',url,home/'qr.png'],check=True)
    if cfg['auto_start']:
        from core.services import register
        register(python)
    print(url,' | python main.py')

if __name__=='__main__':
    if '--test' in sys.argv and not os.getenv('NETDISK_TEST_RUN'):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable,__file__,'--test'],env=dict(os.environ,NETDISK_HOME=folder,NETDISK_TEST_RUN='1'),check=True)
    else:
        main()
