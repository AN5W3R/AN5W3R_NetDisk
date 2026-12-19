import base64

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



def digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=3, maxmem=67108864).hex()

def protect(password):
    salt = secrets.token_hex(16)
    return [salt, digest(password, salt)]

def verify(users, name, password):
    salt, expected = users.get(name, ['00'*16, ''])[:2]
    return hmac.compare_digest(expected, digest(password, salt))

def is_admin(entry):
    return len(entry)>3 and entry[3] is True

def change(users, action, old, name, password, grants=None, admin=False):
    if not isinstance(admin,bool):
        raise ValueError('admin')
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
    users[name] = entry[:2]+[grants,admin]
