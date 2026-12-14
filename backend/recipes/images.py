from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from django.core.exceptions import ValidationError

MAX_SIZE = (2048, 2048)
THUMB_SIZE = (600, 600)
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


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
    




def validate_image_upload(file):
    # Files already in storage were checked when they were uploaded
    if getattr(file, "_committed", False):
        return

    if file.size > MAX_UPLOAD_BYTES:
        mb = file.size / 1024 / 1024
        raise ValidationError(f"Photos must be 10 MB or smaller (this one is {mb:.1f} MB).")

    try:
        with Image.open(file) as img:
            fmt = img.format
            img.verify()  # reads the whole file and catches truncated or corrupted images
    except Exception:
        raise ValidationError("That file isn't a valid image.")
    finally:
        file.seek(0)  # rewind so process_upload() can read it from the start

    if fmt not in ALLOWED_FORMATS:
        raise ValidationError(f"Please upload a JPEG, PNG, or WebP photo (this one is {fmt}).")