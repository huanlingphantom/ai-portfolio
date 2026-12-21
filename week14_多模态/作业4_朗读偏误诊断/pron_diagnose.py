# -*- coding: utf-8 -*-
"""朗读偏误诊断：faster-whisper + pypinyin + jieba 组合链路（W14 作业 4）。

要解决的教学问题：
    学生朗读课文后，老师想知道「哪里读错了」。单纯把语音转成文字（ASR）
    会碰到一个死结——识别器分不清同音字：「画龙点睛」会被写成「话龙点睛」，
    「风筝」会被写成「风证」。如果直接拿识别文本和原文逐字比，这些 ASR 的
    用字/声调误差会被当成学生读错；反过来只看拼音又发现不了声调问题。
    这条链路把三件事拼起来：
      1. faster-whisper（改造：逐字时间戳）→ 转写文本 + 每个字的起止时间；
      2. pypinyin（改造：逐字声韵调结构）→ 目标/识别两边逐字比对：
           带调拼音相同          → 同音异形（不是发音问题，是字/识别差异）
           声母韵母相同、调不同  → 声调差异（待核）
           声母/韵母不同         → 声母 / 韵母差异（待核）
      3. jieba（改造：is_word 主词典判定）→ 同音异形时查哪一边成词：
           「画龙点睛」是词、「话龙点睛」不是 → 判 ASR 同音误写并回填，不计偏误。
    再按逐字时间戳算语速与停顿，最后把结构化结果交给 DeepSeek 写教学建议
    （仅文本，不回传音频；无密钥则跳过，不影响诊断）。

用法：
    python pron_diagnose.py                 # 跑三条内置演示（需 demo_audio/*.mp3）
    python pron_diagnose.py --no-llm        # 不调 LLM 建议
    python pron_diagnose.py --target "我昨天去银行办了事情。" --audio xxx.mp3
依赖：
    faster-whisper、av、pypinyin、jieba、openai、python-dotenv、pyttsx3（仅造素材用）
    并先运行 patches/apply_patches.py 打上三处库改造（缺了会提示）。
语料声明：
    demo_audio 三条音频的文本均为自编，声音由本机 SAPI 合成，不含真实学生录音。
"""
import argparse
import difflib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WEEK14 = os.path.dirname(HERE)
ROOT = os.path.dirname(WEEK14)
sys.path.insert(0, ROOT)
sys.path.insert(0, WEEK14)

import weekpath  # noqa: E402  数据/根目录 + 加载 .env

weekpath.load_env()

import multimodal  # noqa: E402  复用 W14 的音频解码与本地 Whisper 单例

try:
    from faster_whisper import split_cjk_words  # noqa: E402  改造 1
    from pypinyin import align_pinyin  # noqa: E402          改造 2
    import jieba  # noqa: E402
    jieba.is_word  # noqa: F821                              改造 3
except (ImportError, AttributeError) as e:
    raise SystemExit(
        "缺少库改造（%s）。先运行：python \"%s\""
        % (e, os.path.join(HERE, "patches", "apply_patches.py")))

PAUSE_GAP = 0.35          # 停顿阈值：相邻字间隔 ≥0.35 s 记一次停顿
DEMO_DIR = os.path.join(HERE, "demo_audio")

DEMO_CASES = [
    {
        "id": "A", "name": "正确朗读 · 成语", "audio": "A_正确朗读.mp3",
        "target": "这道题的做法真是画龙点睛，老师一讲我就明白了。",
        "student": "这道题的做法真是画龙点睛，老师一讲我就明白了。",
        "expect": "逐字一致 21/21，无待核项（small 模型这次识别全对）",
    },
    {
        "id": "B", "name": "声调偏误 · 银行→印行", "audio": "B_声调偏误.mp3",
        "target": "我昨天去银行办了事情。",
        "student": "我昨天去印行办了事情。",
        "expect": "银 yín → 印 yìn，声母韵母相同、声调不同，列「待核」",
    },
    {
        "id": "C", "name": "漏读 · 少读「很好」", "audio": "C_漏读.mp3",
        "target": "今天天气很好，我们去公园放风筝。",
        "student": "今天天气，我们去公园放风筝。",
        "expect": "漏读「很好」2 字；Whisper 把「筝」写成繁体「箏」→ 词典回填「风筝」，"
                  "标 ASR 同音误写（不计发音偏误）",
    },
]


