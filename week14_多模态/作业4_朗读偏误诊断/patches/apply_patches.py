# -*- coding: utf-8 -*-
"""把三处源码改动打到本机已安装的开源库上（幂等，可重复运行）。

用法：
    python apply_patches.py            # 打补丁（已打过的跳过）
    python apply_patches.py --check    # 只检查，不写文件

改动对象（当前环境版本）：
    faster-whisper 1.2.1  → faster_whisper/transcribe.py + __init__.py
    pypinyin 0.56.0       → pypinyin/core.py + __init__.py
    jieba 0.42.1          → jieba/__init__.py

为什么用脚本而不是 git apply：
    三处改动都在 site-packages 里，那个目录不是 git 仓库。脚本用「锚点 +
    插入」的字符串替换，并在插入前断言锚点存在、改完后断言新符号可导入；
    对应的人工可读 diff 见同目录 01/02/03 三个 .patch 文件。
依赖：只读标准库（不需要先 import 被改的库）。
"""
import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- 改动 1
FW_INSERT = '''_CJK_PUNCTUATIONS = set("\uff0c\u3002\uff01\uff1f\uff1b\uff1a\u3001,.!?;: \u201c\u201d\u2018\u2019\uff08\uff09()\u300a\u300b\u3008\u3009\u2026\u2014\u00b7\\"'")


def split_cjk_words(words):
    """把含多个汉字的 Word 按字均分时间轴，标点与空白不单独成字。

    上游开启 word_timestamps=True 后，中文粒度并不统一：有的词整块给出
    （如「今天」），有的被拆成单字（如「公」「园」），还有的词把标点粘在
    末尾（如「事情。」）。朗读偏误诊断需要逐字时间戳，故新增本函数。
    返回新的 Word 列表，不修改入参。
    """
    out = []
    for w in words:
        chars = [c for c in w.word
                 if c not in _CJK_PUNCTUATIONS and not c.isspace()]
        if not chars:
            continue
        if len(chars) == 1:
            out.append(
                Word(start=w.start, end=w.end, word=chars[0],
                     probability=w.probability)
            )
            continue
        step = (w.end - w.start) / len(chars)
        for i, c in enumerate(chars):
            out.append(
                Word(
                    start=round(w.start + i * step, 3),
                    end=round(w.start + (i + 1) * step, 3),
                    word=c,
                    probability=w.probability,
                )
            )
    return out


'''

FW_ANCHOR = "@dataclass\nclass Segment:"

FW_INIT_OLD = (
    "from faster_whisper.transcribe import BatchedInferencePipeline, WhisperModel"
)
FW_INIT_NEW = (
    "from faster_whisper.transcribe import (\n"
    "    BatchedInferencePipeline,\n"
    "    WhisperModel,\n"
    "    split_cjk_words,\n"
    ")"
)

# ---------------------------------------------------------------- 改动 2
PP_INSERT = '''

def align_pinyin(hans, style=Style.TONE, errors='default', strict=True,
                 **kwargs):
    """逐字返回拼音与声韵调结构（本项目新增，供朗读偏误比对）。

    返回值：list[dict]，每个元素对应输入文本的一个字符：
        char     原字符
        pinyin   带调拼音（非汉字为原字符）
        initial  声母（非汉字为 None）
        final    韵母（非汉字为 None）
        tone     声调 1-5（轻声 5，非汉字为 None）
        is_han   是否汉字
    词组多音字仍由 pinyin() 的短语词典决定，因此必须整句调用而不是逐字调用。
    """
    from pypinyin.style._utils import get_finals, get_initials

    tone_items = pinyin(hans, style=Style.TONE, errors=errors,
                        strict=strict, **kwargs)
    digit_items = pinyin(hans, style=Style.TONE3, errors=errors,
                         strict=strict, neutral_tone_with_five=True, **kwargs)

    aligned = []
    pos = 0
    for item, digit_item in zip(tone_items, digit_items):
        py = item[0]
        dpy = digit_item[0]
        if pos < len(hans) and '\\u4e00' <= hans[pos] <= '\\u9fff':
            tone = int(dpy[-1]) if dpy[-1:].isdigit() else None
            syl = dpy[:-1] if tone is not None else dpy
            aligned.append({
                'char': hans[pos],
                'pinyin': py,
                'initial': get_initials(syl, strict=False),
                'final': get_finals(syl, strict=False),
                'tone': tone,
                'is_han': True,
            })
            pos += 1
        else:
            # pypinyin 会把连续的非汉字合并成一项，这里按字符拆回逐字
            for ch in py:
                aligned.append({
                    'char': ch, 'pinyin': ch, 'initial': None,
                    'final': None, 'tone': None, 'is_han': False,
                })
            pos += len(py)
    return aligned
'''

PP_INIT_IMPORT_OLD = (
    "from pypinyin.core import (     # noqa\n"
    "    pinyin, lazy_pinyin, slug, load_single_dict, load_phrases_dict\n"
    ")"
)
PP_INIT_IMPORT_NEW = (
    "from pypinyin.core import (     # noqa\n"
    "    pinyin, lazy_pinyin, slug, align_pinyin,\n"
    "    load_single_dict, load_phrases_dict\n"
    ")"
)
PP_INIT_ALL_OLD = "    'pinyin', 'lazy_pinyin', 'slug',\n"
PP_INIT_ALL_NEW = "    'pinyin', 'lazy_pinyin', 'slug', 'align_pinyin',\n"

