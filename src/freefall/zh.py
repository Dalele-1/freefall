"""中文即时命令映射层 (Chinese instant-command normalization).

把中文语音/打字短语归一化成 freefall 内置的英文即时命令，再交给
``instant.match()`` 原有的逻辑处理。核心 instant.py 一行不改。

设计原则：
- 只做“整句命令”的精确映射，不碰自然语言请求。
  例如“向下滚动”会转成 ``scroll down``；但“帮我向下滚动然后截图”
  保持原样，交给大模型处理。
- 带数字的滚动支持（向下滚动3下 -> scroll down 3）。
- “打开 X” 里的 X 原样保留（可以是中文 App 名、网址、文件夹名）。
- 英文输入不受影响（没有 matched 就原样返回）。

This is a thin, reversible layer: remove the call in instant.match() and
the upstream behaviour returns unchanged.
"""

from __future__ import annotations

import re

# 整句映射：中文命令 -> 英文命令。顺序重要：长的先匹配。
_EXACT: dict[str, str] = {
    # 滚动
    "向下滚动": "scroll down",
    "往上滚动": "scroll up",
    "向上滚动": "scroll up",
    "往下滚": "scroll down",
    "往上滚": "scroll up",
    "向下滚": "scroll down",
    "向上滚": "scroll up",
    "往下滚动": "scroll down",
    "向上滚一点": "scroll up a bit",
    "向下滚一点": "scroll down a bit",
    "向下滚一些": "scroll down a bit",
    "向上滚一些": "scroll up a bit",
    "往下翻": "scroll down",
    "往上翻": "scroll up",
    "下一页": "page down",
    "上一页": "page up",
    "滚动到底部": "scroll down 10",
    "滚到最下面": "scroll down 10",
    "回到顶部": "scroll up 10",
    "滚到最上面": "scroll up 10",
    # 标签页
    "下一个标签页": "next tab",
    "上一个标签页": "previous tab",
    "下一个标签": "next tab",
    "上一个标签": "previous tab",
    "切换到下一个标签页": "next tab",
    "切换到上一个标签页": "previous tab",
    "新标签页": "new tab",
    "新建标签页": "new tab",
    "开一个新标签页": "new tab",
    # 缩放
    "放大": "zoom in",
    "缩小": "zoom out",
    "放大一点": "zoom in",
    "缩小一点": "zoom out",
    # 浏览器快捷键
    "后退": "go back",
    "返回": "go back",
    "前进": "go forward",
    "刷新": "reload",
    "重新加载": "reload",
    "查找": "find",
    "搜索本页": "find",
    "撤销": "undo",
    "撤消": "undo",
    # 点击（指针位置）
    "点击": "click",
    "单击": "click",
    "点一下": "click",
    "双击": "double click",
    "右键点击": "right click",
    "右击": "right click",
    # 重复滚动
    "再来": "again",
    "再滚一次": "again",
    "再滚动一次": "again",
    "继续滚动": "again",
    "再滚一点": "a little more",
    "再滚动一点": "a little more",
    "再来一页": "another page",
    "再翻一页": "another page",
    # 杂项
    "停止": "press escape",
}

# 带参数的模式映射：中文正则 -> 英文替换模板
_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # 向下滚动3下 / 向上滚动 5 格 / 往下滚2次
    (re.compile(r"^(?:向)?下(?:滚[动]?|翻)\s*(\d{1,3})\s*(?:下|次|格|行|屏)?$"), r"scroll down \1"),
    (re.compile(r"^(?:向)?上(?:滚[动]?|翻)\s*(\d{1,3})\s*(?:下|次|格|行|屏)?$"), r"scroll up \1"),
    (re.compile(r"^往下(?:滚[动]?)?\s*(\d{1,3})\s*(?:下|次|格|行)?$"), r"scroll down \1"),
    (re.compile(r"^往上(?:滚[动]?)?\s*(\d{1,3})\s*(?:下|次|格|行)?$"), r"scroll up \1"),
    # 打开 X（X 原样保留）；也支持 帮我打开 X / 请打开 X / 打开微信（无空格）
    (re.compile(r"^(?:帮我|请|麻烦)?\s*打开\s*(.+)$"), r"open \1"),
    # 按下 / 按 X 键 -> press X
    (re.compile(r"^(?:按下|按)\s+(.+?)\s*键?$"), r"press \1"),
    # 输入 X -> type X
    (re.compile(r"^(?:输入|键入|打)\s+(.+)$"), r"type \1"),
    # 滚动到 X 页（数字）
    (re.compile(r"^翻\s*(\d{1,2})\s*页$"), r"scroll down \1 pages"),
]

# 语气词/礼貌前缀，跟英文版 _POLITE 对齐
_POLITE_ZH = re.compile(r"^(?:请|麻烦|帮我|帮我一下|hey freefall[，,\s]*|freefall[，,\s]*)+")


def normalize(text: str) -> str:
    """把中文即时命令转成等价英文；不匹配就原样返回。

    ``text`` 是已经 strip 过的任务文本。返回值可以直接交给
    ``instant.match()``。英文/其他语言不受影响。
    """
    if not isinstance(text, str) or not text.strip():
        return text
    s = text.strip()
    # 去掉尾部标点（句号/感叹号），但保留网址里的点（交给 open 分支处理）
    trimmed = s.rstrip("。！!").strip()
    # 礼貌前缀
    core = _POLITE_ZH.sub("", trimmed).strip() or trimmed

    # 整句精确映射
    if core in _EXACT:
        return _EXACT[core]

    # 复合动作（含“并/然后/接着/把/，/、/；”等）不是即时命令，交给模型。
    # 放在模式映射之前，避免“打开设置并把主题调暗”被误当成 open。
    if re.search(r"并|然后|接着|再把|；|;|，|,|、", core):
        return text

    # 带参数模式
    for rx, template in _PATTERNS:
        m = rx.match(core)
        if m:
            return m.expand(template)

    # 没命中：原样返回（英文命令或自然语言，交给原逻辑/模型）
    return text
