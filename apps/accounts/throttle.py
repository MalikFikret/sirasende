"""Block an account for 15 minutes after 5 failed logins (FR-AUT-06)."""

import hashlib
import time

from django.conf import settings
from django.core.cache import cache


def _key(username):
    digest = hashlib.sha256(username.strip().lower().encode()).hexdigest()
    return f"login-failures:{digest}"


def _recent_failures(username):
    limit = time.time() - settings.LOGIN_LOCK_SECONDS
    return [moment for moment in cache.get(_key(username), []) if moment > limit]


def is_locked(username):
    return len(_recent_failures(username)) >= settings.LOGIN_MAX_FAILURES


def record_failure(username):
    failures = [*_recent_failures(username), time.time()]
    cache.set(_key(username), failures, settings.LOGIN_LOCK_SECONDS)


def reset(username):
    cache.delete(_key(username))