# ------------------------------------------------------------------ 1. ASR
def asr_with_words(audio_path):
    """转写并返回 (文本, 逐字 Word 列表, 识别用时秒)。

    word_timestamps=True 拿词级时间，再用改造 1 的 split_cjk_words 统一成逐字：
    上游中文粒度不统一（「今天」整块 / 「公园」拆字 / 「事情。」粘标点）。
    """
    t0 = time.perf_counter()
    audio = multimodal._decode_audio(audio_path)
    segs, _info = multimodal.asr_model().transcribe(
        audio, language="zh", vad_filter=True, beam_size=5,
        initial_prompt=multimodal.WHISPER_PROMPT,
        word_timestamps=True,
    )
    seg_list = list(segs)
    text = "".join(s.text for s in seg_list).strip()
    words = []
    for s in seg_list:
        for w in (s.words or []):
            words.extend(split_cjk_words([w]))
    return text, words, time.perf_counter() - t0


# ------------------------------------------------------- 2. 拼音逐字比对
def han_seq(text):
    """只取汉字，返回 align_pinyin 的逐字 dict 列表。"""
    return [c for c in align_pinyin(text) if c["is_han"]]


def _syll_desc(c):
    return "%s（%s，声母 %s / 韵母 %s / 调 %s）" % (
        c["char"], c["pinyin"], c["initial"] or "∅", c["final"] or "∅", c["tone"])


def _phonetic_kind(t, h):
    """返回 (类别, 说明)。t=目标字, h=识别字。"""
    if t["pinyin"] == h["pinyin"]:
        return "同音异形", "带调拼音完全相同（%s）" % t["pinyin"]
    same_init = t["initial"] == h["initial"]
    same_final = t["final"] == h["final"]
    desc = "%s → %s" % (_syll_desc(t), _syll_desc(h))
    if same_init and same_final:
        return "声调差异", desc + "；声母韵母相同，仅声调不同"
    if same_init:
        return "韵母差异", desc + "；声母相同、韵母不同"
    if same_final:
        return "声母差异", desc + "；韵母相同、声母不同"
    return "声韵母差异", desc + "；声母与韵母均不同"


def _word_spans(han_text):
    """jieba 主词典分词（HMM=False），返回 字下标 → (词, 起, 止)。"""
    spans = {}
    for word, s, e in jieba.tokenize(han_text, HMM=False):
        for i in range(s, e):
            spans[i] = (word, s, e)
    return spans


def _try_homophone_fix(ti, tchars, hchars, t2h, word_spans):
    """同音异形时，用主词典判断是不是 ASR 的同音误写。

    条件：目标词成词、识别串不成词、且整词逐字同音。满足则回填目标词，
    返回 (目标词, 识别串)；否则返回 None（交给「同音待核」）。
    """
    word, s, e = word_spans[ti]
    if not all(j in t2h for j in range(s, e)):
        return None
    hs = [t2h[j] for j in range(s, e)]
    if hs != list(range(hs[0], hs[0] + len(hs))):
        return None
    heard = "".join(hchars[j]["char"] for j in hs)
    if heard == word:
        return None
    if ([tchars[j]["pinyin"] for j in range(s, e)]
            != [hchars[j]["pinyin"] for j in hs]):
        return None
    if jieba.is_word(word) and not jieba.is_word(heard):
        return word, heard
    return None


