"""有头/无头浏览器模式判定。

没有 X Server 的环境（容器、无桌面的服务器）里强行有头启动，Playwright 会直接抛
"Looks like you launched a headed browser without having a XServer running"，
所以没有图形显示时一律回退无头模式。
"""

import os
import sys

from loguru import logger

_WARNED = False


def has_display() -> bool:
    """当前环境是否有可用的图形显示（Windows / macOS 恒为 True）。"""
    if sys.platform.startswith(("win", "darwin")):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def resolve_headless(show_browser: bool) -> bool:
    """把「是否显示浏览器」换算成 Playwright 的 headless 参数。

    Args:
        show_browser: 用户/配置是否希望看到浏览器窗口

    Returns:
        True 表示应使用无头模式
    """
    if not show_browser:
        return True
    if has_display():
        return False
    global _WARNED
    if not _WARNED:
        _WARNED = True
        logger.warning(
            "配置了显示浏览器，但当前环境没有图形显示（DISPLAY / WAYLAND_DISPLAY 均未设置），"
            "已自动回退为无头模式"
        )
    return True
