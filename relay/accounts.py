import base64
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

store = Path(__file__).with_name('account')

def digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=3, maxmem=67108864).hex()

def protect(password):
    salt = secrets.token_hex(16)
    return [salt, digest(password, salt)]

def verify(users, name, password):
    salt, expected = users.get(name, ['00'*16, ''])[:2]
    return hmac.compare_digest(expected, digest(password, salt))

def write(data):
    with tempfile.NamedTemporaryFile(dir=store.parent, delete=False) as temp:
        temp.write(data)
    os.replace(temp.name, store)

def change(users, action, old, name, password, grants=None):
    if action != 'add' and old not in users:
        raise ValueError('missing')
    if action == 'delete':
        if len(users) == 1:
            raise ValueError('last')
        del users[old]
        return
    if action not in ('edit','add') or not re.fullmatch(r'[\w.-]{1,40}', name):
        raise ValueError('name')
    if name in users and (action == 'add' or name != old):
        raise ValueError('duplicate')
    if password or action == 'add':
        if not 6 <= len(password) <= 128 or not password.strip():
            raise ValueError('length')
        entry = protect(password)
    else:
        entry = users[old]
    if action == 'edit':
        del users[old]
    if not isinstance(grants,dict) or any(level not in (0,1,2) for level in grants.values()):
        raise ValueError('permissions')
    users[name] = entry[:2]+[grants]

def main():
    action = sys.argv[1]
    with open(__file__, 'rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        before = store.read_bytes()
        label, value = before.decode().strip().split('=',1)
        if label == 'ALBUM_PASSWORD':
            users = {'album':protect(value)}
        else:
            users = json.loads(base64.b64decode(value))
        if action == 'list':
            records=[dict(name=name,grants=entry[2] if len(entry)>2 else None) for name,entry in sorted(users.items())]
            print(base64.b64encode(json.dumps(records).encode()).decode())
            return
        if action == 'migrate':
            folders=json.loads(Path('/opt/an5w3r-share/shares.json').read_text())
            for entry in users.values():
                if len(entry)==2:
                    entry.append(dict.fromkeys(folders,2))
        else:
            data = json.loads(base64.b64decode(sys.stdin.readline().strip()))
            change(users, action, **data)
        write(b'ALBUM_USERS='+base64.b64encode(json.dumps(users).encode())+b'\n')
        if action != 'migrate':
            command = ['systemctl','try-restart','an5-gate','an5-tunnel']
            if subprocess.call(command):
                write(before)
                subprocess.call(command)
                sys.exit(1)

if __name__ == '__main__':
    main()
