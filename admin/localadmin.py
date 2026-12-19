import subprocess, json, threading
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

app=FastAPI(openapi_url=None,docs_url=None,redoc_url=None)
lock=threading.Lock()

@app.get('/admin')
@app.get('/admin/')
def page():
    return FileResponse('console.html')

def dispatch(body):
    with lock:
        result=subprocess.run(['sudo','-n','/usr/bin/python3','-I','/opt/an5-admin/helper.py'],input=body,capture_output=True,timeout=80)
    if result.returncode:
        raise HTTPException(400)
    return json.loads(result.stdout or b'{}')

@app.post('/admin/api')
async def api(request:Request):
    if request.headers.get('x-album-admin')!='1':
        raise HTTPException(403)
    body=await request.body()
    return await run_in_threadpool(dispatch,body)
