"""Create a local .env file with random secrets. Never overwrites an existing file."""

import secrets
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / ".env"

TEMPLATE = """SECRET_KEY={secret_key}
DEBUG=False
HTTPS_ONLY=False
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=
POSTGRES_PASSWORD={db_password}
DATABASE_URL=postgres://sirasende:{db_password}@127.0.0.1:5433/sirasende
ADMIN_USERNAME=admin
ADMIN_PASSWORD={admin_password}
DEMO_PASSWORD={demo_password}
"""

if TARGET.exists():
    print(".env already exists, nothing changed.")
else:
    TARGET.write_text(
        TEMPLATE.format(
            secret_key=secrets.token_urlsafe(50),
            db_password=secrets.token_hex(16),
            admin_password=secrets.token_urlsafe(12),
            demo_password=secrets.token_urlsafe(9),
        ),
        encoding="utf-8",
    )
    print(".env created with random secrets.")
