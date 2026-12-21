# -*- coding: utf-8 -*-
"""W14 作业 4 受控评测与消融：裸文本 diff / 拼音比对 / 全链路（含 jieba 同音回填）。

口径说明：
  输入是「人工构造的 ASR 文本」——在正确句子上按类别注入一处改动，
  不是真实录音评测（真实录音只有 3 条 demo，样本不足以算指标）。
  三类对照：
    1) 裸文本 diff：difflib 直接在汉字序列上数差异字数；
    2) 仅拼音比对：diagnose_text(fix_homophones=False)，关掉 jieba 同音回填；
    3) 全链路：diagnose_text(fix_homophones=True)，三库组合默认行为。
  指标：报告为「差异 / 待核」的字数（越接近注入字数越准；对同音误写，
  ASR 的用字错误不应算到学生头上，因此理想值是 0）与分类正确条数。

用法：
    python eval_ablation.py
    python eval_ablation.py --selftest
"""
import difflib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pron_diagnose as pd  # noqa: E402

# cat 取值：同音误写 / 声调 / 声母 / 韵母 / 漏读 / 增读
CASES = [
    # ---- 同音误写（ASR 用字错，读音没变；理想：回填，不计偏误）----
    ("同音误写", "画龙点睛→话龙点睛", "这道题的做法真是画龙点睛，老师一讲我就明白了。",
     "这道题的做法真是话龙点睛，老师一讲我就明白了。"),
    ("同音误写", "风筝→风争", "今天天气很好，我们去公园放风筝。",
     "今天天气很好，我们去公园放风争。"),
    ("同音误写", "题目→提目", "这道题目很简单。", "这道提目很简单。"),
    ("同音误写", "公园→公圆", "我们去公园散步。", "我们去公圆散步。"),
    ("同音误写", "老师→老狮", "老师在教室里讲课。", "老狮在教室里讲课。"),
    ("同音误写", "认真→认珍", "他学习很认真。", "他学习很认珍。"),
    # ---- 声调差异（声母韵母同、调不同；理想：待核·声调差异）----
    ("声调", "银→印", "我昨天去银行办了事情。", "我昨天去印行办了事情。"),
    ("声调", "学→雪", "我们学校有大操场。", "我们雪校有大操场。"),
    ("声调", "中→重", "中国有很多名胜古迹。", "重国有很多名胜古迹。"),
    ("声调", "脑→闹", "妈妈买了一台电脑。", "妈妈买了一台电闹。"),
    ("声调", "汉→寒", "他的汉字写得很工整。", "他的寒字写得很工整。"),
    # ---- 声母差异（韵母同、声母不同；理想：待核·声母差异）----
    ("声母", "师→司", "老师在教室里讲课。", "老司在教室里讲课。"),
    ("声母", "空→东", "今天的天空很蓝。", "今天的天东很蓝。"),
    ("声母", "丽→记", "我的妈妈很美丽。", "我的妈妈很美记。"),
    ("声母", "兴→庆", "我今天很高兴。", "我今天很高庆。"),
    ("声母", "菜→台", "妈妈去超市买菜。", "妈妈去超市买台。"),
    # ---- 韵母差异（声母同、韵母不同；理想：待核·韵母差异）----
    ("韵母", "师→书", "老师对我们很好。", "老书对我们很好。"),
    ("韵母", "天→汤", "今天天气真好。", "今汤天气真好。"),
    ("韵母", "园→羊", "我们去公园散步。", "我们去公羊散步。"),
    ("韵母", "白→办", "老师讲得很明白。", "老师讲得很明办。"),
    ("韵母", "文→王", "我的语文成绩很好。", "我的语王成绩很好。"),
    # ---- 漏读（识别文本少字；理想：待核·漏读）----
    ("漏读", "漏「很好」", "今天天气很好，我们去公园放风筝。", "今天天气，我们去公园放风筝。"),
    ("漏读", "漏「真」", "这道题的做法真是画龙点睛。", "这道题的做法是画龙点睛。"),
    ("漏读", "漏「在」", "我最喜欢在图书馆看书。", "我最喜欢图书馆看书。"),
    ("漏读", "漏「认真」", "同学们都认真完成了今天的作业。", "同学们都完成了今天的作业。"),
    ("漏读", "漏「六点」", "他每天早上六点起床跑步。", "他每天早上起床跑步。"),
    # ---- 增读（识别文本多字；理想：待核·增读）----
    ("增读", "加「学校」", "我今天去图书馆了。", "我今天去学校图书馆了。"),
    ("增读", "加「今天」", "妈妈做的饭很好吃。", "妈妈今天做的饭很好吃。"),
    ("增读", "加「非常」", "他喜欢踢足球。", "他非常喜欢踢足球。"),
    ("增读", "加「可能」", "明天会下雨。", "明天可能会下雨。"),
    ("增读", "加「自己的」", "我们在教室里上课。", "我们在自己的教室里上课。"),
]

EXPECT_KIND = {"声调": "声调差异", "声母": "声母差异", "韵母": "韵母差异",
               "漏读": "漏读", "增读": "增读"}
CAT_ORDER = ["同音误写", "声调", "声母", "韵母", "漏读", "增读"]


