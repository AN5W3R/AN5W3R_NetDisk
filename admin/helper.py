import base64
import json
import re
import subprocess
import sys
from pathlib import Path

album = Path('/opt/an5w3r-share')
accounts = '/opt/an5-relay/accounts.py'
manage = str(album/'manage.py')

def encoded(value):
    return base64.b64encode(json.dumps(value).encode()).decode()

def run(script, *args, payload=''):
    return subprocess.check_output(['/usr/bin/python3','-I',script,*args],input=payload,text=True,timeout=70)

def main():
    request=json.loads(sys.stdin.buffer.read(65536))
    action=request['action']
    folders=json.loads((album/'shares.json').read_text())
    if action=='status':
        records=json.loads(base64.b64decode(run(accounts,'list')))
        result=subprocess.run(['systemctl','is-active','apache2','an5-share','an5-gate','an5-tunnel'],capture_output=True,text=True)
        print(json.dumps(dict(folders=folders,users=records,states=result.stdout.splitlines())))
        return
    if action in ('start','restart','stop','clear'):
        run(manage,action)
        return
    if request['folders']!=folders:
        raise ValueError()
    if action in ('add','edit','delete'):
        data=request['account']
        if not all(isinstance(data[field],str) for field in ('old','name','password')):
            raise ValueError()
        if set(data['grants'])!=set(folders):
            raise ValueError()
        run(accounts,action,payload=encoded(data))
        return
    if action in ('append','remove','replace'):
        if action!='remove':
            name=request['folder'].rstrip('\\')
            if not re.fullmatch(r'[A-Za-z]:\\[^:/\x00-\x1f]+',name):
                raise ValueError()
            parts=name[3:].split('\\')
            if any(not part or part.endswith((' ','.')) for part in parts):
                raise ValueError()
            path=Path('/mnt',name[0].lower(),*parts)
            if not path.is_dir() or path.resolve()!=path:
                raise ValueError()
        if action=='append':
            folders.append(name)
        elif action=='remove':
            folders.remove(request['previous'])
        else:
            folders[folders.index(request['previous'])]=name
        if len(set(folder.casefold() for folder in folders))!=len(folders):
            raise ValueError()
        run(manage,'save',encoded(folders))
        return
    raise ValueError()

if __name__=='__main__':
    main()
