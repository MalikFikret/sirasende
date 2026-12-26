"""Keep personal data and secrets out of the log files."""

import logging
import re

RULES = [
    # name@school.edu.tr -> ***@***.edu.tr
    (re.compile(r"[\w.+-]+@[\w-]+((?:\.[\w-]+)+)"), r"***@***\1"),
    # /t/<token>/ and /screen/<key>/ -> only the first 4 characters stay
    (re.compile(r"/(t|screen)/([\w-]{4})[\w-]{8,}"), r"/\1/\2***"),
    # +90 532 123 45 67 and 05321234567 -> last two digits stay
    (re.compile(r"(?<![\w.-])(?:\+90|0)[ ]?\d{3}[ ]?\d{3}[ ]?\d{2}[ ]?(\d{2})(?!\d)"), r"*** \1"),
    # password=... and secret=...
    (re.compile(r"(?i)\b(password|passwd|secret|secret_key)=\S+"), r"\1=***"),
]


def mask(text):
    for pattern, replacement in RULES:
        text = pattern.sub(replacement, text)
    return text


def mask_name(value):
    """ayse.yilmaz -> a***"""
    return f"{value[:1]}***" if value else "***"


class MaskingFormatter(logging.Formatter):
    """Mask e-mails, phone numbers, tokens and passwords in the whole log entry."""

    def format(self, record):
        return mask(super().format(record))
