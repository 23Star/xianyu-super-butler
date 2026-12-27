"""无 X Server 环境（容器）里有头模式自动回退无头。

回归：show_browser=1 时 Playwright 抛
"Looks like you launched a headed browser without having a XServer running"，
密码登录必失败。
"""

import os
import pathlib
import sys
import unittest
from unittest import mock

from utils import browser_mode
from utils.browser_mode import has_display, resolve_headless

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _env_without_display(**extra):
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    env.update(extra)
    return env


class ResolveHeadlessTests(unittest.TestCase):

    def test_show_browser_false_always_headless(self):
        with mock.patch.dict(os.environ, {"DISPLAY": ":99"}, clear=True):
            with mock.patch.object(sys, "platform", "linux"):
                self.assertTrue(resolve_headless(False))

    def test_linux_with_display_keeps_headed(self):
        with mock.patch.dict(os.environ, {"DISPLAY": ":0"}, clear=True):
            with mock.patch.object(sys, "platform", "linux"):
                self.assertTrue(has_display())
                self.assertFalse(resolve_headless(True))

    def test_linux_with_wayland_is_display(self):
        with mock.patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0"}, clear=True):
            with mock.patch.object(sys, "platform", "linux"):
                self.assertFalse(resolve_headless(True))

    def test_linux_without_display_falls_back_to_headless(self):
        browser_mode._WARNED = False
        records = []
        sink_id = browser_mode.logger.add(lambda m: records.append(str(m)), level="WARNING")
        try:
            with mock.patch.dict(os.environ, _env_without_display(), clear=True):
                with mock.patch.object(sys, "platform", "linux"):
                    self.assertFalse(has_display())
                    self.assertTrue(resolve_headless(True))
        finally:
            browser_mode.logger.remove(sink_id)
        self.assertTrue(any("无头模式" in r for r in records))

    def test_macos_is_always_allowed_headed(self):
        with mock.patch.dict(os.environ, _env_without_display(), clear=True):
            with mock.patch.object(sys, "platform", "darwin"):
                self.assertTrue(has_display())
                self.assertFalse(resolve_headless(True))

    def test_call_sites_use_resolve_headless(self):
        for rel in (
            "XianyuAutoAsync.py",
            "app/reply_server.py",
            "utils/xianyu_slider_stealth.py",
        ):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("resolve_headless(", text, f"{rel} 未接入 resolve_headless")


if __name__ == "__main__":
    unittest.main()
