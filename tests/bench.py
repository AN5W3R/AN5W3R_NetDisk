import os,tempfile,time
from pathlib import Path
from PIL import Image
with tempfile.TemporaryDirectory() as tmp:
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    os.environ['NETDISK_HOME']=str(Path(tmp)/'state')
    import install
    install.fetch('dufs')
    from album import gallery
    folder=Path(tmp)/'photos'
    folder.mkdir()
    original=Path(tmp)/'sample.jpg'
    Image.new('RGB',(100,100)).save(original)
    for index in range(9000):
        (folder/f'{index}.jpg').write_bytes(original.read_bytes())
    gallery.roots={folder:19765}
    try:
        start=time.monotonic()
        gallery.scan()
        indexed=time.monotonic()
        result=gallery.listing(parent=gallery.key(folder))
        assert result['total']==9000 and len(result['items'])==60
        print('Index / query seconds:',indexed-start,time.monotonic()-indexed)
    finally:
        for worker in gallery.workers.values():
            worker.terminate()
            worker.wait()