def bare_diff_chars(target, asr):
    """裸文本口径：汉字序列上 difflib 的非 equal 段，按字数计。"""
    t = [c["char"] for c in pd.han_seq(target)]
    h = [c["char"] for c in pd.han_seq(asr)]
    sm = difflib.SequenceMatcher(None, t, h, autojunk=False)
    return sum(max(i2 - i1, j2 - j1)
               for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")


def evaluate():
    rows = []
    for cat, label, target, asr in CASES:
        bare = bare_diff_chars(target, asr)
        r_phon = pd.diagnose_text(target, asr, fix_homophones=False)
        r_full = pd.diagnose_text(target, asr, fix_homophones=True)
        phon = r_phon["counts"]["candidates"]
        full = r_full["counts"]["candidates"]
        fixes = r_full["counts"]["asr_homophone_fixes"]
        kinds = [x["kind"] for x in r_full["issues"]]
        if cat == "同音误写":
            ok = (fixes == 1 and full == 0)
        else:
            exp = EXPECT_KIND[cat]
            ok = len(kinds) >= 1 and all(k == exp for k in kinds)
        rows.append({"cat": cat, "label": label, "target": target,
                     "asr": asr, "bare": bare, "phon": phon, "full": full,
                     "fixes": fixes, "kinds": kinds, "ok": ok})
    return rows


def print_report(rows):
    print("受控评测与消融：31 条自编句子，单点注入 6 类改动（输入为人工构造的 ASR 文本，非真实录音）")
    print("口径：裸文本 diff / 仅拼音比对（关 jieba 回填）/ 全链路（三库默认）")
    print("指标：报告为差异或待核的字数；同音误写理想值为 0（回填不计偏误）")
    print("=" * 96)
    print("明细：")
    print("%-8s %-18s %6s %6s %6s %6s  %-5s %s" % (
        "类别", "注入", "裸文本", "仅拼音", "全链路", "回填", "分类", "全链路输出 kind"))
    for r in rows:
        print("%-8s %-18s %6d %6d %6d %6d  %-5s %s" % (
            r["cat"], r["label"], r["bare"], r["phon"], r["full"],
            r["fixes"], "对" if r["ok"] else "错",
            ",".join(r["kinds"]) or "—"))
    print("-" * 96)
    print("汇总：")
    print("%-8s %4s %12s %12s %12s %10s %8s" % (
        "类别", "条数", "裸文本差异字", "仅拼音待核字", "全链路待核字", "全链路回填", "分类正确"))
    for cat in CAT_ORDER:
        rs = [r for r in rows if r["cat"] == cat]
        print("%-8s %4d %12d %12d %12d %10d %6d/%d" % (
            cat, len(rs), sum(r["bare"] for r in rs), sum(r["phon"] for r in rs),
            sum(r["full"] for r in rs), sum(r["fixes"] for r in rs),
            sum(1 for r in rs if r["ok"]), len(rs)))
    print("%-8s %4d %12d %12d %12d %10d %6d/%d" % (
        "合计", len(rows), sum(r["bare"] for r in rows), sum(r["phon"] for r in rows),
        sum(r["full"] for r in rows), sum(r["fixes"] for r in rows),
        sum(1 for r in rows if r["ok"]), len(rows)))

    h = [r for r in rows if r["cat"] == "同音误写"]
    o = [r for r in rows if r["cat"] != "同音误写"]
    print("-" * 96)
    print("小结：")
    print("- 同音误写 %d 处：裸文本口径 %d/%d 被报为差异（假阳性）；仅拼音口径 %d/%d 只能标"
          "「同音异形·待核」；全链路回填 %d/%d，待核 %d 处（假阳性清零）。" % (
              len(h), sum(1 for r in h if r["bare"] > 0), len(h),
              sum(1 for r in h if r["phon"] > 0), len(h),
              sum(1 for r in h if r["fixes"] == 1), len(h),
              sum(r["full"] for r in h)))
    print("- 其余 %d 条：三种口径均检出（裸文本 %d/%d、仅拼音 %d/%d、全链路 %d/%d）；"
          "只有全链路给出逐类归因，%d/%d 分类正确。" % (
              len(o),
              sum(1 for r in o if r["bare"] > 0), len(o),
              sum(1 for r in o if r["phon"] > 0), len(o),
              sum(1 for r in o if r["full"] > 0), len(o),
              sum(1 for r in o if r["ok"]), len(o)))
    print("- 结论：三库组合的增量在两处——jieba 同音回填把 ASR 用字错误从偏误里摘出去"
          "（%d/%d 假阳性归零）；pypinyin 声韵调把笼统的「不一样」拆成可复核的类别。" % (
              sum(1 for r in h if r["fixes"] == 1), len(h)))


def selftest(rows):
    bad = [r for r in rows if not r["ok"]]
    assert not bad, ["分类/回填不符预期", [(r["cat"], r["label"], r["kinds"]) for r in bad]]
    h = [r for r in rows if r["cat"] == "同音误写"]
    assert all(r["full"] == 0 and r["fixes"] == 1 for r in h), h
    assert all(r["bare"] > 0 for r in h), h
    assert len(rows) == 31, len(rows)
    print("selftest ok: 31 条用例分类/回填全部符合预期（同音 6/6 回填零待核，其余 25/25 分类正确）")


def main():
    rows = evaluate()
    if "--selftest" in sys.argv:
        selftest(rows)
        return
    print_report(rows)


if __name__ == "__main__":
    main()
