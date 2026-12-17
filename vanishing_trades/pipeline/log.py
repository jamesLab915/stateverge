"""统一日志配置：同时输出到控制台和 logs/pipeline.log。"""

from __future__ import annotations

import logging

from config import settings

_CONFIGURED = False


def get_logger(name: str = "vanishing_trades") -> logging.Logger:
    global _CONFIGURED
    if not _CONFIGURED:
        settings.ensure_dirs()
        fmt = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        console = logging.StreamHandler()
        console.setFormatter(fmt)

        file_handler = logging.FileHandler(settings.log_file, encoding="utf-8")
        file_handler.setFormatter(fmt)

        root = logging.getLogger("vanishing_trades")
        root.setLevel(logging.INFO)
        root.handlers.clear()
        root.addHandler(console)
        root.addHandler(file_handler)
        root.propagate = False
        _CONFIGURED = True

    return logging.getLogger("vanishing_trades").getChild(name)
