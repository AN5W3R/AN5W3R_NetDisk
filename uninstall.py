import shutil
from core.runtime import cfg,home,settings
from core.services import remove

if __name__=='__main__' and settings.exists():
    if cfg['auto_start']:
        remove()
    for name in ('venv','bin','cache'):
        folder=home/name
        if folder.exists() and not folder.is_symlink():
            shutil.rmtree(folder)
    print('Runtime removed. Settings, accounts and original files retained.')
