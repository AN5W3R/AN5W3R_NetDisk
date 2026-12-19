from pathlib import Path
import shutil
import threading
from fastapi import HTTPException,Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from album import gallery
from core.runtime import cfg,read,write,roots,validate,project,home
from relay.accounts import change

lock=threading.Lock()

def dispatch(data):
    action=data['action']
    folders=read('folders',[])
    users=read('users',{}) if cfg['public'] else {}
    if action=='status':
        states=['active','inactive' if gallery.paused else 'active']
        if cfg['public']:
            states.extend(['active','active' if gallery.relay and gallery.relay.poll() is None else 'inactive'])
        return dict(folders=folders,states=states,public=cfg['public'],
                    users=[dict(name=name,grants=entry[2]) for name,entry in users.items()])
    if data.get('folders')!=folders:
        raise ValueError()
    if action in ('edit','add','delete'):
        if not cfg['public'] or set(data['account']['grants'])!=set(folders):
            raise ValueError()
        from relay.gateway import sessions
        change(users,action,**data['account'])
        write('users',users)
        sessions.clear()
        return {}
    with gallery.mutex:
        if action in ('append','replace','remove'):
            if action!='append':
                folders.remove(data['previous'])
            if action!='remove':
                folders.append(validate(data['folder'],folders))
            write('folders',folders)
            gallery.stop_workers()
            gallery.roots=roots()
            with gallery.db() as conn:
                conn.execute('delete from entries')
        elif action=='clear':
            for image in gallery.cache.glob('*.webp'):
                image.unlink(missing_ok=True)
        elif action in ('start','restart','stop'):
            gallery.paused=action=='stop'
            if action!='start':
                gallery.stop_workers()
        else:
            raise ValueError()
        gallery.ready=False
        gallery.refresh.set()
    return {}

def register(app):
    @app.get('/admin')
    @app.get('/admin/')
    def page():
        return FileResponse(project/'admin/console.html',headers={'X-Frame-Options':'DENY','Cache-Control':'no-store'})

    @app.post('/admin/api')
    async def api(request:Request):
        if request.headers.get('x-album-admin')!='1':
            raise HTTPException(403)
        data=await request.json()
        def task():
            with lock:
                return dispatch(data)
        try:
            return await run_in_threadpool(task)
        except (KeyError,ValueError,TypeError,OSError):
            raise HTTPException(400)
