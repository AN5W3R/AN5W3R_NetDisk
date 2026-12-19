import io, tempfile, time, subprocess, httpx, os
from pathlib import Path
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
client=httpx.Client(base_url='http://127.0.0.1/share/',trust_env=False)
def listing(**params):
    return client.get('api/list',params=params).raise_for_status().json()
def restart():
    subprocess.run(['wsl.exe','-d','Ubuntu-22.04','-u','root','--','systemctl','restart','an5-share'],check=True)
    time.sleep(2)
assert client.get('/').status_code==200
assert client.get('vue.js').status_code==200
root=listing()['items'][0]['id']
with tempfile.TemporaryDirectory(dir='/mnt/e/share',prefix='AN5-test-') as directory:
    folder=Path(directory)
    album=folder/'照片 123'
    album.mkdir()
    photo=album/'测试 #1.jpg'
    Image.new('RGB',(2500,1400),'teal').save(photo)
    win=subprocess.check_output(['wslpath','-w',directory],text=True).strip()
    subprocess.run(['powershell.exe','-NoProfile','-Command',f'$link=(New-Object -ComObject WScript.Shell).CreateShortcut("{win}\\test.lnk");$link.TargetPath="{win}\\照片 123";$link.Save()'],check=True)
    restart()
    entry=listing(parent=root,q=folder.name)['items'][0]
    rows=listing(parent=entry['id'])['items']
    rows.sort(key=lambda row:row['kind'])
    item=listing(parent=rows[0]['id'])['items'][0]['id']
    for page in ['thumb','preview','files']:
        result=client.get(page+'/'+item)
        print(page,result.status_code,len(result.content),Image.open(io.BytesIO(result.content)).size)
    assert result.content==photo.read_bytes()
    assert client.get('files/'+item,headers={'Range':'bytes=0-9'}).status_code==206
    assert client.post('files/'+item).status_code==405
    with ThreadPoolExecutor(5) as pool:
        print(list(pool.map(lambda index:client.get('thumb/'+item).status_code,range(5))))
    assert rows[1]['target']==rows[0]['id']
restart()
assert client.get('files/'+item).status_code==404
