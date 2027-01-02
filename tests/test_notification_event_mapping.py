"""通知事件类型映射的防误判校验。

1. 发送端用到的每个 notification_type 都必须登记在 TOKEN_NOTIFICATION_EVENT_MAP，
   否则会被静默归到默认事件（cookie_invalid），订阅了正确事件的规则反而收不到。
2. 映射的目标必须是合法的可订阅事件 id。
3. 未登记的类型仍归到默认事件，但会打警告日志。
"""

import ast
import pathlib
import unittest

from app.notification_events import (
    DEFAULT_EVENT_TYPE,
    EVENT_IDS,
    TOKEN_NOTIFICATION_EVENT_MAP,
    resolve_event_type,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE_FILES = ("XianyuAutoAsync.py", "app/reply_server.py")


def _collect_notification_types():
    """从源码里收集 send_token_refresh_notification 传的 notification_type 字面量。"""
    found = set()
    for rel in SOURCE_FILES:
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "send_token_refresh_notification"
            ):
                continue
            value = None
            for kw in node.keywords:
                if (
                    kw.arg == "notification_type"
                    and isinstance(kw.value, ast.Constant)
                    and isinstance(kw.value.value, str)
                ):
                    value = kw.value.value
            if (
                value is None
                and len(node.args) >= 2
                and isinstance(node.args[1], ast.Constant)
                and isinstance(node.args[1].value, str)
            ):
                value = node.args[1].value
            if value:
                found.add(value)
    return found


class NotificationEventMappingTests(unittest.TestCase):

    def test_all_notification_types_are_registered(self):
        used = _collect_notification_types()
        self.assertTrue(used, "没有扫到任何 send_token_refresh_notification 调用")
        missing = sorted(used - set(TOKEN_NOTIFICATION_EVENT_MAP))
        self.assertEqual(missing, [], f"以下通知类型未登记事件映射: {missing}")

    def test_map_targets_are_valid_event_ids(self):
        invalid = {k: v for k, v in TOKEN_NOTIFICATION_EVENT_MAP.items() if v not in EVENT_IDS}
        self.assertEqual(invalid, {})

    def test_event_ids_are_unique(self):
        self.assertEqual(len(EVENT_IDS), len(set(EVENT_IDS)))

    def test_relogin_and_refresh_failure_map_to_cookie_invalid(self):
        self.assertEqual(resolve_event_type("relogin_required"), "cookie_invalid")
        self.assertEqual(resolve_event_type("token_refresh_failed"), "cookie_invalid")

    def test_unknown_type_falls_back_to_default_and_warns(self):
        from loguru import logger

        records = []
        sink_id = logger.add(lambda message: records.append(message), level="WARNING")
        try:
            result = resolve_event_type("some_unregistered_type")
        finally:
            logger.remove(sink_id)
        self.assertEqual(result, DEFAULT_EVENT_TYPE)
        self.assertTrue(any("some_unregistered_type" in str(r) for r in records))

    def test_empty_type_falls_back_to_default_without_warning(self):
        from loguru import logger

        records = []
        sink_id = logger.add(lambda message: records.append(message), level="WARNING")
        try:
            result = resolve_event_type("")
        finally:
            logger.remove(sink_id)
        self.assertEqual(result, DEFAULT_EVENT_TYPE)
        self.assertEqual(records, [])


if __name__ == "__main__":
    unittest.main()
