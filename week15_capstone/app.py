# -*- coding: utf-8 -*-
"""华文小助手 · Capstone v2.0 —— Streamlit 单页入口（W15/W16 收官）。

把一学期的产出装进一个能现场演示的页面（四个标签页）：
    ① 问答（W8）：W7 检索 data/ 语料 + W6 双引擎，带出处；
    ② 备课（W11）：4 步 Plan-then-Execute 备课单（带注入防护）；
    ③ 多模态（W14）：看图写话（deepseek-flash）+ 语音转写/流利度点评（本地 Whisper）；
    ④ 朗读诊断（W14 作业 4，三库组合）：faster-whisper 逐字时间 + pypinyin 声韵调
       + jieba 词典同音回填 → 逐字待核表 + 语速停顿 + 可选 DeepSeek 教学建议。
       —— 这是 11.5「+5 带进 Capstone」的接入口，补的短板见 README。

运行：
    streamlit run week15_capstone/app.py
依赖见 week15_capstone/requirements.txt；密钥读根目录 .env 的 DEEPSEEK_API_KEY。
隐私：音频只在本机转写（Whisper），不上传；发往 DeepSeek 的只有文本请求（问答/备课/点评）
      与图片请求（看图写话，演示图为自绘）；ASR 走本地 models/whisper/（已 .gitignore）。
"""
import contextlib
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import weekpath  # noqa: E402  让跨周 import 生效 + 加载 .env

weekpath.load_env()

DIAG_DIR = os.path.join(ROOT, "week14_多模态", "作业4_朗读偏误诊断")
if DIAG_DIR not in sys.path:
    sys.path.insert(0, DIAG_DIR)

import streamlit as st  # noqa: E402

st.set_page_config(page_title="华文小助手 · Capstone v2.0", layout="wide")

DEMO_CASES = [
    {"name": "A 正确朗读（21 字，无待核）", "audio": "A_正确朗读.mp3",
     "target": "这道题的做法真是画龙点睛，老师一讲我就明白了。"},
    {"name": "B 声调偏误（银行→印行，待核）", "audio": "B_声调偏误.mp3",
     "target": "我昨天去银行办了事情。"},
    {"name": "C 漏读 + 同音回填（漏「很好」/ 筝→箏）", "audio": "C_漏读.mp3",
     "target": "今天天气很好，我们去公园放风筝。"},
]


@st.cache_resource
def get_llm():
    """W6 双引擎；网页端默认 prefer='api'（本机 Ollama 未启动时也能答）。"""
    from llm import LLM
    return LLM(verbose=False)


def _key_ready():
    return bool(os.getenv("DEEPSEEK_API_KEY"))


with st.sidebar:
    st.title("华文小助手")
    st.caption("Capstone v2.0 · 单页演示入口")
    st.markdown("**运行状态**")
    st.write("DEEPSEEK_API_KEY：%s" % ("已配置（.env）" if _key_ready() else "未配置（云端功能不可用）"))
    st.write("ASR：本地 faster-whisper small（CPU int8）")
    st.write("问答 RAG：本地 Ollama nomic-embed-text")
    st.divider()
    st.caption("音频只在本机转写、不上传；发往 DeepSeek 的只有文本/图片请求；演示素材为自绘简笔画 + SAPI 合成音频，不含真实学生数据。")

t_qa, t_plan, t_mm, t_diag = st.tabs(
    ["① 问答（W8）", "② 备课（W11）", "③ 多模态（W14）", "④ 朗读诊断（W14 作业 4）"])

