"""Playwright lifecycle. One browser process; a brand-new isolated context per run (no shared cookies/storage)."""
from __future__ import annotations

import itertools

from playwright.sync_api import Browser, BrowserContext, Playwright, sync_playwright

from app.core.config import get_settings

_ctx_counter = itertools.count(1)


class PlaywrightManager:
    def __init__(self, headless: bool | None = None):
        self.headless = get_settings().headless if headless is None else headless
        self._pw: Playwright | None = None
        self._browser: Browser | None = None
        self.contexts_created = 0

    def start(self) -> "PlaywrightManager":
        if self._pw is None:
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=self.headless)
        return self

    def new_context(self, **kwargs) -> BrowserContext:
        """A fresh, isolated context (incognito-like: no cookies, localStorage, cache)."""
        self.start()
        assert self._browser is not None
        kwargs.setdefault("viewport", {"width": 1280, "height": 800})
        kwargs.setdefault("accept_downloads", False)
        ctx = self._browser.new_context(**kwargs)
        ctx.rolelens_context_id = next(_ctx_counter)  # type: ignore[attr-defined]
        self.contexts_created += 1
        return ctx

    def close(self) -> None:
        try:
            if self._browser:
                self._browser.close()
        finally:
            if self._pw:
                self._pw.stop()
            self._pw = self._browser = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.close()
