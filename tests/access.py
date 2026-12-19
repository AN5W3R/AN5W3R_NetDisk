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
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    gallery.app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1'])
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
                script=await client.get('/share/vue.js')
                assert script.status_code==200 and 'javascript' in script.headers['content-type']
                result=await client.get('/share/api/list?q=.jpg')
                assert result.status_code==200,(result.status_code,result.text[:100])
                assert result.json()['total']==int(level>0)
                item=gallery.key(image)
                assert (await client.get('/share/preview/'+item)).is_success==(level>0)
                assert (await client.get('/share/files/'+item)).is_success==(level==2)
                await client.get('/logout')
                assert (await client.get('/share/files/'+item)).status_code==401
        print('Public access levels passed')
        from admin.localadmin import dispatch
        from unittest.mock import patch
        from fastapi import FastAPI
        from admin.localadmin import register
        admin=FastAPI()
        register(admin)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=admin),base_url='http://localhost',headers={'X-Album-Admin':'1'}) as manager:
            payload=dict(action='append',folders=[path],folder=str(directory/'missing'))
            missing=await manager.post('/admin/api',json=payload)
            assert missing.status_code==400 and '不存在' in missing.json()['detail']
            payload['folder']=path
            with patch('core.runtime.os.scandir',side_effect=PermissionError):
                denied=await manager.post('/admin/api',json=payload)
            assert denied.status_code==403 and '无权访问' in denied.json()['detail']
            assert dispatch(dict(action='status'))['folders']==[path]
        destination=directory/'exports'
        destination.mkdir()
        (destination/'output.jpg').write_bytes(image.read_bytes())
        (folder/'exports.lnk').touch()
        parser=patch.object(gallery.pylnk3,'parse')
        parser.start().return_value.path=str(destination)
        if os.name!='nt':
            (folder/'alias').symlink_to(destination,target_is_directory=True)
        gallery.scan()
        links=dispatch(dict(action='links'))['links']
        assert len(links)==(1 if os.name=='nt' else 2)
        assert all(link['state']=='active' for link in links)
        assert gallery.listing()['total']==1
        target=gallery.key(folder/'exports.lnk')
        assert gallery.listing(parent=target)['total']==1
        if os.name!='nt':
            (destination/'back').symlink_to(folder,target_is_directory=True)
            gallery.scan()
            assert any(link['state']=='cycle' for link in gallery.discovered)
            (destination/'back').unlink()
            chain=folder
            for number in range(17):
                child=directory/('step'+str(number))
                child.mkdir()
                (chain/'jump').symlink_to(child,target_is_directory=True)
                chain=child
            gallery.scan()
            assert sum(link['state']=='depth' for link in gallery.discovered)==1
            (folder/'jump').unlink()
            gallery.scan()
            target=gallery.key(folder/'alias')
            assert gallery.listing(parent=target)['total']==1
        alias=folder/('alias' if os.name!='nt' else 'exports.lnk')
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway.app),base_url='http://test') as client:
            assert (await client.post('/login',data={'user':'test','password':'test123'})).status_code==303
            assert (await client.get('/share/api/list',params={'parent':target})).status_code==200
            from core.runtime import cfg
            with patch.dict(cfg,public=True):
                account=dict(old='test',name='test',password='',grants={path:2,str(alias):0})
                dispatch(dict(action='edit',folders=[path],account=dict(account,admin=True)))
                assert dispatch(dict(action='status'))['users'][0]['admin']
                assert (await client.post('/login',data={'user':'test','password':'test123'})).status_code==303
                assert (await client.get('/admin')).status_code==404
                contents=await client.get('/share/api/list',params={'parent':target})
                assert contents.json()['items'][0]['download']
                assert (await client.get('/share/files/'+gallery.key(alias/'output.jpg'))).is_success
                dispatch(dict(action='edit',folders=[path],account=dict(account,admin=False)))
                assert (await client.get('/share/api/list')).status_code==401
                assert (await client.post('/login',data={'user':'test','password':'test123'})).status_code==303
                assert (await client.get('/share/api/list',params={'parent':target})).status_code==404

        assert destination not in gallery.roots
        parser.stop()
        (folder/'exports.lnk').unlink()
        (folder/'alias').unlink(missing_ok=True)
        gallery.scan()
        assert not gallery.discovered
        nested=folder/'year'/'event'
        nested.mkdir(parents=True)
        (folder/'year'/'private').mkdir()
        photo=nested/'selected.jpg'
        photo.write_bytes(image.read_bytes())
        gallery.scan()
        with patch.dict(cfg,public=True):
            assert str(nested) in {item['path'] for item in dispatch(dict(action='status'))['directories']}
            account=dict(old='test',name='test',password='',grants={path:0,str(nested):1})
            dispatch(dict(action='edit',folders=[path],account=account))
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway.app),base_url='http://test') as client:
                assert (await client.post('/login',data={'user':'test','password':'test123'})).status_code==303
                parent=''
                for expected in (folder,folder/'year',nested,photo):
                    result=(await client.get('/share/api/list',params={'parent':parent})).json()
                    assert [item['name'] for item in result['items']]==[expected.name]
                    parent=gallery.key(expected)
                assert (await client.get('/share/api/list?q=.jpg')).json()['total']==1
                assert (await client.get('/share/preview/'+gallery.key(image))).status_code==404
                assert (await client.get('/share/preview/'+gallery.key(photo))).is_success
                assert (await client.get('/share/files/'+gallery.key(photo))).status_code==404
        print('Shortcut checks passed')
    finally:
        gallery.stop_workers()
        await gallery.client.aclose()

with tempfile.TemporaryDirectory() as directory:
    asyncio.run(check(Path(directory)))
