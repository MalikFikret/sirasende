"""QR code images."""

from base64 import b64encode

import qrcode
from qrcode.image.svg import SvgPathImage


def qr_data_uri(text):
    """Return the QR code of a text as an SVG data URI for an <img> tag."""
    code = qrcode.QRCode(border=2, image_factory=SvgPathImage)
    code.add_data(text)
    svg = code.make_image().to_string()
    return "data:image/svg+xml;base64," + b64encode(svg).decode("ascii")
