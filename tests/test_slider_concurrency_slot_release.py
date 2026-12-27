"""滑块并发槽位（concurrency_manager）的释放。

槽位在 XianyuSliderStealth.__init__ 里占用，原本只有 close_browser() 会释放。
密码登录、商品搜索这两条路径不走 run()/close_browser()，失败一次就会把全局
唯一槽位永久占住：之后所有滑块任务都要等满 wait_timeout 再抛「等待槽位超时」。
"""

import unittest

from utils.xianyu_slider_stealth import XianyuSliderStealth, concurrency_manager


class SliderConcurrencySlotReleaseTests(unittest.TestCase):

    def setUp(self):
        concurrency_manager.active_instances.clear()
        concurrency_manager.waiting_queue.clear()

    def tearDown(self):
        concurrency_manager.active_instances.clear()
        concurrency_manager.waiting_queue.clear()

    def test_password_login_early_return_releases_slot(self):
        account = "slot-test-account"
        instance = XianyuSliderStealth(user_id=account, enable_learning=False)
        self.assertIn(account, concurrency_manager.active_instances)

        # 空账密直接 return None：这条早退路径走不到 close_browser()
        result = instance.login_with_password_playwright(account="", password="")

        self.assertIsNone(result)
        self.assertNotIn(account, concurrency_manager.active_instances)
        self.assertEqual(concurrency_manager.get_stats()["active_count"], 0)


if __name__ == "__main__":
    unittest.main()