# ------------------------------------------------------------------ ① 问答
with t_qa:
    st.subheader("学科问答（检索知识库 + 双引擎）")
    st.caption("复用 `week8/assistant_v1.py`：W7 检索 `data/等级标准节选.txt` → W6 双引擎回答，带出处。")
    q = st.text_input("问题", value="中等阶段要掌握多少词语、汉字和语法点？", key="qa_q")
    col1, col2 = st.columns(2)
    use_rag = col1.checkbox("检索知识库 RAG（需要本地 Ollama 嵌入服务）", value=True, key="qa_rag")
    prefer = col2.radio("优先引擎", ["api", "local"], index=0, horizontal=True, key="qa_prefer")
    if st.button("提问", key="qa_btn", type="primary"):
        with st.spinner("回答中…"):
            from assistant_v1 import answer
            out = None
            try:
                out = answer(q, use_rag=use_rag, prefer=prefer)
            except Exception as e:
                if use_rag:
                    st.warning("检索失败（%s: %s），已退回不检索直接回答。"
                               "要启用 RAG 请先运行 `ollama serve` 并 `ollama pull nomic-embed-text`。"
                               % (type(e).__name__, str(e)[:60]))
                    try:
                        out = answer(q, use_rag=False, prefer=prefer)
                    except Exception as e2:
                        st.error("调用失败：%s: %s" % (type(e2).__name__, str(e2)[:120]))
                else:
                    st.error("调用失败：%s: %s" % (type(e).__name__, str(e)[:120]))
            if out:
                st.markdown(out)

# ------------------------------------------------------------------ ② 备课
with t_plan:
    st.subheader("备课智能体（4 步 Plan-then-Execute）")
    st.caption("复用 `week11_智能体/planner_agent.py`：定教学要点 / 教学目标 / 教案框架 / "
               "配 3 道练习，带注入防护。")
    lesson = st.text_input("课文 / 主题", value="愚公移山", key="plan_lesson")
    st.caption("网页端为单次演示不弹终端确认；交互式计划审阅与留痕见 "
               "`week11_智能体/课后作业2_计划审阅.md`。")
    if st.button("生成备课单", key="plan_btn", type="primary"):
        with st.spinner("4 步备课中（DeepSeek，约 10–30 秒）…"):
            from planner_agent import planner_agent
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    text = planner_agent(lesson, auto_confirm=True, review=False, prefer="api")
                st.markdown(text)
            except Exception as e:
                st.error("生成失败：%s: %s" % (type(e).__name__, str(e)[:120]))

# --------------------------------------------------------------- ③ 多模态
with t_mm:
    st.subheader("看图写话（deepseek-flash）")
    pic = weekpath.data_path("pic1.jpg")
    st.caption("素材：`data/pic1.jpg`（自绘简笔画，非真实学生照片）")
    if st.button("看图出题（1 张图 + 3 条评分要点）", key="mm_pic_btn", type="primary"):
        with st.spinner("调用视觉模型…"):
            try:
                from multimodal import image_to_exercise
                st.markdown(image_to_exercise(pic))
            except Exception as e:
                st.error("图像链路失败：%s: %s" % (type(e).__name__, str(e)[:120]))
    st.divider()
    st.subheader("语音转写 + 流利度点评（本地 Whisper）")
    audio = weekpath.data_path("student_speech.mp3")
    st.caption("素材：`data/student_speech.mp3`（SAPI 合成自编文本，不含真人声纹）")
    if st.button("转写并点评", key="mm_asr_btn", type="primary"):
        with st.spinner("本地转写 + 点评…"):
            try:
                from multimodal import speech_to_text
                text = speech_to_text(audio)
                st.markdown("**转写文本**\n\n" + text)
                fb = get_llm().ask("请按口语流利度框架点评这段转写文本：\n" + text, prefer="api")
                st.markdown("**流利度点评**\n\n" + fb)
            except Exception as e:
                st.error("语音链路失败：%s: %s" % (type(e).__name__, str(e)[:120]))

