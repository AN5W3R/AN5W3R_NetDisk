import os
import subprocess
from pathlib import Path
from core.runtime import home,project,windows,wsl

unit=Path.home()/'.config/systemd/user/an5-netdisk.service'

def run(*args):
    subprocess.run(args,check=True)

def startup(remove=False):
    folder=Path(subprocess.check_output(['wslpath','-u',subprocess.check_output(
        ['powershell.exe','-NoProfile','-Command','[Environment]::GetFolderPath("Startup")'],text=True).strip()],text=True).strip())
    launcher=folder/'AN5NetDisk.cmd'
    if remove:
        launcher.unlink(missing_ok=True)
    else:
        launcher.write_text('@start "" /min wsl.exe -d "'+os.environ['WSL_DISTRO_NAME']+'" --exec /bin/sleep infinity\r\n')

def register(python):
    if windows:
        run(python,project/'windows/service.py','install',str(home))
        return
    unit.parent.mkdir(parents=True,exist_ok=True)
    unit.write_text(f"""[Unit]
Description=AN5W3R NetDisk
After=network.target
[Service]
Environment="NETDISK_HOME={home}"
WorkingDirectory={project}
ExecStart="{python}" "{project}/main.py"
Restart=on-failure
RestartSec=10
[Install]
WantedBy=default.target
""")
    run('systemctl','--user','daemon-reload')
    if wsl:
        startup()
    else:
        run('loginctl','enable-linger',str(os.getuid()))
    run('systemctl','--user','enable','--now',unit.name)

def remove():
    if windows:
        run(home/'venv/Scripts/python.exe',project/'windows/service.py','remove',str(home))
    elif unit.exists():
        run('systemctl','--user','disable','--now',unit.name)
        unit.unlink()
        run('systemctl','--user','daemon-reload')
        if wsl:
            startup(True)
