# -*- coding: utf-8 -*-
"""Capstone 页面自检（Streamlit AppTest）：不开浏览器也能验证四页签。

用法（在仓库根目录）：
    python week15_capstone/_selftest_app.py            # 仅渲染：检查四页签与控件
    python week15_capstone/_selftest_app.py --live     # 真实点击五个按钮（调 DeepSeek / 本地 Whisper / Ollama）

依赖：streamlit>=1.30（自带 streamlit.testing.v1.AppTest）；--live 需能联网调 DeepSeek，
      问答 RAG 需本地 `ollama serve` + nomic-embed-text，口语诊断需 models/whisper/ 已有 small。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from streamlit.testing.v1 import AppTest  # noqa: E402

APP = os.path.join(HERE, "app.py")


def find(elements, key):
    for e in elements:
        if getattr(e, "key", None) == key:
            return e
    raise AssertionError("找不到控件 key=%r" % key)


def state(at, label):
    ex = [str(e.value)[:300] for e in at.exception]
    err = [e.value for e in at.error]
    warn = [w.value for w in at.warning]
    print("  [%s] exception=%d error=%d warning=%d" % (label, len(ex), len(err), len(warn)))
    for x in ex:
        print("    EXC:", x)
    for x in err:
        print("    ERR:", x[:200])
    for x in warn:
        print("    WARN:", x[:160])
    assert not ex and not err, label
    return err, warn


def texts(at):
    return [m.value for m in at.markdown if (m.value or "").strip()]


def main():
    live = "--live" in sys.argv
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    print("== 渲染检查")
    print("tabs:", [t.label for t in at.tabs])
    assert len(at.tabs) == 4, at.tabs
    state(at, "render")
    print("widgets: buttons=%s selectbox=%s text_area=%s" % (
        [w.key for w in at.button], [w.key for w in at.selectbox],
        [w.key for w in at.text_area]))
    if not live:
        print("selftest ok: 四页签渲染无异常（加 --live 才真调 API）")
        return

    # ① 问答（RAG + 双引擎）
    print("== ① 问答")
    find(at.text_input, "qa_q").input("中等阶段要掌握多少词语、汉字和语法点？")
    find(at.button, "qa_btn").click()
    at.run()
    state(at, "qa")
    t = [x for x in texts(at) if "出处" in x or "中等" in x]
    assert t, "问答无输出"
    print("  QA 输出（节选）:\n" + t[-1][:500])

    # ② 备课
    print("== ② 备课")
    find(at.text_input, "plan_lesson").input("愚公移山")
    find(at.button, "plan_btn").click()
    at.run()
    state(at, "plan")
    t = texts(at)
    assert any("教学" in x or "愚公" in x for x in t), "备课无输出"
    out = [x for x in t if len(x) > 80][-1]
    print("  备课输出（节选）:\n" + out[:500])

    # ③ 多模态：看图 + 语音
    print("== ③ 看图写话")
    find(at.button, "mm_pic_btn").click()
    at.run()
    state(at, "pic")
    t = texts(at)
    assert any("看图" in x or "题目" in x or "评分" in x for x in t), "看图无输出"
    print("  看图输出（节选）:\n" + [x for x in t if len(x) > 60][-1][:400])

    print("== ③ 语音转写 + 点评")
    find(at.button, "mm_asr_btn").click()
    at.run()
    state(at, "asr")
    t = texts(at)
    assert any("转写文本" in x for x in t), "语音无输出"
    print("  语音输出（节选）:\n" + " | ".join(
        x[:200] for x in t if "转写文本" in x or "流利度点评" in x))

    # ④ 朗读诊断：B 声调偏误（带 LLM 建议）
    print("== ④ 朗读诊断 B（声调偏误）")
    find(at.selectbox, "diag_case").select("B 声调偏误（银行→印行，待核）")
    at.run()
    find(at.checkbox, "diag_llm").check()
    at.run()
    find(at.button, "diag_btn").click()
    at.run()
    state(at, "diag_B")
    df = at.dataframe[0].value if at.dataframe else None
    assert df is not None and len(df) >= 1, "诊断无结果表"
    kinds_b = list(df["类别"])
    print("  诊断表:", df.to_dict("records"))
    t = [x for x in texts(at) if "ASR 文本" in x or "逐字比对" in x
         or "流利度" in x or "教学建议" in x]
    print("  文本:", " | ".join(x[:220] for x in t))
    assert "声调差异" in kinds_b, kinds_b
    assert any("教学建议" in x for x in texts(at)), "缺 LLM 教学建议"

    # ④ 朗读诊断：C 漏读 + 同音回填
    print("== ④ 朗读诊断 C（漏读 + 同音回填）")
    find(at.selectbox, "diag_case").select("C 漏读 + 同音回填（漏「很好」/ 筝→箏）")
    at.run()
    find(at.button, "diag_btn").click()
    at.run()
    state(at, "diag_C")
    df = at.dataframe[0].value if at.dataframe else None
    kinds_c = list(df["类别"]) if df is not None else []
    all_txt = " | ".join(texts(at))
    print("  诊断表:", df.to_dict("records") if df is not None else None)
    print("  文本:", " | ".join(x[:220] for x in texts(at)
                              if "ASR 文本" in x or "逐字比对" in x or "流利度" in x))
    assert "漏读" in kinds_c, kinds_c
    assert "ASR同音误写（词典回填）" in kinds_c, kinds_c
    assert "回填 1 处" in all_txt, all_txt[:300]

    print("selftest ok: 四页签真实点击全过（问答/备课/看图/语音/诊断B/诊断C）")


if __name__ == "__main__":
    main()