def diagnose_text(target, asr_text, fix_homophones=True):
    """对比目标文本与 ASR 文本，返回结构化诊断结果（不含音频）。

    fix_homophones=False 时关闭 jieba 词典同音回填（评测消融用），
    同音异形一律留作「待核」。
    """
    tchars, hchars = han_seq(target), han_seq(asr_text)
    t_han = "".join(c["char"] for c in tchars)
    h_han = "".join(c["char"] for c in hchars)

    sm = difflib.SequenceMatcher(
        None, [c["char"] for c in tchars], [c["char"] for c in hchars],
        autojunk=False)
    ops = sm.get_opcodes()

    # 第一遍：先建好全句的 目标字下标 → 识别字下标 映射，供整词回填用
    t2h = {}
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            for k in range(i2 - i1):
                t2h[i1 + k] = j1 + k
        elif tag == "replace":
            for k in range(min(i2 - i1, j2 - j1)):
                t2h[i1 + k] = j1 + k

    word_spans = _word_spans(t_han)
    issues = []
    n_same = 0

    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            n_same += i2 - i1
            continue
        if tag == "replace":
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                ti, hi = i1 + k, j1 + k
                t, h = tchars[ti], hchars[hi]
                kind, detail = _phonetic_kind(t, h)
                item = {
                    "target_pos": ti, "target_char": t["char"],
                    "heard_char": h["char"], "kind": kind, "detail": detail,
                }
                if kind == "同音异形":
                    fix = (_try_homophone_fix(ti, tchars, hchars, t2h,
                                              word_spans)
                           if fix_homophones else None)
                    if fix:
                        word, heard = fix
                        item.update(level="信息",
                                    kind="ASR同音误写（词典回填）",
                                    detail="「%s」不成词、「%s」是主词典词，"
                                           "逐字同音 → 按目标词回填，不计发音偏误"
                                           % (heard, word),
                                    correction=word)
                    else:
                        item.update(level="待核", kind="同音异形",
                                    detail=detail + "；无法从读音区分是识别用字还是字形混淆")
                else:
                    item.update(level="待核",
                                detail=detail + "；可能是发音偏误，也可能是 ASR 误识，需人耳复核")
                issues.append(item)
            # 长度不等时的多出部分
            for k in range(n, i2 - i1):
                ti = i1 + k
                t = tchars[ti]
                issues.append({
                    "target_pos": ti, "target_char": t["char"], "heard_char": "",
                    "kind": "漏读", "level": "待核",
                    "detail": "原文「%s」（%s）在识别文本中没有对应字"
                              % (t["char"], t["pinyin"]),
                })
            for k in range(n, j2 - j1):
                hi = j1 + k
                h = hchars[hi]
                issues.append({
                    "target_pos": None, "target_char": "", "heard_char": h["char"],
                    "kind": "增读", "level": "待核",
                    "detail": "识别文本多出「%s」（%s），原文无对应字；"
                              "可能是多读，也可能是 ASR 插入" % (h["char"], h["pinyin"]),
                })
            continue
        if tag == "delete":       # 原文有、识别无
            span = "".join(tchars[k]["char"] for k in range(i1, i2))
            for k in range(i1, i2):
                issues.append({
                    "target_pos": k, "target_char": tchars[k]["char"],
                    "heard_char": "", "kind": "漏读", "level": "待核",
                    "detail": "原文「%s」在识别文本中没有对应字" % tchars[k]["char"],
                })
            if len(span) > 1:
                issues[-len(range(i1, i2))]["detail"] += "（连续漏读「%s」）" % span
            continue
        if tag == "insert":       # 识别有、原文无
            for k in range(j1, j2):
                h = hchars[k]
                issues.append({
                    "target_pos": None, "target_char": "", "heard_char": h["char"],
                    "kind": "增读", "level": "待核",
                    "detail": "识别文本多出「%s」（%s），原文无对应字；"
                              "可能是多读，也可能是 ASR 插入" % (h["char"], h["pinyin"]),
                })

    counts = {
        "target_chars": len(tchars), "asr_chars": len(hchars),
        "same": n_same,
        "asr_homophone_fixes": sum(
            1 for x in issues if x["kind"] == "ASR同音误写（词典回填）"),
        "candidates": sum(1 for x in issues if x["level"] == "待核"),
        "missed": sum(1 for x in issues if x["kind"] == "漏读"),
        "extra": sum(1 for x in issues if x["kind"] == "增读"),
    }
    return {
        "target": target, "asr": asr_text,
        "target_han": t_han, "asr_han": h_han,
        "issues": issues, "counts": counts,
    }


# ------------------------------------------------------- 3. 流利度（时间戳）
def is_han(ch):
    return len(ch) == 1 and "\u4e00" <= ch <= "\u9fff"


