"""Random secrets for public links."""

import secrets


def generate_token():
    """Return a URL-safe token with 256 bits of randomness (43 characters)."""
    return secrets.token_urlsafe(32)
