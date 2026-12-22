"""Images for the photo-tool tests, all made with Pillow (no image files are committed)."""
from pathlib import Path

from PIL import Image, ImageCms

GPS_XMP = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
           b'<rdf:Description xmlns:exif="http://ns.adobe.com/exif/1.0/" exif:GPSLatitude="41,0.5N" '
           b'exif:GPSLongitude="29,0.1E"/></rdf:RDF></x:xmpmeta>')
PLAIN_XMP = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
             b'<rdf:Description xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:CreatorTool="Camera"/>'
             b'</rdf:RDF></x:xmpmeta>')


def srgb_profile() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def gps_exif(orientation: int | None = 6) -> Image.Exif:
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    exif[0x010F] = "SecretCamera Inc."
    exif[0x8825] = {1: "N", 2: (41.0, 0.0, 30.0), 3: "E", 4: (29.0, 0.0, 6.0)}
    return exif


def make_gps_jpeg(path: Path, size=(4000, 3000), orientation: int | None = 6, **save_kw) -> Path:
    """A JPEG with a GPS IFD, camera make, Orientation, a comment and (by default) an XMP packet."""
    save_kw.setdefault("comment", b"shot at the secret place")
    save_kw.setdefault("xmp", PLAIN_XMP)
    img = Image.new("RGB", size, (200, 120, 40))
    img.paste((20, 60, 200), (0, 0, size[0] // 2, size[1] // 2))  # a visible top-left block
    img.save(path, "JPEG", exif=gps_exif(orientation), **save_kw)
    return path


def make_plain_jpeg(path: Path, size=(1200, 800)) -> Path:
    Image.new("RGB", size, (90, 140, 90)).save(path, "JPEG")
    return path
