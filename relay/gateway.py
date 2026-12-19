import os, secrets, time, hmac
from urllib.parse import parse_qs
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response, StreamingResponse
from starlette.background import BackgroundTask

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
sessions={}
failures=[]
import base64, json
from relay.accounts import verify, is_admin
from core.runtime import read

from album.gallery import app as gallery_app
from core.runtime import project
from fastapi.responses import Response
page="""<!DOCTYPE html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>AN5W3R NetDisk · 登录</title><style>body{background:#f6f6ef;color:#163a34;font:16px system-ui;display:grid;place-items:center;min-height:90vh}form{background:white;padding:32px;border-radius:24px;width:min(300px,72vw)}input,button{border:1px solid #ccd9d3;border-radius:10px;padding:14px;width:100%;box-sizing:border-box;margin:8px 0 18px;font:inherit}button{color:white;background:#116857}small{color:#687874}</style>
<form method=post action=/login><small>私人相册</small><h1>AN5W3R NetDisk</h1>用户名<input name=user required>密码<input type=password name=password required><button>登录</button><small>HTTP 测试入口，请勿使用常用密码。</small></form>"""
headers={'Cache-Control':'private, no-store','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer'}

@app.post('/login')
async def login(request:Request):
    now=time.monotonic()
    failures[:]=[stamp for stamp in failures if now-stamp<60]
    if len(failures)>=10:
        return Response('请稍后再试',429)
    if not 0<int(request.headers.get('content-length') or 0)<4096:
        return Response(status_code=400)
    form=parse_qs((await request.body()).decode(errors='replace'))
    users=read('users',{})
    if not verify(users,form.get('user',[''])[0],form.get('password',[''])[0]):
        failures.append(now)
        return HTMLResponse(page.replace('<h1>AN5W3R NetDisk','<h1>账号或密码错误'),401,headers=headers)
    for token in list(sessions):
        if sessions[token][0]<=now:
            sessions.pop(token)
    if len(sessions)>=64:
        sessions.pop(next(iter(sessions)))
    token=secrets.token_urlsafe(32)
    entry=users[form['user'][0]]
    sessions[token]=(now+3600,None if is_admin(entry) or len(entry)<3 else entry[2])
    response=RedirectResponse('/share',303,headers=headers)
    response.set_cookie('album',token,httponly=True,samesite='strict',max_age=3600)
    return response

@app.get('/logout')
async def logout(request:Request):
    sessions.pop(request.cookies.get('album'),None)
    response=RedirectResponse('/share',303,headers=headers)
    response.delete_cookie('album')
    return response

@app.api_route('/{path:path}',methods=['GET','HEAD'])
async def gallery(path:str,request:Request):
    if path=='':
        return RedirectResponse('/share')
    if path!='share' and not path.startswith('share/'):
        return Response(status_code=404)
    expires,grants=sessions.get(request.cookies.get('album'),(0,{}))
    if expires<=time.monotonic():
        if path in ('share','share/'):
            return HTMLResponse(page,headers=headers)
        return Response(status_code=401,headers=headers)
    if '..' in path or not all(char.isalnum() or char in '/.-_' for char in path):
        return Response(status_code=400)
    forwarded={key:request.headers[key] for key in ('range','if-range') if key in request.headers}
    forwarded['Host']='127.0.0.1'
    forwarded['X-Album-Grants']=json.dumps(grants,separators=(',',':'))
    query=dict(request.query_params)
    if path in ('share','share/'):
        body=(project/'album/index.html').read_text(encoding='utf8')
        return HTMLResponse(body.replace('<header><strong>','<header><a href="/logout">退出</a><strong>',1),headers=headers)
    async def protected(scope,receive,send):
        scope=dict(scope,headers=[(name.lower().encode(),value.encode()) for name,value in forwarded.items()])
        async def secure(message):
            if message['type']=='http.response.start':
                message['headers'] += [(name.lower().encode(),value.encode()) for name,value in headers.items()]
            await send(message)
        await gallery_app(scope,receive,secure)
    return Delegated(protected)

class Delegated(Response):
    def __init__(self,handler):
        super().__init__()
        self.handler=handler
    async def __call__(self,scope,receive,send):
        await self.handler(scope,receive,send)
