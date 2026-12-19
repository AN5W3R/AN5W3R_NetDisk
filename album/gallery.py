import hashlib, json, os, sqlite3, subprocess, threading, time, traceback, mimetypes, tempfile, warnings
from pathlib import Path
from urllib.parse import quote
from contextlib import asynccontextmanager, closing
import httpx, pylnk3, pillow_heif
from core.runtime import home as state, cfg, binary, mount, roots as load_roots, project
import socket
from album.rawview import formats, source_image, metadata
from PIL import Image, ImageOps
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from starlette.background import BackgroundTask
from starlette.requests import Request

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS=150_000_000
warnings.simplefilter('error', Image.DecompressionBombWarning)
base = Path(__file__).parent.resolve()

cache = state/'cache'
cache.mkdir(parents=True, exist_ok=True)
slots = threading.Semaphore(2)
photos = '.jpg .jpeg .png .gif .webp .bmp .tif .tiff .heic .heif'.split()
inline = '.jpg .jpeg .png .gif .webp .mp4 .webm .mp3 .pdf .txt'.split()

def key(value):
    return hashlib.sha256(str(value).encode()).hexdigest()[:32]

roots = load_roots()
workers = {}
paused = False
relay = None
refresh = threading.Event()
mutex = threading.Lock()

def stop_workers():
    for proc in workers.values():
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)
    workers.clear()

def launch(root):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0))
        port=listener.getsockname()[1]
    roots[root]=port
    workers[root]=subprocess.Popen([binary('dufs'),'-b','127.0.0.1','-p',str(port),str(root)])
def allowed(path):
    return any(path.is_relative_to(root) for root in roots) and path.resolve(strict=True)==path

discovered=[]

aliases={}

def destination(source):
    if source.is_symlink() or getattr(source,'is_junction',lambda:False)():
        return source.resolve(strict=True)
    if source.suffix.lower()=='.lnk' and source.stat().st_size<=1048576:
        return mount(pylnk3.parse(str(source)).path).resolve(strict=True)
    raise ValueError('Invalid link')

def safe_target(target):
    if target.parent==target or not target.is_dir():
        return False
    if any(target.is_relative_to(folder) or folder.is_relative_to(target) for folder in (state,project)):
        return False
    parts=[part.casefold() for part in target.parts]
    if any(part.startswith('.') and part not in ('.','..') for part in parts):
        return False
    if parts[1:] in (['home'],['users'],['mnt','c','users']):
        return False
    if target.anchor=='/' and parts[1] in ('etc','proc','sys','dev','root','boot','run','var','usr','opt','bin','sbin','lib','lib64'):
        return False
    if parts[1:2]==['mnt'] and len(parts)<=3:
        return False
    return not set(parts).intersection({'windows','program files','program files (x86)','programdata','appdata','system volume information','$recycle.bin'})

def physical(path):
    current=path
    mapping=aliases
    for ancestor in reversed((path,*path.parents)):
        if ancestor in mapping:
            source,target=mapping[ancestor]
            try:
                if destination(source)!=target:
                    return None
            except Exception:
                return None
            current=target/path.relative_to(ancestor)
    if current.resolve(strict=True)!=current:
        return None
    return current if current!=path or allowed(path) else None

def follow(source,logical,trail,depth,links,mapping):
    target=None
    try:
        target=destination(source)
        if any(parent.is_relative_to(target) for parent in trail):
            status='cycle'
        elif depth>=16:
            status='depth'
        elif not safe_target(target):
            status='blocked'
        else:
            with os.scandir(target):
                pass
            status='active'
            mapping[logical]=(source,target)
    except (RuntimeError,OSError) as error:
        status='cycle' if isinstance(error,RuntimeError) or error.errno==40 else 'invalid'
    except Exception:
        status='invalid'
    links.append(dict(source=str(logical),target=str(target or ''),state=status))
    return target if status=='active' else None

def db():
    conn=sqlite3.connect(state/'gallery.db',timeout=20)
    conn.row_factory=sqlite3.Row
    return conn

with closing(db()) as conn:
    conn.executescript('''PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS entries(id TEXT PRIMARY KEY,parent TEXT,path TEXT,name TEXT,kind TEXT,size INTEGER,mtime INTEGER,target TEXT);
    CREATE INDEX IF NOT EXISTS byparent ON entries(parent,kind);
    CREATE INDEX IF NOT EXISTS recent ON entries(kind,mtime);''')

def record(path,parent,kind,target=None,stat=None):
    return (key(path),parent,str(path),path.name,kind,stat.st_size if stat else 0,stat.st_mtime_ns if stat else 0,key(target) if target else '')

