import asyncio
import os
import sys
import threading
from pathlib import Path
import win32serviceutil
import win32service
import servicemanager

class NetDisk(win32serviceutil.ServiceFramework):
    _svc_name_='AN5NetDisk'
    _svc_display_name_='AN5W3R NetDisk'
    def __init__(self,args):
        super().__init__(args)
        self.stop=threading.Event()
    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        self.stop.set()
    def SvcDoRun(self):
        os.environ['NETDISK_HOME']=sys.argv[1]
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        from main import serve
        asyncio.run(serve(self.stop))

if __name__=='__main__':
    name=NetDisk._svc_name_
    if sys.argv[1]=='install':
        import subprocess
        command=subprocess.list2cmdline([sys.executable,str(Path(__file__).resolve()),sys.argv[2]])
        handle=win32service.OpenSCManager(None,None,win32service.SC_MANAGER_ALL_ACCESS)
        try:
            try:
                service=win32service.OpenService(handle,name,win32service.SERVICE_ALL_ACCESS)
            except Exception as error:
                if error.winerror!=1060:
                    raise
                service=win32service.CreateService(handle,name,NetDisk._svc_display_name_,
                    win32service.SERVICE_ALL_ACCESS,win32service.SERVICE_WIN32_OWN_PROCESS,
                    win32service.SERVICE_AUTO_START,win32service.SERVICE_ERROR_NORMAL,
                    command,None,0,None,r'NT AUTHORITY\LocalService',None)
            win32service.CloseServiceHandle(service)
        finally:
            win32service.CloseServiceHandle(handle)
        if win32serviceutil.QueryServiceStatus(name)[1]==win32service.SERVICE_STOPPED:
            win32serviceutil.StartService(name)
    elif sys.argv[1]=='remove':
        if win32serviceutil.QueryServiceStatus(name)[1]!=win32service.SERVICE_STOPPED:
            win32serviceutil.StopService(name)
            win32serviceutil.WaitForServiceStatus(name,win32service.SERVICE_STOPPED,30)
        win32serviceutil.RemoveService(name)
    else:
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(NetDisk)
        servicemanager.StartServiceCtrlDispatcher()
