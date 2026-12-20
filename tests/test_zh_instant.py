"""中文即时命令测试（标准库版，无需 pytest）。

运行：PYTHONPATH=src python3 tests/test_zh_instant.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from freefall import instant  # noqa: E402
from freefall import zh  # noqa: E402

# (中文输入, 期望的 Intent.kind)
ZH_CASES = [
    ("向下滚动", "scroll"),
    ("向上滚动", "scroll"),
    ("往下滚", "scroll"),
    ("向上滚", "scroll"),
    ("向下滚3下", "scroll"),
    ("下一页", "scroll"),
    ("上一页", "scroll"),
    ("滚到最下面", "scroll"),
    ("下一个标签页", "press"),
    ("上一个标签页", "press"),
    ("新标签页", "press"),
    ("放大", "press"),
    ("缩小", "press"),
    ("刷新", "press"),
    ("返回", "press"),
    ("前进", "press"),
    ("查找", "press"),
    ("撤销", "press"),
    ("点击", "click"),
    ("双击", "click"),
    ("右键点击", "click"),
    ("打开微信", "open"),
    ("打开WPS", "open"),
    ("打开 baidu.com", "open"),
    ("打开下载文件夹", "open"),
    ("按 cmd+t", "press"),
    ("输入 hello", "type"),
    ("再来", "repeat"),
    ("再滚一点", "repeat"),
]

# 英文原版命令必须不受影响
EN_CASES = [
    ("scroll down", "scroll"),
    ("scroll up", "scroll"),
    ("next tab", "press"),
    ("previous tab", "press"),
    ("zoom in", "press"),
    ("open Safari", "open"),
    ("click", "click"),
    ("double click", "click"),
    ("type hello", "type"),
    ("again", "repeat"),
]

# 自然语言请求必须继续走模型（不能误判成即时命令）
MODEL_CASES = [
    "帮我向下滚动然后截图",
    "打开设置并把主题调暗",
    "写封邮件给张三",
    "搜索一下今天的天气",
]


def kind_of(text: str) -> str | None:
    intent = instant.match(
        text,
        last_scroll=(0.0, 0, 120),
        now=0.0,
        platform="macos",
        app="Chrome",
    )
    return intent.kind if intent else None


def main() -> int:
    failed = 0
    for text, expected in ZH_CASES + EN_CASES:
        got = kind_of(text)
        if got != expected:
            print(f"FAIL {text!r}: got {got!r}, expected {expected!r}")
            failed += 1
    for text in MODEL_CASES:
        got = kind_of(text)
        if got is not None:
            print(f"FAIL {text!r}: should go to model, got {got!r}")
            failed += 1

    # 归一化层单独测：英文原样返回
    for text in ["scroll down", "hello world", ""]:
        if zh.normalize(text) != text:
            print(f"FAIL normalize({text!r}) changed an English/empty input")
            failed += 1

    total = len(ZH_CASES) + len(EN_CASES) + len(MODEL_CASES) + 3
    print(f"{'PASS' if not failed else 'FAIL'}: {total - failed}/{total} cases")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
