from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

MAX_SIZE = (2048, 2048)
THUMB_SIZE = (600, 600)


def _to_jpeg(img, size):
    copy = img.copy()
    copy.thumbnail(size, Image.Resampling.LANCZOS)  # shrink to fit, keep proportions, never enlarge
    buffer = BytesIO()
    copy.save(buffer, format="JPEG", quality=85, optimize=True)  # no exif= passed -> none written
    return ContentFile(buffer.getvalue())


def process_upload(uploaded_file):
    """Return (main, thumbnail) as clean JPEGs with all metadata removed."""
    with Image.open(uploaded_file) as img:
        img = ImageOps.exif_transpose(img)  # apply the phone's rotation BEFORE dropping EXIF
        img = img.convert("RGB")            # PNG transparency, CMYK, etc. -> plain RGB for JPEG
        return _to_jpeg(img, MAX_SIZE), _to_jpeg(img, THUMB_SIZE)