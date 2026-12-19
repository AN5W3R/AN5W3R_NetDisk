import os
import sys
import tempfile
import time
import subprocess
import socket
from pathlib import Path
import httpx
from PIL import Image

project=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(project))

def port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0))
        return listener.getsockname()[1]

with tempfile.TemporaryDirectory() as directory:
    folder=Path(directory)/'中文 test'
    folder.mkdir()
    image=folder/'test.png'
    Image.new('RGB',(500,400)).save(image)
    os.environ['NETDISK_HOME']=str(Path(directory)/'state')
    from core.runtime import write,settings
    import install,json
    write('folders',[str(folder)])
    install.fetch('dufs')
    address='http://127.0.0.1:'+str(port())
    settings.write_text(json.dumps({'port':int(address.split(':')[-1]),'interval':1}))
    service=subprocess.Popen([sys.executable,project/'main.py'])
    try:
        with httpx.Client(base_url=address,trust_env=False) as client:
            for attempt in range(80):
                try:
                    data=client.get('/share/api/list?q=test.png').json()
                    if data['items']:
                        break
                except httpx.ConnectError:
                    pass
                time.sleep(.15)
            item=data['items'][0]['id']
            assert client.get('/share/thumb/'+item).status_code==200
            assert client.get('/share/files/'+item).content==image.read_bytes()
            assert client.get('/share/files/'+item,headers={'Range':'bytes=0-3'}).status_code==206
            assert client.post('/admin/api',json={'action':'status'},headers={'X-Album-Admin':'1'}).json()['folders']==[str(folder)]
            assert client.post('/admin/api',json={'action':'status'}).status_code==403
            print('Local album passed')
            client.post('/admin/api',json={'action':'stop','folders':[str(folder)]},headers={'X-Album-Admin':'1'}).raise_for_status()
    finally:
        service.terminate()
        service.wait(timeout=10)
