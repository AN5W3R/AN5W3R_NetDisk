import ctypes as ct
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from PIL import Image

formats = set('.arw .sr2 .srf .crw .cr2 .cr3 .nef .nrw .raf .rw2 .orf .dng .pef .srw .raw .rwl .3fr .iiq .erf .mos .mrw .kdc .dcr .x3f'.split())

def metadata(path):
    tags = Image.Exif()
    try:
        with path.open('rb') as stream:
            tags.load_from_fp(stream)
            details = tags.get_ifd(34665)
            fields = [str(tags.get(272, '')), str(details.get(42036, ''))]
            for tag, pattern in [(37386,'{}mm'), (33437,'f/{}'), (34855,'ISO {}')]:
                if details.get(tag):
                    fields.append(pattern.format(format(float(details[tag]), 'g')))
            speed = float(details.get(33434, 0))
            if speed:
                fields.append(f'1/{round(1/speed)}s' if speed < 1 else f'{speed:g}s')
            return tags.get(274, 1), ' · '.join(filter(None, (field.strip(' \x00') for field in fields)))
    except Exception:
        return 1, ''

@contextmanager
def source_image(path, width):
    if path.suffix.lower() not in formats:
        with Image.open(path) as image:
            yield image
        return
    lib = ct.CDLL('libraw_r.so.20')
    lib.libraw_init.restype = ct.c_void_p
    handle = ct.c_void_p(lib.libraw_init(0))
    if not handle:
        raise MemoryError()
    try:
        with tempfile.TemporaryDirectory() as folder:
            output = os.fsencode(Path(folder)/'frame')
            if lib.libraw_open_file(handle, os.fsencode(path)):
                raise ValueError('Unsupported RAW')
            if not lib.libraw_unpack_thumb(handle) and not lib.libraw_dcraw_thumb_writer(handle, output):
                with Image.open(output) as image:
                    if max(image.size) >= min(width, 1280):
                        orientation, _ = metadata(path)
                        if orientation != 1 and image.width >= image.height:
                            image.getexif()[274] = orientation
                        yield image
                        return
            if lib.libraw_unpack(handle) or lib.libraw_dcraw_process(handle) or lib.libraw_dcraw_ppm_tiff_writer(handle,output):
                raise ValueError('RAW decode failed')
            with Image.open(output) as image:
                yield image
    finally:
        lib.libraw_close(handle)
