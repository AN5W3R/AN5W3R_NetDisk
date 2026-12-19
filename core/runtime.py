import json
import os
import platform
import re
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

windows = os.name == 'nt'
wsl = not windows and 'microsoft' in platform.release().lower()
system = 'windows' if windows else 'wsl' if wsl else 'linux'
home = Path(os.environ.get('NETDISK_HOME',Path.home()/'.an5-netdisk')).resolve()
project = Path(__file__).resolve().parents[1]
settings = home/'settings.json'
defaults = dict(host='127.0.0.1',port=8080,allow=['127.0.0.1/32'],admin=True,
                gateway_port=18888,tunnel_port=7000,public=False,public_port=8080,preview=1920,
                thumb=320,page=60,cache_gb=5,interval=30,auto_start=False)
cfg = defaults.copy()
if settings.exists():
    cfg.update(json.loads(settings.read_text(encoding='utf8')))

def binary(name):
    return home/'bin'/(name+'.exe' if windows else name)

def mount(value):
    if not isinstance(value,str) or not value.strip():
        raise ValueError('Empty path')
    if re.match(r'^[A-Za-z]:[\\/]',value):
        if wsl:
            value=subprocess.check_output(['wslpath','-u',value],text=True).strip()
        elif not windows:
            raise ValueError('Use the Linux mount path')
    elif windows or not value.startswith('/') or value.startswith('//'):
        raise ValueError('Use a local absolute path')
    path=Path(value)
    if not path.is_absolute() or '..' in path.parts or path.parent==path:
        raise ValueError('Invalid share')
    return path

def validate(value,other=()):
    path=mount(value)
    try:
        if path.resolve(strict=True)!=path:
            raise ValueError('Folder redirected')
        with os.scandir(path) as entries:
            next(entries,None)
        if not windows and not os.access(path,os.X_OK):
            raise PermissionError(str(path))
    except (FileNotFoundError,NotADirectoryError) as error:
        raise ValueError('Folder missing') from error
    for folder in [home,project,*map(mount,other)]:
        if path.is_relative_to(folder) or folder.is_relative_to(path):
            raise ValueError('Overlapping folders')
    return str(path)

def connect():
    home.mkdir(exist_ok=True,parents=True,mode=0o700)
    db=sqlite3.connect(home/'settings.db',timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS config (name TEXT PRIMARY KEY, value TEXT)')
    return db

def read(name,default):
    with closing(connect()) as db:
        row=db.execute('SELECT value FROM config WHERE name=?',(name,)).fetchone()
        return json.loads(row[0]) if row else default

def write(name,value):
    with closing(connect()) as db,db:
        db.execute('INSERT OR REPLACE INTO config VALUES (?,?)',(name,json.dumps(value)))

def roots():
    return {mount(path):0 for path in read('folders',[])+read('shortcuts',[])}

def check_platform():
    if platform.system() not in ('Windows','Linux') or platform.machine().lower() not in ('amd64','x86_64'):
        raise SystemExit('Supported platforms: Windows, Linux, WSL2 x64')
