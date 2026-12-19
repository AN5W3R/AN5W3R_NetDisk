import sys,json,subprocess,base64,shutil
from pathlib import Path
root=Path('/opt/an5w3r-share')
config=root/'shares.json'
store=Path('/var/lib/an5w3r-share')
action=sys.argv[1]
def service(command):
    subprocess.run(['systemctl',command,'an5-share'],check=True)

if action=='save':
    values=json.loads(base64.b64decode(sys.argv[2]))
    assert isinstance(values,list) and all(isinstance(name,str) and name[1:3]==':\\' and len(name)>3 for name in values)
    assert len({name.lower() for name in values})==len(values)
    temp=config.with_suffix('.new')
    temp.write_text(json.dumps(values))
    service('stop')
    temp.replace(config)
    for item in store.glob('gallery.db*'):
        item.unlink()
    service('start')
elif action=='clear':
    service('stop')
    shutil.rmtree(store/'cache',ignore_errors=True)
    service('start')
elif action=='status':
    print(base64.b64encode(config.read_bytes()).decode(),flush=True)
    subprocess.run(['systemctl','is-active','apache2','an5-share'])
    subprocess.run(['pgrep','-x','dufs'],stdout=subprocess.DEVNULL).returncode==0 and print('dufs')
elif action in ['start','stop','restart']:
    service(action)