def compute_fluency(words):
    """按逐字时间戳算语音时长、语速（字/分钟）与停顿。"""
    items = sorted((w for w in words if is_han(w.word)), key=lambda w: w.start)
    if not items:
        return {"speech_sec": 0.0, "han_chars": 0, "rate_cpm": 0.0, "pauses": []}
    start, end = items[0].start, items[-1].end
    dur = max(0.01, end - start)
    pauses = []
    for a, b in zip(items, items[1:]):
        gap = b.start - a.end
        if gap >= PAUSE_GAP:
            pauses.append({"after": a.word, "at": round(a.end, 2),
                           "gap": round(gap, 2)})
    return {
        "start": round(start, 2), "end": round(end, 2),
        "speech_sec": round(dur, 2), "han_chars": len(items),
        "rate_cpm": round(len(items) / dur * 60.0, 1),
        "pauses": pauses,
    }


# ------------------------------------------------------------ 4. LLM 建议
def build_feedback_prompt(report):
    c = report["counts"]
    lines = [
        "目标文本：%s" % report["target"],
        "学生朗读的自动转写：%s" % report["asr"],
        "统计：原文 %d 字，识别 %d 字，逐字一致 %d 字；ASR 同音误写回填 %d 处；待核候选 %d 处（其中漏读 %d、增读 %d）。"
        % (c["target_chars"], c["asr_chars"], c["same"],
           c["asr_homophone_fixes"], c["candidates"], c["missed"], c["extra"]),
        "语速：约 %.1f 字/分钟；停顿（间隔≥0.35 秒）：%d 处%s"
        % (report["fluency"]["rate_cpm"], len(report["fluency"]["pauses"]),
           ("（" + "、".join("「%s」后 %.2f 秒" % (p["after"], p["gap"])
                            for p in report["fluency"]["pauses"]) + "）")
           if report["fluency"]["pauses"] else ""),
    ]
    if report["issues"]:
        lines.append("待核明细：")
        for x in report["issues"]:
            lines.append("- [%s] 原文「%s」→ 识别「%s」：%s"
                         % (x["kind"], x["target_char"] or "—",
                            x["heard_char"] or "—", x["detail"]))
    else:
        lines.append("待核明细：无。")
    lines.append(
        "你是国际中文教师。上面是自动筛查结果（ASR 可能有同音或近音误识，"
        "结果只作人工复核的线索）。请给出不超过 3 条教学提示，每条一句话、"
        "不超过 40 字，只针对最需要提醒学生的 1-2 个点；不要复述数据，不要打分。")
    return "\n".join(lines)


def llm_feedback(report):
    """调 DeepSeek 生成教师向建议；失败返回 (None, 原因)，不阻断诊断。"""
    sys.path.insert(0, os.path.join(ROOT, "week6"))
    try:
        from llm import LLM
        llm = LLM(verbose=False)
        text = llm.ask(build_feedback_prompt(report), prefer="api",
                       temperature=0.3, max_tokens=280)
        meta = "引擎=%s 模型=%s 用时 %.2fs 费用 %.6f 元" % (
            llm.last_engine, llm.last_stats.get("model", "?"),
            llm.last_elapsed, llm.last_stats.get("cost", 0.0))
        return text.strip(), meta
    except Exception as e:
        return None, "LLM 建议跳过：%s: %s" % (type(e).__name__, e)


