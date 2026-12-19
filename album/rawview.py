import rawpy, io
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
    with rawpy.imread(str(path)) as raw:
        try:
            thumb=raw.extract_thumb()
            image=(Image.open(io.BytesIO(thumb.data)) if thumb.format==rawpy.ThumbFormat.JPEG
                   else Image.fromarray(thumb.data))
        except (rawpy.LibRawNoThumbnailError,rawpy.LibRawUnsupportedThumbnailError,OSError):
            image=None
        if image is not None and max(image.size)>=min(width,1280):
            with image:
                orientation,_=metadata(path)
                if orientation!=1 and image.width>=image.height:
                    image.getexif()[274]=orientation
                yield image
        else:
            if image is not None:
                image.close()
            with Image.fromarray(raw.postprocess(use_camera_wb=True,half_size=width<=1920)) as decoded:
                yield decoded
