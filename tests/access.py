import asyncio
import os
import sys
import tempfile
from pathlib import Path

import httpx
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

async def check(directory):
    os.environ['NETDISK_HOME']=str(directory/'state')
    from core.runtime import write,validate
    folder=directory/'photos'
    folder.mkdir()
    path=validate(str(folder))
    write('folders',[path])
    image=folder/'中文.jpg'
    Image.new('RGB',(400,600)).save(image)
    from album import gallery
    from relay import gateway,accounts
    import install
    install.fetch('dufs')
    gallery.scan()
    gallery.client=httpx.AsyncClient(trust_env=False)
    try:
        await asyncio.sleep(.35)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway.app),base_url='http://test') as client:
            assert (await client.get('/admin')).status_code==404
            assert (await client.get('/share/api/list')).status_code==401
            for level in (0,1,2):
                users={}
                accounts.change(users,'add','','test','test123',{path:level})
                write('users',users)
                login=await client.post('/login',data={'user':'test','password':'test123'})
                assert login.status_code==303
                result=await client.get('/share/api/list?q=.jpg')
                assert result.json()['total']==int(level>0)
                item=gallery.key(image)
                assert (await client.get('/share/preview/'+item)).is_success==(level>0)
                assert (await client.get('/share/files/'+item)).is_success==(level==2)
                await client.get('/logout')
                assert (await client.get('/share/files/'+item)).status_code==401
        print('Public access levels passed')
    finally:
        gallery.stop_workers()
        await gallery.client.aclose()

with tempfile.TemporaryDirectory() as directory:
    asyncio.run(check(Path(directory)))
