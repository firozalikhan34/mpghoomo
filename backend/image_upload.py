"""Common raster upload allowlist. JFIF/JPG are JPEG bitstreams.

Content-Type is a hint only: the actual decoded format, dimensions, and file
size are validated before every upload is re-encoded to JPEG or PNG.
"""
FORMATS=("JPEG","PNG","WEBP","AVIF")
MIME_TYPES=frozenset({
    "image/jpeg","image/jpg","image/pjpeg","image/jfif","image/x-jfif","image/x-jpeg",
    "image/png","image/x-png","image/webp","image/x-webp","image/avif","image/avif-sequence",
})
GENERIC_TYPES=frozenset({"","application/octet-stream"})
FORMAT_LABEL="JPG, JPEG, PNG, WebP, AVIF or JFIF"

def accepts_content_type(value):
    mime=(value or "").split(";",1)[0].strip().lower()
    return mime in MIME_TYPES or mime in GENERIC_TYPES