# --------------------------------------------------------------- 5. 输出
def run_one(title, target, audio_path, use_llm=True):
    if not os.path.exists(audio_path):
        raise SystemExit("找不到音频：%s" % audio_path)
    asr_text, words, asr_sec = asr_with_words(audio_path)
    report = diagnose_text(target, asr_text)
    report["fluency"] = compute_fluency(words)
    report["asr_sec"] = round(asr_sec, 2)

    print("\n" + "=" * 68)
    print("[%s]" % title)
    print("目标文本：%s" % target)
    print("ASR 文本：%s" % asr_text)
    print("ASR 用时：%.2f s" % asr_sec)
    c = report["counts"]
    print("逐字比对：原文 %d 汉字 / 识别 %d 汉字 / 一致 %d 字"
          % (c["target_chars"], c["asr_chars"], c["same"]))
    if report["issues"]:
        print("异常明细：")
        for x in report["issues"]:
            t = x["target_char"] or "—"
            h = x["heard_char"] or "—"
            print("  · [%s｜%s] 「%s」→「%s」" % (x["level"], x["kind"], t, h))
            print("      %s" % x["detail"])
    else:
        print("异常明细：无（逐字一致）")
    f = report["fluency"]
    pause_txt = ("；停顿 %d 处：%s" % (
        len(f["pauses"]),
        "、".join("「%s」后 %.2f 秒" % (p["after"], p["gap"])
                  for p in f["pauses"]))) if f["pauses"] else "；停顿 0 处"
    print("流利度：语音 %.2f s / %d 字 / 语速 %.1f 字每分钟%s"
          % (f["speech_sec"], f["han_chars"], f["rate_cpm"], pause_txt))
    print("小结：ASR 同音误写回填 %d 处；疑似偏误/待核 %d 处（漏读 %d、增读 %d）"
          % (c["asr_homophone_fixes"], c["candidates"], c["missed"], c["extra"]))

    report["feedback"] = None
    if use_llm:
        fb, meta = llm_feedback(report)
        report["feedback"] = fb
        if fb:
            print("【教学建议】(%s)" % meta)
            print(fb)
        else:
            print("【教学建议】%s" % meta)
    print("提示：自动筛查只给复核线索，声调/漏读可能来自 ASR 误差，不直接作评分依据。")
    return report


def selftest():
    """不依赖音频的纯逻辑自测：验证分类与词典消歧的判定是否符合预期。"""
    r = diagnose_text("这道题的做法真是画龙点睛，老师一讲我就明白了。",
                      "这道题的做法真是话龙点睛,老师一讲我就明白了。")
    assert r["counts"]["asr_homophone_fixes"] == 1, r
    assert r["counts"]["candidates"] == 0, r
    assert any(x.get("correction") == "画龙点睛" for x in r["issues"]), r

    r = diagnose_text("我昨天去银行办了事情。", "我昨天去印行办了事情。")
    assert [x["kind"] for x in r["issues"]] == ["声调差异"], r
    assert r["issues"][0]["level"] == "待核", r

    r = diagnose_text("今天天气很好，我们去公园放风筝。", "今天天气,我们去公园放风筝。")
    assert [x["kind"] for x in r["issues"]].count("漏读") == 2, r

    r = diagnose_text("我们去公园放风筝。", "我们去公园放风证。")
    assert [x["kind"] for x in r["issues"]] == ["声调差异"], r

    print("selftest ok: 4 组断言全过（同音回填 / 声调差异 / 漏读 / 风筝-风证）")


def main():
    ap = argparse.ArgumentParser(description="朗读偏误诊断（三库组合链路）")
    ap.add_argument("--target", help="目标朗读文本")
    ap.add_argument("--audio", help="学生朗读音频路径（mp3/wav）")
    ap.add_argument("--no-llm", action="store_true", help="不调用 LLM 教学建议")
    ap.add_argument("--selftest", action="store_true", help="跑纯逻辑自测后退出")
    args = ap.parse_args()

    if args.selftest:
        selftest()
        return
    if args.target or args.audio:
        if not (args.target and args.audio):
            ap.error("--target 与 --audio 要同时给出")
        run_one("自定义文本", args.target, args.audio, use_llm=not args.no_llm)
        return

    missing = [c["audio"] for c in DEMO_CASES
               if not os.path.exists(os.path.join(DEMO_DIR, c["audio"]))]
    if missing:
        raise SystemExit("缺少演示音频 %s；先运行：python \"%s\""
                         % (missing, os.path.join(HERE, "make_demo_audio.py")))
    print("朗读偏误诊断演示：3 条自编文本 + SAPI 合成音，不含真实学生录音。")
    for case in DEMO_CASES:
        run_one("%s %s" % (case["id"], case["name"]), case["target"],
                os.path.join(DEMO_DIR, case["audio"]),
                use_llm=not args.no_llm)
        print("预期：%s" % case["expect"])


if __name__ == "__main__":
    main()
