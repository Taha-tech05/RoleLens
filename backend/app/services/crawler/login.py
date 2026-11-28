"""Login helpers shared by the crawler and the dashboard adapter.

A client-rendered login form (React/Next.js) is visible before its submit handler is attached. Submitting in that
window makes the browser send the form natively, so the user stays logged out. These helpers wait for the page to
settle before the form is touched, then verify the result instead of assuming it. Playwright is not imported here.
"""
from __future__ import annotations

from typing import Callable
from urllib.parse import urlsplit

LOGIN_ATTEMPTS = 2
READY_TIMEOUT_MS = 15_000
RESULT_TIMEOUT_MS = 15_000

# True once a fully loaded page no longer shows a password field. Covers redirects and same-URL (SPA) logins.
_LOGGED_IN_JS = """
() => document.readyState === 'complete' && !!document.body && document.body.children.length > 0 &&
      !Array.from(document.querySelectorAll('input[type="password"]')).some(el => el.getClientRects().length > 0)
"""


class LoginError(RuntimeError):
    """Login could not be completed or verified."""


def wait_until_ready(page, timeout: int = READY_TIMEOUT_MS) -> None:
    """Wait for scripts to load so that form handlers are attached."""
    page.wait_for_load_state("load", timeout=timeout)
    try:
        page.wait_for_load_state("networkidle", timeout=timeout)
    except Exception:  # pages that poll never go idle; the result check below still protects us
        pass


def _is_logged_in(page, timeout: int) -> bool:
    try:
        page.wait_for_function(_LOGGED_IN_JS, timeout=timeout)
        wait_until_ready(page)
        return bool(page.evaluate(_LOGGED_IN_JS))  # re-check: a client redirect may bounce back to the form
    except Exception:
        return False


def login_with_retry(page, login_url: str, submit_form: Callable[[], None], *, attempts: int = LOGIN_ATTEMPTS,
                     result_timeout: int = RESULT_TIMEOUT_MS) -> None:
    """Open ``login_url``, call ``submit_form()`` and verify the login. Raises ``LoginError`` on failure."""
    for _ in range(attempts):
        page.goto(login_url, wait_until="domcontentloaded")
        wait_until_ready(page)
        submit_form()
        if _is_logged_in(page, result_timeout):
            return
    # Only the path is reported: a natively submitted form can leave credentials in the query string.
    raise LoginError(
        f"login failed after {attempts} attempts: the login form is still shown "
        f"(login page {urlsplit(login_url).path or '/'}, ended on {urlsplit(page.url).path or '/'}). "
        "Check the credentials and that the dashboard is running."
    )