# ---------------------------------------------------------------- 改动 3
JB_INSERT = '''

def is_word(word):
    """word 是否为主词典（dict.txt）中登记的词。

    本项目新增：朗读偏误诊断里用来区分「学生读错」与「ASR 同音误写」——
    例如目标词「画龙点睛」在词典中、识别串「话龙点睛」不在，则后者更可能
    是识别器的同音替换，而不是学生读错了音。
    """
    dt.check_initialized()
    return dt.FREQ.get(word, 0) > 0
'''

JB_ANCHOR = "get_FREQ = lambda k, d=None: dt.FREQ.get(k, d)\n"


def _pkg_dir(module_name):
    spec = importlib.util.find_spec(module_name)
    if spec is None or not spec.submodule_search_locations:
        raise SystemExit("找不到已安装的包：%s（先 pip install）" % module_name)
    return list(spec.submodule_search_locations)[0]


# 每条：目标文件（模块名, 相对路径）、锚点、插入串、标记（幂等判断）、位置
PATCHES = [
    ("faster-whisper 1 · transcribe.py 加 split_cjk_words",
     "faster_whisper", "transcribe.py",
     FW_ANCHOR, FW_INSERT + FW_ANCHOR, "def split_cjk_words("),
    ("faster-whisper 2 · __init__.py 导出 split_cjk_words",
     "faster_whisper", "__init__.py",
     None, None, "split_cjk_words"),        # 特殊处理，见 _apply_init
    ("pypinyin 1 · core.py 加 align_pinyin",
     "pypinyin", "core.py",
     None, None, "def align_pinyin("),      # 追加到文件末尾
    ("pypinyin 2 · __init__.py 导出 align_pinyin",
     "pypinyin", "__init__.py",
     None, None, "align_pinyin"),           # 特殊处理
    ("jieba · __init__.py 加 is_word",
     "jieba", "__init__.py",
     JB_ANCHOR, JB_ANCHOR + JB_INSERT, "def is_word("),
]


def _apply_one(name, module, relpath, anchor, replacement, marker, check_only):
    path = os.path.join(_pkg_dir(module), relpath)
    with open(path, encoding="utf-8") as f:
        text = f.read()

    if module == "faster_whisper" and relpath == "__init__.py":
        if "split_cjk_words" in text:
            return name, "已打"
        if FW_INIT_OLD not in text:
            raise SystemExit("[%s] 锚点不匹配：%s" % (name, path))
        new = text.replace(FW_INIT_OLD, FW_INIT_NEW, 1)
        new = new.replace('    "format_timestamp",\n', '    "format_timestamp",\n    "split_cjk_words",\n', 1)
        if '"split_cjk_words"' not in new:
            raise SystemExit("[%s] __all__ 锚点不匹配：%s" % (name, path))
        if check_only:
            return name, "待打"
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        return name, "已打"

    if module == "pypinyin" and relpath == "__init__.py":
        if "align_pinyin" in text:
            return name, "已打"
        if PP_INIT_IMPORT_OLD not in text or PP_INIT_ALL_OLD not in text:
            raise SystemExit("[%s] 锚点不匹配：%s" % (name, path))
        new = text.replace(PP_INIT_IMPORT_OLD, PP_INIT_IMPORT_NEW, 1)
        new = new.replace(PP_INIT_ALL_OLD, PP_INIT_ALL_NEW, 1)
        if check_only:
            return name, "待打"
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        return name, "已打"

    if module == "pypinyin" and relpath == "core.py":
        if marker in text:
            return name, "已打"
        if check_only:
            return name, "待打"
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(PP_INSERT)
        return name, "已打"

    # 普通「锚点插入」
    if marker in text:
        return name, "已打"
    if anchor not in text:
        raise SystemExit("[%s] 锚点不匹配：%s" % (name, path))
    new = text.replace(anchor, replacement, 1)
    if check_only:
        return name, "待打"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return name, "已打"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只检查是否已打补丁")
    args = ap.parse_args()

    for name, module, relpath, anchor, replacement, marker in PATCHES:
        _, status = _apply_one(name, module, relpath, anchor, replacement,
                               marker, args.check)
        print("[%s] %s" % (status, name))

    if not args.check:
        # 改完立刻验证新符号确实可导入（同进程已缓存旧模块时用子进程）
        import subprocess
        code = (
            "from faster_whisper import split_cjk_words;"
            "from pypinyin import align_pinyin;"
            "import jieba;"
            "assert jieba.is_word('银行') and not jieba.is_word('话龙点睛');"
            "print('verify ok:',"
            " align_pinyin('银行')[0]['pinyin'], jieba.is_word('画龙点睛'))"
        )
        r = subprocess.run([sys.executable, "-c", code],
                           capture_output=True, text=True, encoding="utf-8")
        print(r.stdout.strip())
        if r.returncode != 0:
            print(r.stderr.strip())
            raise SystemExit("补丁后校验失败")


if __name__ == "__main__":
    main()
