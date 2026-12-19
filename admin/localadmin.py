from pathlib import Path
from contextlib import closing
import shutil
import threading
from fastapi import HTTPException,Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from album import gallery
from core.runtime import cfg,read,write,roots,validate,project,home
from relay.accounts import change, is_admin

lock=threading.Lock()

def directories():
    with closing(gallery.db()) as conn:
        return [dict(path=row['path'],parent=str(Path(row['path']).parent),name=row['name'])
                for row in conn.execute("select path,name from entries where kind in ('dir','link') and parent!='' order by name collate nocase")]

def dispatch(data):
    action=data['action']
    folders=read('folders',[])
    if action=='links':
        return dict(links=gallery.discovered,ready=gallery.ready)
    users=read('users',{}) if cfg['public'] else {}
    if action=='status':
        states=['active','inactive' if gallery.paused else 'active']
        if cfg['public']:
            states.extend(['active','active' if gallery.relay and gallery.relay.poll() is None else 'inactive'])
        return dict(folders=folders,states=states,public=cfg['public'],
                    directories=directories() if cfg['public'] else [],
                    users=[dict(name=name,grants=entry[2],admin=is_admin(entry)) for name,entry in users.items()])
    if data.get('folders')!=folders:
        raise ValueError()
    if action in ('edit','add','delete'):
        requested=set(data['account']['grants'])
        required=set(folders)
        if not cfg['public'] or not required<=requested:
            raise ValueError()
        if requested-required and not requested-required<={item['path'] for item in directories()}:
            raise ValueError()
        from relay.gateway import sessions
        if action=='edit':
            account=data['account']
            previous=users[account['old']][2] or {}
            indexed=required|{item['path'] for item in directories()}
            for path in previous.keys()-indexed:
                if any(Path(path).is_relative_to(root) for root in required):
                    account['grants'][path]=previous[path]
        change(users,action,**data['account'])
        write('users',users)
        sessions.clear()
        return {}
    with gallery.mutex:
        if action in ('append','replace','remove'):
            selected=folders
            if action in ('replace','remove'):
                selected.remove(data['previous'])
            if action !='remove':
                try:
                    selected.append(validate(data['folder'],folders))
                except PermissionError as error:
                    raise HTTPException(403,'网盘服务账号无权访问该目录。请检查目标目录的读取和进入权限，以及各级父目录的穿行权限。') from error
                except ValueError as error:
                    if isinstance(error.__cause__,(FileNotFoundError,NotADirectoryError)):
                        raise HTTPException(400,'目录不存在或路径不是文件夹，请检查路径和磁盘挂载状态。') from error
                    raise
            if cfg['public'] and action in ('remove','replace'):
                from relay.gateway import sessions
                for entry in users.values():
                    if entry[2] is None:
                        entry[2]=dict.fromkeys(folders,2)
                    removed=Path(data['previous'])
                    entry[2]={name:level for name,level in entry[2].items() if not Path(name).is_relative_to(removed)}
                write('users',users)
                sessions.clear()
            write('folders',selected)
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
