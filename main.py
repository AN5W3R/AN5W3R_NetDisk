import asyncio
import ipaddress
import os
import sys
from core.runtime import home,project,windows,cfg,binary,settings

def enter_env():
    exe=home/'venv'/('Scripts/python.exe' if windows else 'bin/python')
    if exe.exists() and os.path.normcase(sys.prefix)!=os.path.normcase(str(home/'venv')):
        os.execv(str(exe),[str(exe),*sys.argv])

async def serve(stop=None):
    import uvicorn
    from album import gallery
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    networks=[ipaddress.ip_network(value,strict=False) for value in cfg['allow']]
    async def local(scope,receive,send):
        if scope['type']=='http':
            from starlette.responses import Response
            peer=ipaddress.ip_address(scope['client'][0])
            if not (peer.is_loopback or any(peer in net for net in networks)):
                return await Response(status_code=403)(scope,receive,send)
            scope['headers']=[pair for pair in scope['headers'] if pair[0].lower()!=b'x-album-grants']
        await gallery.app(scope,receive,send)
    if cfg['admin']:
        from admin.localadmin import register
        register(gallery.app)
    gallery.app.add_middleware(TrustedHostMiddleware,allowed_hosts=[cfg['host'],'localhost','127.0.0.1'])
    def server(app,host,port):
        return uvicorn.Server(uvicorn.Config(app,host=host,port=port,proxy_headers=False,access_log=False,ws='none'))
    servers=[server(local,cfg['host'],cfg['port'])]
    if cfg['public']:
        from relay.gateway import app
        servers.append(server(app,'127.0.0.1',cfg['gateway_port']))
    tasks=[asyncio.create_task(item.serve()) for item in servers]
    try:
        while not any(task.done() for task in tasks) and not (stop and stop.is_set()):
            if any(item.should_exit for item in servers):
                break
            await asyncio.sleep(.25)
    finally:
        for item in servers:
            item.should_exit=True
        await asyncio.gather(*tasks)

if __name__=='__main__':
    enter_env()
    if not settings.exists():
        sys.exit('Run install.py first')
    asyncio.run(serve())