def save(conn, parent, rows):
    old={row['id']:tuple(row) for row in conn.execute('select * from entries where parent=?',(parent,))}
    with conn:
        conn.executemany('insert or replace into entries values(?,?,?,?,?,?,?,?)',[row for row in rows if old.pop(row[0],None)!=row])
        conn.executemany('delete from entries where id=?',[(item,) for item in old])

def scan():
    global discovered,aliases
    mapping={}
    scanned={}
    links=[]
    seen=set()
    with closing(db()) as conn:
        save(conn,'',[record(root,'','dir' if root.is_dir() and allowed(root) else 'offline') for root in roots])
        for root,port in roots.items():
            if not root.is_dir() or not allowed(root):
                continue
            if root not in workers or workers[root].poll()!=None:
                launch(root)
            stack=[(root,root,(root,),0)]
            while stack:
                folder,logical,trail,depth=stack.pop()
                parent=key(logical)
                if parent in seen:
                    continue
                seen.add(parent)
                rows=[]
                if folder not in scanned:
                    try:
                        with os.scandir(folder) as files:
                            scanned[folder]=[item for item in files if not item.name.startswith('.')]
                    except OSError:
                        scanned[folder]=[]
                for item in scanned[folder]:
                    source=Path(item.path)
                    path=logical/item.name
                    try:
                        ext=source.suffix.lower()
                        if item.is_symlink() or getattr(source,'is_junction',lambda:False)() or (ext=='.lnk' and item.is_file(follow_symlinks=False)):
                            target=follow(source,path,trail,depth,links,mapping)
                            if not target:
                                continue
                            stack.append((target,path,trail+(target,),depth+1))
                            kind='link'
                        elif item.is_dir(follow_symlinks=False):
                            if source.resolve(strict=True)!=source or (depth and not safe_target(source)):
                                continue
                            stack.append((source,path,trail+(source,),depth))
                            kind='dir'
                        elif item.is_file(follow_symlinks=False):
                            kind='photo' if ext in photos or ext in formats else 'file'
                        else:
                            continue
                        rows.append(record(path,parent,kind,None,item.stat(follow_symlinks=False)))
                    except (OSError,RuntimeError):
                        continue
                save(conn,parent,rows)
        with conn:
            conn.execute('CREATE TEMP TABLE live(id TEXT PRIMARY KEY)')
            conn.executemany('INSERT INTO live VALUES(?)',[(item,) for item in seen])
            conn.execute("delete from entries where parent!='' and parent not in (select id from live)")
    aliases=mapping
    discovered=sorted(links,key=lambda link:link['source'])
    total=0
    for file in sorted(cache.glob('*.webp'),key=lambda file:file.stat().st_mtime,reverse=True):
        total+=file.stat().st_size
        if total>cfg["cache_gb"]*1024**3:
            file.unlink(missing_ok=True)

ready=False
def loop():
    global ready, relay
    while True:
        try:
            if cfg['public'] and (state/'frpc.toml').exists() and (relay is None or relay.poll()!=None):
                relay=subprocess.Popen([binary('frpc'),'-c',state/'frpc.toml'])
            with mutex:
                if not paused:
                    scan()
                    ready=True
        except Exception:
            traceback.print_exc()
        refresh.wait(cfg['interval'])
        refresh.clear()

@asynccontextmanager
async def lifespan(app):
    global client
    client=httpx.AsyncClient(trust_env=False,timeout=60)
    threading.Thread(target=loop,daemon=True).start()
    yield
    await client.aclose()
    if relay is not None:
        relay.terminate()
    stop_workers()

app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)

@app.get('/share/')
@app.get('/share')
def home():
    return FileResponse(base/'index.html')

@app.get('/share/vue.js')
def vue():
    return FileResponse(base/'vue.js')

def policy(request):
    raw=request.headers.get('X-Album-Grants') if request else None
    grants=json.loads(raw) if raw else None
    if grants is None:
        return lambda path,directory=False: 2 if any(Path(path).is_relative_to(root) for root in roots) else 0
    levels={mount(name):level for name,level in grants.items()}
    ancestors={parent for folder,level in levels.items() if level for parent in folder.parents}
    def access(path,directory=False):
        path=Path(path)
        if not any(path.is_relative_to(root) for root in roots):
            return 0
        for candidate in (path,*path.parents):
            if candidate in levels or candidate in roots:
                return levels.get(candidate,0) or int(directory and path in ancestors)
        return 0
    return access

def lookup(item,access,minimum=1):
    if paused:
        raise HTTPException(503)
    with closing(db()) as conn:
        row=conn.execute('select * from entries where id=?',(item,)).fetchone()
    if row:
        path=Path(row['path'])
        try:
            if access(path,row['kind'] in ('dir','link'))>=minimum:
                actual=physical(path)
                if actual is not None:
                    return actual,row
        except (OSError,RuntimeError):
            pass
    raise HTTPException(404)

