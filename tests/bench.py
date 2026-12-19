import os,tempfile,time
from pathlib import Path
from PIL import Image
with tempfile.TemporaryDirectory() as tmp:
    os.environ['GALLERY_STATE']=tmp
    import gallery
    folder=Path(tmp)/'photos'
    folder.mkdir()
    original=Path(tmp)/'sample.jpg'
    Image.new('RGB',(100,100)).save(original)
    for index in range(9000):
        os.link(original,folder/f'{index}.jpg')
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
