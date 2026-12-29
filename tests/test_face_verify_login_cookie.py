"""人脸/扫码验证完成后，用登录 Cookie（unb）确认登录成功。

回归：手机端完成人脸验证后，服务端登录页的 DOM 不一定刷新，只靠
_check_login_success_by_element 会一直判失败直到 450 秒超时。
扫码登录流程（qr_login）本来就是靠 Cookie 里出现 unb 判定成功的。
持久化用户目录里可能残留上次登录的 unb，所以还要和等待前的快照比对，
确认是这次新写入的登录态。
"""

import unittest
from unittest.mock import MagicMock

from utils.xianyu_slider_stealth import XianyuSliderStealth


def _cookies(*pairs):
    return [{"name": name, "value": value} for name, value in pairs]


class LoginCookieDetectionTests(unittest.TestCase):

    def _instance(self):
        instance = XianyuSliderStealth.__new__(XianyuSliderStealth)
        instance.pure_user_id = "acc"
        return instance

    def _context(self, *pairs):
        context = MagicMock()
        context.cookies.return_value = _cookies(*pairs)
        return context

    def test_new_unb_cookie_means_logged_in(self):
        context = self._context(("cna", "x"), ("unb", "2223501095940"))
        self.assertTrue(self._instance()._has_login_cookie(context, {"cna": "x"}))

    def test_no_unb_means_not_logged_in(self):
        context = self._context(("cna", "x"))
        self.assertFalse(self._instance()._has_login_cookie(context, {"cna": "x"}))

    def test_empty_unb_is_ignored(self):
        context = self._context(("unb", ""))
        self.assertFalse(self._instance()._has_login_cookie(context))

    def test_stale_unb_without_change_is_rejected(self):
        # 快照里已经有同一个 unb（上次登录残留），会话 Cookie 也没变
        context = self._context(("unb", "2223501095940"), ("cookie2", "old"))
        baseline = {"unb": "2223501095940", "cookie2": "old"}
        self.assertFalse(self._instance()._has_login_cookie(context, baseline))

    def test_stale_unb_with_changed_cookie2_is_accepted(self):
        context = self._context(("unb", "2223501095940"), ("cookie2", "new"))
        baseline = {"unb": "2223501095940", "cookie2": "old"}
        self.assertTrue(self._instance()._has_login_cookie(context, baseline))

    def test_cookie_read_error_returns_false(self):
        context = MagicMock()
        context.cookies.side_effect = RuntimeError("context closed")
        self.assertFalse(self._instance()._has_login_cookie(context))

    def test_open_im_after_login_navigates(self):
        page = MagicMock()
        self._instance()._open_im_after_login(page)
        page.goto.assert_called_once()
        self.assertIn("www.goofish.com/im", page.goto.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
