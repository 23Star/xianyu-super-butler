"""密码登录收尾时关闭浏览器卡死，槽位归还永远执行不到。

回归故障：2026-12-28 两次 450 秒人脸验证超时返回后，login_with_password_playwright
的 finally 里 context.close() / playwright.stop() 卡住不返回（日志里始终没有
「浏览器已关闭」「实例已注销」，chrome 进程已是僵尸），外层 finally 里的并发槽位
归还永远执行不到 —— 全局唯一的滑块槽位泄漏成 1/1，之后三个账号的密码登录全部
卡在「等待槽位超时，当前活跃: 1/1」。

修复：关闭动作用守护线程执行并设超时（cleanup_with_timeout），超时就放弃等待、
继续归还槽位。
"""

import threading
import time
import unittest

from utils.xianyu_slider_stealth import cleanup_with_timeout


class CleanupWithTimeoutTests(unittest.TestCase):

    def test_returns_finished_when_func_completes(self):
        finished, error = cleanup_with_timeout(lambda: None, timeout=1)
        self.assertTrue(finished)
        self.assertIsNone(error)

    def test_returns_error_when_func_raises(self):
        def boom():
            raise RuntimeError('close failed')

        finished, error = cleanup_with_timeout(boom, timeout=1)
        self.assertTrue(finished)
        self.assertIsInstance(error, RuntimeError)

    def test_returns_not_finished_when_func_hangs(self):
        started = threading.Event()

        def hang():
            started.set()
            time.sleep(30)

        begin = time.time()
        finished, error = cleanup_with_timeout(hang, timeout=0.3)
        self.assertFalse(finished)
        self.assertIsNone(error)
        self.assertTrue(started.is_set())
        # 不能被卡住的函数拖住，远超 timeout 才返回
        self.assertLess(time.time() - begin, 5)


if __name__ == '__main__':
    unittest.main()
