# -*- coding: utf-8 -*-
"""W11 作业 4 · 开源贡献复现脚本
主题：smolagents 的 @tool 会在「以 word: 开头的续行」处静默截断参数描述
对应上游 issue：huggingface/smolagents#3192

运行：python week11_智能体/probe_tool_docstring.py
依赖：smolagents==1.26.0（本机实测版本，不联网、不需要 API Key）

做法：
  工具先写成普通函数，再用 tool() 现场包装 —— 因为 Tool.inputs 在构造时就
  把 docstring 解析完了，打了补丁必须重新构造一次，否则读到的还是旧 schema。
"""

import re
import sys

import smolagents
from smolagents import tool


# ---------------------------------------------------------------- 被测函数
def w_url(city: str) -> str:
    """查城市天气。

    Args:
        city: 城市名，拼写规则见
            https://openweathermap.org/find，例如 "Mumbai"。
    """
    return city


def w_note(city: str) -> str:
    """查城市天气。

    Args:
        city: 城市名。
            Note: 区分大小写。
    """
    return city


def w_bullet(city: str) -> str:
    """查城市天气（对照组：续行不是 "word:" 形式，本就不该被截断）。

    Args:
        city: 城市名，可选：
            - Beijing
            - Shanghai
    """
    return city


def w_time(t: str) -> str:
    """查时间（本课程场景：中文说明里带 10:30:00 这类时间点）。

    Args:
        t: 时间，格式
            10:30:00，24 小时制。
    """
    return t


FUNCS = [w_url, w_note, w_bullet, w_time]


# ---------------------------------------------------------------- 解析补丁
def apply_patch():
    """把 args_split_re 换成「续行必须缩进不超过参数列」的版本。

    原正则：(?:^|\\n)\\s*(\\w+)\\s*(?:\\([^)]*?\\))?:\\s*
            \\s* 会吃掉任意缩进，于是 "            https://..." 里的 https
            被当成一个新参数名，整行连同后面的说明一起被丢弃，且不报错。
    补丁后：[ ]{0,4} —— 只有缩进 ≤4 格的 "name:" 才算新参数；
            Google 风格里续行缩进是 8 格以上，于是被正确并回上一行。
    """
    from smolagents import _function_type_hints_utils as u

    u.args_split_re = re.compile(
        r"(?:^|\n)"
        r"[ ]{0,4}(\w+)\s*(?:\([^)]*?\))?:\s*"
        r"(.*?)\s*"
        r"(?=\n[ ]{0,4}\w+\s*(?:\([^)]*?\))?:|\Z)",
        re.DOTALL | re.VERBOSE,
    )


def build():
    """重新构造 Tool，让它们用当前生效的 args_split_re 解析 docstring。"""
    out = []
    for f in FUNCS:
        t = tool(f)
        out.append((f.__name__, {k: v.get("description", "") for k, v in t.inputs.items()}))
    return out


def dump(title, rows):
    print("=" * 70)
    print(title)
    print("=" * 70)
    for name, d in rows:
        for arg, desc in d.items():
            print("%-9s %-5s (%2d 字) -> %r" % (name, arg, len(desc), desc))
    print()


def main():
    print("smolagents =", smolagents.__version__)
    print("python     =", sys.version.split()[0])
    print()

    before = build()
    dump("① 1.26.0 原样解析", before)

    apply_patch()
    after = build()
    dump("② 给 args_split_re 打补丁后，解析同一批 docstring", after)

    print("=" * 70)
    print("③ 逐条对照")
    print("=" * 70)
    print("%-9s %-26s %-26s %s" % ("工具", "修复前", "修复后", "判定"))
    bad = 0
    for (n1, d1), (n2, d2) in zip(before, after):
        b = list(d1.values())[0] if d1 else ""
        a = list(d2.values())[0] if d2 else ""
        same = b == a
        if not same:
            bad += 1
        print("%-9s %-26s %-26s %s"
              % (n1, "%d 字" % len(b), "%d 字" % len(a),
                 "无变化（本就完整）" if same else "补回被吞的续行"))
    print()
    print("受影响工具数：%d / %d" % (bad, len(FUNCS)))
    print()
    print("注：上表「修复前」一栏里，w_url / w_note / w_time 的 description")
    print("    都停在了句中的逗号或冒号前 —— 模型拿到的工具说明就是从这儿断的。")


if __name__ == "__main__":
    main()