@app.get('/share/api/list')
def listing(parent:str='',q:str='',sort:str='name',kind:str='',offset:int=0,request:Request=None):
    if paused:
        raise HTTPException(503)
    access=policy(request)
    if parent:
        lookup(parent,access)
    order={'name':'name collate nocase','time':'mtime desc','size':'size desc'}.get(sort,'name')
    where='parent=?'
    params=[parent]
    if not parent and (q or kind=='recent'):
        where='1'
        params=[]
    if kind=='recent':
        kind='photo'
        order='mtime desc'
    if kind:
        where+=' and kind=?'
        params.append(kind)
    if q:
        where+=' and instr(lower(name),lower(?))>0'
        params.append(q)
    with closing(db()) as conn:
        conn.create_function('level',1,access)
        conn.create_function('visible',2,access)
        where+=" and visible(path,kind in ('dir','link'))>0"
        total=conn.execute('select count(*) from entries where '+where,params).fetchone()[0]
        rows=conn.execute("select id,name,kind,size,mtime/1000000 as time,target from entries where "+where+" order by kind in ('dir','link') desc,"+order+",id limit ? offset ?",params+[cfg["page"],max(offset,0)])
        items=[dict(row) for row in rows]
        for item in items:
            item['download']=conn.execute('select level(path) from entries where id=?',(item['id'],)).fetchone()[0]==2
        for item in items:
            item['raw']=Path(item['name']).suffix.lower() in formats
            if item['kind'] in ('dir','link'):
                cover=conn.execute("select id from entries where parent=? and kind='photo' and level(path)>0 limit 1",(item['target'] or item['id'],)).fetchone()
                item['cover']=cover[0] if cover else ''
    return dict(items=items,total=total,ready=ready)

@app.get('/share/api/info/{item}')
def info(item:str,request:Request):
    path,row=lookup(item,policy(request))
    if row['kind']!='photo':
        raise HTTPException(404)
    return {'details':metadata(path)[1]}

@app.get('/share/thumb/{item}')
@app.get('/share/preview/{item}')
def image(item:str,request:Request):
    access=policy(request)
    path,row=lookup(item,access)
    if row['kind']!='photo':
        raise HTTPException(404)
    width=cfg['thumb'] if '/thumb/' in request.url.path else 3840 if request.query_params.get('hd') and access(row['path'])==2 else cfg['preview']
    stat=path.stat()
    target=cache/(key((str(path),stat.st_mtime_ns,stat.st_size,width))+'.webp')
    with slots:
        if not target.exists():
            try:
                with source_image(path,width) as source:
                    if source.format=='JPEG':
                        source.draft(None,(width,width))
                    source.thumbnail((width,width))
                    with tempfile.TemporaryDirectory(dir=cache) as folder:
                        temp=Path(folder)/'frame'
                        ImageOps.exif_transpose(source).save(temp,'WEBP',quality=84)
                        os.replace(temp,target)
            except FileExistsError:
                pass
            except Exception:
                raise HTTPException(422)
    return FileResponse(target)

@app.api_route('/share/files/{item}',methods=['GET','HEAD'])
async def original(request:Request,item:str,download:int=0):
    path,row=lookup(item,policy(request),2)
    if row['kind'] not in ('file','photo') or not path.is_file():
        raise HTTPException(404)
    if path!=Path(row['path']):
        mode='attachment' if download or path.suffix.lower() not in inline else 'inline'
        return FileResponse(path,filename=path.name,content_disposition_type=mode,
                            headers={'X-Content-Type-Options':'nosniff','Content-Security-Policy':"sandbox; default-src 'none'; media-src 'self'; img-src 'self'; style-src 'unsafe-inline'"})
    root=next(root for root in roots if path.is_relative_to(root))
    if root not in workers or workers[root].poll()!=None:
        raise HTTPException(503)
    url='http://127.0.0.1:%d/'%roots[root]+quote(str(path.relative_to(root)))
    headers={name:request.headers[name] for name in ['range','if-range'] if name in request.headers}
    result=await client.send(client.build_request(request.method,url,headers=headers),stream=True)
    output={name:value for name,value in result.headers.items() if name in ('content-length','content-range','accept-ranges','last-modified','etag')}
    mode='attachment' if download or path.suffix.lower() not in inline else 'inline'
    output['content-disposition']=mode+"; filename*=UTF-8''"+quote(path.name)
    output['x-content-type-options']='nosniff'
    output['content-security-policy']="sandbox; default-src 'none'; media-src 'self'; img-src 'self'; style-src 'unsafe-inline'"
    return StreamingResponse(result.aiter_raw(),status_code=result.status_code,headers=output,media_type=mimetypes.guess_type(path.name)[0] or 'application/octet-stream',background=BackgroundTask(result.aclose))