# ----------------------------------------------------------- ④ 朗读诊断
with t_diag:
    st.subheader("朗读偏误诊断（faster-whisper + pypinyin + jieba 三库组合）")
    st.caption("教师课后复核线索，不是自动评分；待核项须人耳确认。链路见 "
               "`week14_多模态/作业4_朗读偏误诊断/README.md`。")

    def _sync_diag_target():
        """切换演示用例时把目标文本同步到文本框（否则 session_state 会锁住旧值）。"""
        cur = next((c for c in DEMO_CASES
                    if c["name"] == st.session_state.get("diag_case")), DEMO_CASES[1])
        st.session_state["diag_target"] = cur["target"]

    choice = st.selectbox("演示用例（自编文本 + SAPI 合成音）",
                          [c["name"] for c in DEMO_CASES], index=1,
                          key="diag_case", on_change=_sync_diag_target)
    case = next(c for c in DEMO_CASES if c["name"] == choice)
    if "diag_target" not in st.session_state:
        st.session_state["diag_target"] = case["target"]
    target = st.text_area("目标朗读文本", key="diag_target")
    up = st.file_uploader("或上传自录音频（mp3/wav，自编或已脱敏）",
                          type=["mp3", "wav"], key="diag_up")
    use_llm = st.checkbox("附带 DeepSeek 教学建议（可选）", value=False, key="diag_llm")
    if st.button("开始诊断", key="diag_btn", type="primary"):
        with st.spinner("ASR + 逐字比对 + 流利度…"):
            tmp_path = None
            try:
                if up is not None:
                    suffix = os.path.splitext(up.name)[1] or ".mp3"
                    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                    tmp.write(up.getbuffer())
                    tmp.close()
                    tmp_path = tmp.name
                    audio_path = tmp_path
                else:
                    audio_path = os.path.join(DIAG_DIR, "demo_audio", case["audio"])
                from pron_diagnose import (asr_with_words, compute_fluency,
                                           diagnose_text)
                asr_text, words, asr_sec = asr_with_words(audio_path)
                rep = diagnose_text(target, asr_text)
                rep["fluency"] = compute_fluency(words)
                st.markdown("**ASR 文本**：%s（%.2f s）" % (asr_text, asr_sec))
                c = rep["counts"]
                st.write("逐字比对：原文 %d 字 / 识别 %d 字 / 一致 %d 字；"
                         "ASR 同音回填 %d 处；待核 %d 处（漏读 %d、增读 %d）"
                         % (c["target_chars"], c["asr_chars"], c["same"],
                            c["asr_homophone_fixes"], c["candidates"],
                            c["missed"], c["extra"]))
                # W13「形象」复用：待核 0 处用「正确/鼓励」表情，有待核用「讲解」表情
                # （自绘 SVG，只做人读提示，不改变判定与分数）
                face = "correct.svg" if c["candidates"] == 0 else "explain.svg"
                face_path = os.path.join(ROOT, "week13_小游戏", "faces", face)
                if os.path.exists(face_path):
                    with open(face_path, encoding="utf-8") as fh:
                        face_svg = fh.read()
                    hint = ("逐字一致（0 处待核）" if c["candidates"] == 0
                            else "有 %d 处待核，请人耳复核" % c["candidates"])
                    st.markdown(
                        "<div style='display:flex;align-items:center;gap:8px'>%s"
                        "<span style='font-size:0.9em'>W13 表情复用：%s</span></div>"
                        % (face_svg, hint),
                        unsafe_allow_html=True)
                if rep["issues"]:
                    rows = [{
                        "级别": x["level"], "类别": x["kind"],
                        "原文": x["target_char"] or "—",
                        "识别": x["heard_char"] or "—",
                        "说明": x["detail"],
                    } for x in rep["issues"]]
                    st.dataframe(rows)
                else:
                    st.success("逐字一致，无待核项。")
                f = rep["fluency"]
                pause_txt = ("；停顿 %d 处：%s" % (
                    len(f["pauses"]),
                    "、".join("「%s」后 %.2f 秒" % (p["after"], p["gap"])
                              for p in f["pauses"]))) if f["pauses"] else "；停顿 0 处"
                st.write("流利度：语音 %.2f s / %d 字 / 语速 %.1f 字每分钟%s"
                         % (f["speech_sec"], f["han_chars"], f["rate_cpm"], pause_txt))
                if use_llm:
                    from pron_diagnose import llm_feedback
                    fb, meta = llm_feedback(rep)
                    if fb:
                        st.markdown("**教学建议**\n\n" + fb)
                        st.caption(meta)
                    else:
                        st.info(meta)
            except SystemExit as e:
                st.error("库改造缺失：%s" % e)
            except Exception as e:
                st.error("诊断失败：%s: %s" % (type(e).__name__, str(e)[:120]))
            finally:
                if tmp_path:
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
