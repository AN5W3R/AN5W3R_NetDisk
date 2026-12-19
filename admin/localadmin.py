from pathlib import Path
import shutil
import threading
from fastapi import HTTPException,Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from album import gallery
from core.runtime import cfg,read,write,roots,validate,project,home
from relay.accounts import change, is_admin

lock=threading.Lock()

def dispatch(data):
    action=data['action']
    folders=read('folders',[])
    shortcuts=read('shortcuts',[])
    if action=='links':
        return dict(links=gallery.discovered,ready=gallery.ready)
    users=read('users',{}) if cfg['public'] else {}
    if action=='status':
        states=['active','inactive' if gallery.paused else 'active']
        if cfg['public']:
            states.extend(['active','active' if gallery.relay and gallery.relay.poll() is None else 'inactive'])
        return dict(folders=folders,shortcuts=shortcuts,states=states,public=cfg['public'],
                    users=[dict(name=name,grants=entry[2],admin=is_admin(entry)) for name,entry in users.items()])
    if data.get('folders')!=folders:
        raise ValueError()
    if action in ('edit','add','delete'):
        if not cfg['public'] or set(data['account']['grants'])!=set(folders+shortcuts):
            raise ValueError()
        from relay.gateway import sessions
        change(users,action,**data['account'])
        write('users',users)
        sessions.clear()
        return {}
    with gallery.mutex:
        if action in ('append','replace','remove','authorize','revoke'):
            special=action in ('authorize','revoke')
            if special and data.get('shortcuts')!=shortcuts:
                raise ValueError()
            selected=shortcuts if special else folders
            if action in ('replace','remove','revoke'):
                selected.remove(data['previous'])
            if action not in ('remove','revoke'):
                try:
                    selected.append(validate(data['folder'],folders+shortcuts))
                except PermissionError as error:
                    raise HTTPException(403,'网盘服务账号无权访问该目录。请检查目标目录的读取和进入权限，以及各级父目录的穿行权限。') from error
                except ValueError as error:
                    if isinstance(error.__cause__,(FileNotFoundError,NotADirectoryError)):
                        raise HTTPException(400,'目录不存在或路径不是文件夹，请检查路径和磁盘挂载状态。') from error
                    raise
            if special and cfg['public']:
                from relay.gateway import sessions
                for entry in users.values():
                    if entry[2] is None:
                        entry[2]=dict.fromkeys(folders,2)
                    entry[2].pop(selected[-1] if action=='authorize' else data['previous'],None)
                write('users',users)
                sessions.clear()
            write('shortcuts' if special else 'folders',selected)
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
