# -*- coding: utf-8 -*-
"""自动录屏生成 5 分钟演示视频：SAPI 旁白 + Playwright 实点 Streamlit 四页签 → MP4。

流程（全自动，无需人工录屏）：
  1. 用本机 SAPI（Microsoft Huihui Desktop）逐段合成旁白 wav，量出每段时长；
  2. 起 streamlit（127.0.0.1:<port>）→ Playwright 驱动本机 Chrome 无头，
     真实点击四页签与按钮（问答 / 备课 / 看图 / 语音 / 朗读诊断 B→C），
     同时用 record_video 录屏；每段旁白起点记 monotonic 时间；
  3. 退出浏览器后把 webm 转 H.264 MP4，按录屏时间轴把旁白混进 AAC 音轨，
     裁掉页面加载前的空白段；
  4. 产物写入 week15_capstone/demo_video/：
       华文小助手_5分钟演示.mp4、旁白稿.md、录制日志.txt

前置（缺一不可）：
  - pip install playwright av pyttsx3（本机已有）；
  - python -m playwright install ffmpeg（Playwright 录屏依赖它自带 ffmpeg）；
  - 仓库根 .env 的 DEEPSEEK_API_KEY；本机 Ollama 已 serve 且有 nomic-embed-text（① 问答 RAG）；
  - models/whisper/ 已下载 faster-whisper small（③ 语音与 ④ 朗读诊断用）；
  - 本机装有 Chrome（可用环境变量 CHROME_PATH 指定）。

运行：
    python week15_capstone/make_demo_video.py            # 一键：合成旁白 + 录屏 + 封装
    python week15_capstone/make_demo_video.py --tts-only # 只试旁白时长，不录屏
分步（本机被中断后不用从头重跑）：
    python week15_capstone/make_demo_video.py --make-tts DIR          # ① 只合成九段旁白
    python week15_capstone/make_demo_video.py --tts-dir DIR --work-dir WORK --record-only  # ② 只录屏，写 meta.json
    python week15_capstone/make_demo_video.py --tts-dir DIR --work-dir WORK --mux-only     # ③ 只封装 MP4
时间轴：Playwright 的 webm 容器尾部会比录屏墙钟多出十几秒缓冲，但帧时间戳与录屏 1:1，
因此不按容器时长缩放（factor=1.0），只裁掉片头空白与 t_close 之后的尾帧。
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import warnings
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import weekpath  # noqa: E402  数据路径 / .env / sys.path 跨周

weekpath.load_env()

PY = sys.executable
VIEW_W, VIEW_H = 1280, 800
TTS_RATE = 172
DEFAULT_PORT = 8775
CHROME_CANDIDATES = [
    os.getenv("CHROME_PATH") or "",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]

# ----------------------------------------------------------------- 旁白（与路演脚本一致）
# 每段：(key, 标题, 念白文本, 画面动作由 record() 里按 key 执行)
NARRATION = [
    ("s1", "开场 · 定位",
     "华文小助手，是我这学期十四个模块作业装进的一个单页：检索问答、四步备课、看图写话、口语转写，"
     "外加一条朗读偏误诊断。给国际中文教师课后用，不是自动评分器。"),
    ("s2", "① 问答（W8）",
     "这一页是第八周的助手一点零：第七周把课程语料切块进知识库，第六周做了本地与云端双引擎，"
     "本地服务不可用时会自动切到云端。回答末尾带出处，资料里没有的会如实说没有。"),
    ("s3", "② 备课（W11）",
     "第十一周的先计划后执行：先出四步计划，教学要点、教学目标、教案框架、三道练习；"
     "带注入防护，资料里夹带的指令不会被执行。网页端为了单次演示默认跳过终端确认，"
     "交互式审阅的留痕在第十一周的作业二里。"),
    ("s4", "③ 多模态 · 看图",
     "第十四周给助手装了眼睛和耳朵：图片交给云端视觉模型，关闭思考模式才拿得到正文；"
     "它给出练习题和三条评分要点，素材是我自绘的简笔画。"),
    ("s5", "③ 多模态 · 语音",
     "语音转写在本地完成，不把音频传到任何云端；转写之后再交给 DeepSeek，按流利度框架点评："
     "语速、连贯、词汇和语法各看一遍。"),
    ("s6", "④ 朗读诊断 · B 声调",
     "这是作业四，三库组合：语音识别给逐字时间，拼音库拆声韵调，分词库判断哪边成词。"
     "第二个用例里，学生把银行的银读成印，同声母、同韵母，只差声调，标为待核。"),
    ("s7", "④ 朗读诊断 · C 漏读",
     "第三个用例漏读了很好两个字；同时语音识别把筝写成了繁体，"
     "词典判定风筝是词、繁体写法不是，于是回填，不算学生读错。下面还有语速、停顿和流利度。"),
    ("s8", "可信度 · 证据",
     "可信度三点：三处库源码补丁，一百零四行，按许可证回馈上游，补丁脚本幂等可复现；"
     "三十一条受控消融全部分类正确，同音误写六条全部回填，假阳性清零；"
     "限制也写清楚，声调差异只标待核，必须人耳复核。"),
    ("s9", "边界与隐私",
     "边界：音频只在本地转写、不上传；发往云端的只有文本和图片请求；"
     "演示音频是合成音，图片是自绘，没有真实学生数据。"),
]

# 证据页 / 边界页：录屏里的静态展示页（脚本内生成，保证可复跑）
SLIDE_CSS = """
*{box-sizing:border-box}
body{margin:0;font-family:'Microsoft YaHei','PingFang SC',sans-serif;background:#f6f8fa;color:#1f2328;
     padding:44px 64px}
h1{font-size:36px;margin:0 0 8px;letter-spacing:.5px}
.sub{font-size:18px;color:#57606a;margin-bottom:26px}
.card{background:#fff;border:1px solid #d0d7de;border-radius:12px;padding:18px 26px;margin-bottom:16px}
.card h2{font-size:24px;margin:0 0 8px;color:#0b4f9c;font-weight:700}
.card h2 .tag{display:inline-block;min-width:30px;text-align:center;background:#dbeafe;color:#0b4f9c;
     border-radius:6px;padding:2px 8px;font-size:19px;margin-right:10px}
.card p{font-size:21px;line-height:1.6;margin:0;color:#24292f}
.card p em{font-style:normal;color:#b42318;font-weight:700}
.foot{position:fixed;left:64px;bottom:22px;font-size:15px;color:#8c959f}
"""

EVIDENCE_HTML = ("<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><style>" + SLIDE_CSS + "</style></head><body>"
    "<h1>凭什么可信：三点可核对的证据</h1>"
    "<div class='sub'>数字全部来自仓库内已存日志，可复跑核对（评测日志_消融.txt / apply_patches.py --check）</div>"
    "<div class='card'><h2><span class='tag'>1</span>三处库源码补丁（+104 / −3 行，MIT 回馈上游）</h2>"
    "<p>faster-whisper 拆词 · pypinyin 逐字拼音对齐 · jieba 成词判定；<br>"
    "patches/apply_patches.py 幂等，重装库后一键重打，自检输出 verify ok</p></div>"
    "<div class='card'><h2><span class='tag'>2</span>31 条受控消融：分类正确 31 / 31</h2>"
    "<p>同音误写 6 条：裸文本误报 6/6 → 仅拼音标待核 6/6 → 全链路词典回填 6/6、<em>假阳性清零</em><br>"
    "其余 25 条（声调/声母/韵母/漏读/增读）：三种口径均检出，全链路逐类归因 25/25</p></div>"
    "<div class='card'><h2><span class='tag'>3</span>限制也写清楚</h2>"
    "<p>声调差异与漏读只标「待核」，必须人耳复核；F0 声学证据实测不稳，已放弃、不写进结果</p></div>"
    "<div class='foot'>华文小助手 · Capstone v2.0 · 自动录屏（make_demo_video.py）</div></body></html>")

BOUNDARY_HTML = ("<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><style>" + SLIDE_CSS + "</style></head><body>"
    "<h1>边界与隐私</h1>"
    "<div class='sub'>能做什么、不能做什么，一次说清</div>"
    "<div class='card'><h2>素材与数据流向</h2>"
    "<p>演示音频为 SAPI 合成（自编文本）、图片为自绘，<em>没有真实学生录音/照片</em>；<br>"
    "音频只在本机转写、不上传；问答检索用本机 Ollama 嵌入；发往 DeepSeek 的只有文本与图片请求</p></div>"
    "<div class='card'><h2>定位</h2>"
    "<p>给教师课后复核的线索与证据：逐字待核表 + 语速停顿 + 可选教学建议；<br>"
    "<em>不是自动评分器</em>，不进学生成绩，声调/漏读项须人耳确认</p></div>"
    "<div class='card'><h2>怎么复跑</h2>"
    "<p>ollama serve → streamlit run week15_capstone/app.py<br>"
    "本视频由 make_demo_video.py 自动录制：四页签真实点击 + 本机旁白合成 + 时间轴对齐</p></div>"
    "<div class='foot'>华文小助手 · Capstone v2.0 · 自动录屏（make_demo_video.py）</div></body></html>")


class Log:
    def __init__(self):
        self.lines = []

    def __call__(self, msg):
        s = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
        print(s, flush=True)
        self.lines.append(s)


def find_chrome():
    for c in CHROME_CANDIDATES:
        if c and os.path.exists(c):
            return c
    raise SystemExit("找不到 Chrome，请设环境变量 CHROME_PATH")


def ensure_playwright_ffmpeg():
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright")
    if os.path.isdir(base) and any(n.startswith("ffmpeg") for n in os.listdir(base)):
        return
    raise SystemExit("缺少 Playwright 录屏用 ffmpeg：先运行 `python -m playwright install ffmpeg`")


def check_prereqs(log):
    chrome = find_chrome()
    ensure_playwright_ffmpeg()
    log("Chrome: %s" % chrome)
    key = os.getenv("DEEPSEEK_API_KEY")
    log("DEEPSEEK_API_KEY: %s" % ("已配置（%d 字符，不打印）" % len(key) if key else "未配置！"))
    if not key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY（根目录 .env）")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        tags = opener.open("http://127.0.0.1:11434/api/tags", timeout=4).read().decode("utf-8", "replace")
        if "nomic-embed-text" not in tags:
            raise SystemExit("Ollama 里没有 nomic-embed-text，先 `ollama pull nomic-embed-text`")
        log("Ollama: 在线，nomic-embed-text 已就绪")
        # 预热嵌入模型（不预热时首次 RAG 查询要等模型加载，录像里会长时间转圈）
        t = time.time()
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/embed",
            data=json.dumps({"model": "nomic-embed-text", "input": "预热嵌入模型"}).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        opener.open(req, timeout=120).read()
        log("Ollama 嵌入预热 %.2fs" % (time.time() - t))
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        raise SystemExit("Ollama 不可用（%s）：先 `ollama serve`（① 问答 RAG 需要）" % e)
    wdir = os.path.join(ROOT, "models", "whisper")
    log("Whisper 模型目录: %s（%s）" % (wdir, "存在" if os.path.isdir(wdir) else "缺失，③④ 首次会尝试下载"))
    return chrome


# ------------------------------------------------------------------ 1) 旁白合成
def tts_one(key, wav_path, rate=TTS_RATE):
    """子进程入口：用 SAPI 合成一段旁白（每段独立进程，避免连续建引擎时 SAPI 偶发卡死/崩溃）。"""
    import pyttsx3

    text = dict((k, t) for k, _, t in NARRATION)[key]
    engine = pyttsx3.init()
    for v in engine.getProperty("voices"):
        if "Huihui" in v.name or "ZH-CN" in str(getattr(v, "languages", "")):
            engine.setProperty("voice", v.id)
            break
    engine.setProperty("rate", rate)
    engine.save_to_file(text, wav_path)
    engine.runAndWait()
    return 0


def tts_all(tmpdir, log):
    segs = []
    for key, title, text in NARRATION:
        wav = os.path.join(tmpdir, key + ".wav")
        ok = False
        last = ""
        for attempt in range(1, 4):
            try:
                r = subprocess.run([PY, os.path.abspath(__file__), "--tts-one", key, wav],
                                   capture_output=True, timeout=90)
                if r.returncode == 0 and os.path.exists(wav) and os.path.getsize(wav) > 1000:
                    ok = True
                    break
                last = "rc=%s %s" % (r.returncode, r.stderr.decode("utf-8", "replace")[-160:])
            except subprocess.TimeoutExpired:
                last = "timeout"
            log("旁白 %s 第 %d 次失败：%s" % (key, attempt, last))
        if not ok:
            raise RuntimeError("旁白合成失败：%s（%s）" % (key, last))
        with wave.open(wav, "rb") as w:
            assert w.getnchannels() == 1 and w.getsampwidth() == 2, "SAPI wav 格式异常"
            sr = w.getframerate()
            dur = w.getnframes() / float(sr)
        segs.append({"key": key, "title": title, "text": text, "wav": wav, "dur": dur, "sr": sr})
        log("旁白 %-3s %-16s %5.1fs / %3d 字（SAPI Huihui）" % (key, title, dur, len(text)))
    total = sum(s["dur"] for s in segs)
    log("旁白合计 %.1fs（%d 段）" % (total, len(segs)))
    return segs


# ------------------------------------------------------------------ 2) 录制
def record(chrome, port, segs, tmpdir, log):
    from playwright.sync_api import sync_playwright

    durs = {s["key"]: s["dur"] for s in segs}
    env = dict(os.environ)
    env["HF_HUB_OFFLINE"] = "1"
    env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    env["STREAMLIT_SERVER_HEADLESS"] = "true"
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        env.pop(k, None)

    srv_log = open(os.path.join(tmpdir, "server.log"), "wb")
    srv = subprocess.Popen(
        [PY, "-m", "streamlit", "run", os.path.join("week15_capstone", "app.py"),
         "--server.headless", "true", "--server.port", str(port),
         "--server.address", "127.0.0.1", "--browser.gatherUsageStats", "false"],
        cwd=ROOT, env=env, stdout=srv_log, stderr=subprocess.STDOUT)
    log("streamlit pid %d，端口 %d" % (srv.pid, port))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    ok = False
    for i in range(120):
        if srv.poll() is not None:
            log("streamlit 提前退出 rc=%s" % srv.returncode)
            break
        try:
            if opener.open("http://127.0.0.1:%d/_stcore/health" % port, timeout=2).status == 200:
                ok = True
                log("streamlit healthy（%.1fs）" % (i * 0.5))
                break
        except Exception:
            pass
        time.sleep(0.5)

    vdir = os.path.join(tmpdir, "video")
    os.makedirs(vdir, exist_ok=True)
    starts = {}
    actions = {}
    results = {}
    info = {"t_close": None}

    try:
        if not ok:
            raise RuntimeError("streamlit 未就绪")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=chrome, headless=True, args=[
                "--no-proxy-server", "--disable-gpu", "--hide-scrollbars",
                "--force-device-scale-factor=1"])
            ctx = browser.new_context(viewport={"width": VIEW_W, "height": VIEW_H}, locale="zh-CN",
                                      record_video_dir=vdir,
                                      record_video_size={"width": VIEW_W, "height": VIEW_H})
            t_vstart = time.monotonic()
            page = ctx.new_page()
            page.goto("http://127.0.0.1:%d/" % port, wait_until="load", timeout=90000)
            page.get_by_text("学科问答（检索知识库 + 双引擎）").wait_for(timeout=90000)
            page.wait_for_timeout(1500)
            tabs = page.locator('[role="tab"]')
            log("页面就绪：tabs=%s（加载耗时 %.1fs，录屏从 context 建立开始）"
                % ([tabs.nth(i).inner_text().strip() for i in range(tabs.count())],
                   time.monotonic() - t_vstart))

            def page_text():
                try:
                    return (" ".join(page.locator('[data-testid="stMarkdownContainer"]').all_inner_texts())
                            + " " + " ".join(page.locator('[data-testid="stAlert"]').all_inner_texts()))
                except Exception:
                    return ""

            bad_words = ("生成失败", "调用失败", "诊断失败", "图像链路失败", "语音链路失败", "检索失败")

            def wait_spinner(pre_len, timeout, label):
                """点按钮后等 Streamlit 这一轮跑完：先见转圈、转圈消失且正文有增长。

                不依赖 LLM 生成的具体措辞（每次措辞会变），只看界面状态。"""
                t0 = time.time()
                seen = False
                while time.time() - t0 < timeout:
                    page.wait_for_timeout(400)
                    txt = page_text()
                    for bw in bad_words:
                        if bw in txt:
                            raise RuntimeError("[%s] 页面报错 %r：%s" % (label, bw, txt[-300:]))
                    spin = page.locator('[data-testid="stSpinner"]').count()
                    if spin > 0:
                        seen = True
                    elif seen or len(txt) > pre_len + 30:
                        log("  [%s] 完成（见到转圈=%s，正文 +%d 字，用时 %.1fs）"
                            % (label, seen, len(txt) - pre_len, time.time() - t0))
                        return
                raise TimeoutError("[%s] 等待 %ds 超时；页面尾部：%s"
                                   % (label, timeout, page_text()[-300:]))

            def wait_diag(ok_words, timeout, label):
                t0 = time.time()
                while time.time() - t0 < timeout:
                    page.wait_for_timeout(500)
                    txt = page_text()
                    if "诊断失败" in txt or "库改造缺失" in txt:
                        raise RuntimeError("[%s] 页面报错：%s" % (label, txt[-300:]))
                    spin = page.locator('[data-testid="stSpinner"]').count()
                    if spin == 0 and any(w in txt for w in ok_words):
                        log("  [%s] 完成（命中 %r），用时 %.1fs" % (label, next(w for w in ok_words if w in txt), time.time() - t0))
                        return
                raise TimeoutError("[%s] 诊断等待超时 %ds" % (label, timeout))

            def begin(key):
                starts[key] = time.monotonic() - t_vstart
                actions[key] = time.monotonic()
                log("SEG %-3s +%5.1fs 开始（旁白 %.1fs）" % (key, starts[key], durs[key]))
                return time.monotonic()

            def end(key, t0, tail=0.9, min_hold=2.2):
                now = time.monotonic()
                target = max(t0 + durs[key] + tail, now + min_hold)
                rem = target - time.monotonic()
                if rem > 0:
                    page.wait_for_timeout(int(rem * 1000))
                actions[key] = time.monotonic() - actions[key]
                log("SEG %-3s +%5.1fs 结束（本段 %.1fs，其中动作 %.1fs）"
                    % (key, time.monotonic() - t_vstart, time.monotonic() - t0, actions[key]))

            def choose_case_c(shot_dir):
                """把 ④ 页签的「演示用例」下拉切到 C 漏读，并用目标文本框校验已同步。"""
                inp = page.get_by_role("combobox").first
                inp.scroll_into_view_if_needed()
                page.wait_for_timeout(600)
                for attempt in range(1, 5):
                    inp.click()
                    page.wait_for_timeout(500)
                    opt = page.get_by_role("option").filter(has_text="C 漏读")
                    if opt.count() == 0:
                        page.keyboard.press("ArrowDown")   # react-aria：方向键可展开下拉
                        page.wait_for_timeout(400)
                        opt = page.get_by_role("option").filter(has_text="C 漏读")
                    log("  切 C 第 %d 次：option=%d，textarea=%r"
                        % (attempt, opt.count(), page.locator("textarea").first.input_value()[:24]))
                    if opt.count() > 0:
                        try:
                            opt.first.click(timeout=5000)
                        except Exception as e:  # noqa: BLE001
                            log("  option 点击失败：%s" % str(e)[:120])
                            page.keyboard.press("ArrowDown")
                            page.wait_for_timeout(200)
                            page.keyboard.press("Enter")
                        page.wait_for_timeout(1000)
                        val = page.locator("textarea").first.input_value()
                        if "风筝" in val:
                            log("  已切到 C 用例（第 %d 次尝试，目标文本：%s）" % (attempt, val))
                            return
                    else:
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(300)
                    try:
                        page.screenshot(path=os.path.join(shot_dir, "_try_C_%d.png" % attempt))
                    except Exception:
                        pass
                raise RuntimeError("无法把演示用例切到 C 漏读")

            # ---- s1 开场：停在 ① 问答首屏
            t0 = begin("s1")
            end("s1", t0, tail=1.2)

            # ---- s2 问答：点「提问」
            t0 = begin("s2")
            pre = len(page_text())
            page.get_by_role("button", name="提问").click()
            wait_spinner(pre, 120, "问答")
            results["问答"] = "ok"
            end("s2", t0)

            # ---- s3 备课：切 ②，点「生成备课单」
            tabs.nth(1).click()
            page.wait_for_timeout(900)
            t0 = begin("s3")
            pre = len(page_text())
            page.get_by_role("button", name="生成备课单").click()
            wait_spinner(pre, 240, "备课")
            results["备课"] = "ok"
            end("s3", t0, tail=1.2, min_hold=3.2)

            # ---- s4 看图：切 ③，点「看图出题」
            tabs.nth(2).click()
            page.wait_for_timeout(900)
            t0 = begin("s4")
            pre = len(page_text())
            page.get_by_role("button", name="看图出题").click()
            wait_spinner(pre, 150, "看图")
            results["看图"] = "ok"
            end("s4", t0, tail=1.2)

            # ---- s5 语音：点「转写并点评」
            t0 = begin("s5")
            pre = len(page_text())
            page.get_by_role("button", name="转写并点评").click()
            wait_spinner(pre, 180, "语音")
            results["语音"] = "ok"
            end("s5", t0, tail=1.2, min_hold=3.4)

            # ---- s6 诊断 B：切 ④，点「开始诊断」，卷到结果区
            tabs.nth(3).click()
            page.wait_for_timeout(1000)
            t0 = begin("s6")
            page.get_by_role("button", name="开始诊断").click()
            wait_diag(["字每分钟"], 90, "诊断B")
            page.get_by_text("逐字比对").first.scroll_into_view_if_needed()
            page.mouse.move(820, 460)
            page.mouse.wheel(0, 260)
            page.wait_for_timeout(500)
            results["诊断B"] = "ok"
            end("s6", t0, tail=1.2)

            # ---- s7 诊断 C：下拉切 C 用例，再点「开始诊断」
            choose_case_c(tmpdir)
            page.get_by_role("button", name="开始诊断").scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            t0 = begin("s7")
            page.get_by_role("button", name="开始诊断").click()
            wait_diag(["同音回填 1 处"], 90, "诊断C")
            page.get_by_text("逐字比对").first.scroll_into_view_if_needed()
            page.mouse.move(820, 460)
            page.mouse.wheel(0, 300)
            page.wait_for_timeout(600)
            results["诊断C"] = "ok"
            end("s7", t0, tail=1.2)

            # ---- s8 可信度：证据页
            t0 = begin("s8")
            page.set_content(EVIDENCE_HTML)
            page.wait_for_timeout(700)
            end("s8", t0, tail=1.2)

            # ---- s9 边界：边界页
            t0 = begin("s9")
            page.set_content(BOUNDARY_HTML)
            page.wait_for_timeout(700)
            end("s9", t0, tail=2.2)

            page.close()
            ctx.close()
            info["t_close"] = time.monotonic() - t_vstart
            browser.close()
    finally:
        try:
            srv.terminate()
            srv.wait(timeout=10)
        except Exception:
            try:
                srv.kill()
            except Exception:
                pass
        srv_log.close()

    webms = [os.path.join(vdir, f) for f in os.listdir(vdir) if f.endswith(".webm")]
    if not webms:
        raise RuntimeError("没有找到录屏 webm 文件")
    info["webm"] = max(webms, key=os.path.getsize)
    info["starts"] = starts
    info["actions"] = actions
    info["results"] = results
    log("录屏结束：wall %.1fs，webm %.1f MB，结果 %s"
        % (info["t_close"], os.path.getsize(info["webm"]) / 1e6, results))
    return info


# ------------------------------------------------------------------ 3) 混音 + 封装
def webm_duration(webm):
    import av
    c = av.open(webm)
    try:
        if c.duration:
            return c.duration / 1000000.0
        sv = c.streams.video[0]
        last = 0
        for f in c.decode(video=0):
            last = f.pts
        return float(last * sv.time_base) + 0.04
    finally:
        c.close()


def build_audio(segs, starts, factor, trim, out_wav, log, min_total=0.0):
    import numpy as np
    sr = segs[0]["sr"]
    clips = []
    for s in segs:
        with wave.open(s["wav"], "rb") as w:
            if w.getframerate() != sr:
                raise RuntimeError("旁白采样率不一致：%s" % s["key"])
            clips.append(np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32))
    place = []
    for s, clip in zip(segs, clips):
        pos = max(0.0, starts[s["key"]] * factor - trim + 0.15)
        place.append(pos)
    end_all = max(p + len(c) / float(sr) for p, c in zip(place, clips)) + 0.8
    total = max(end_all, min_total)
    canvas = np.zeros(int(total * sr) + 1, dtype=np.float32)
    for pos, clip, s in zip(place, clips, segs):
        i0 = int(pos * sr)
        canvas[i0:i0 + len(clip)] += clip
        s["video_start"] = pos
    pcm = np.clip(canvas, -32768, 32767).astype("<i2")
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    log("旁白轨：%.1fs（%d Hz 单声道）；各段落点 %s"
        % (total, sr, " ".join("%s=%.1fs" % (s["key"], s["video_start"]) for s in segs)))
    return total


def mux_mp4(webm, wav, mp4, trim, log, end_wall=None):
    warnings.filterwarnings("ignore", category=DeprecationWarning)
    import av
    from fractions import Fraction

    src = av.open(webm)
    sv = src.streams.video[0]
    w, h = sv.codec_context.width, sv.codec_context.height
    frames = [(f.pts, f) for f in src.decode(video=0)]
    src.close()
    trim_ms = int(trim * 1000)
    end_ms = int(end_wall * 1000) if end_wall else None
    frames = [(pts, f) for pts, f in frames
              if pts >= trim_ms and (end_ms is None or pts <= end_ms)]
    if not frames:
        raise RuntimeError("裁掉片头后没有视频帧（trim=%.1fs）" % trim)

    aud = av.open(wav)
    sa = aud.streams.audio[0]
    sr = sa.codec_context.sample_rate
    aframes = list(aud.decode(audio=0))
    aud.close()

    out = av.open(mp4, "w")
    ov = out.add_stream("libx264", rate=25)
    ov.width, ov.height, ov.pix_fmt = w, h, "yuv420p"
    ov.options = {"crf": "30", "preset": "veryfast", "g": "50"}
    ov.time_base = Fraction(1, 1000)
    oa = out.add_stream("aac", rate=sr)
    oa.bit_rate = 96000
    oa.time_base = Fraction(1, sr)
    first = frames[0][0]
    for pts, f in frames:
        nf = f.reformat(format="yuv420p")
        nf.pts = int(pts - first)
        nf.time_base = Fraction(1, 1000)
        for pkt in ov.encode(nf):
            out.mux(pkt)
    for pkt in ov.encode(None):
        out.mux(pkt)
    res = av.AudioResampler(format="s16", layout="mono", rate=sr)
    sample_pos = 0
    for f in aframes:
        for of in res.resample(f) or []:
            of.pts = sample_pos
            sample_pos += of.samples
            of.time_base = Fraction(1, sr)
            for pkt in oa.encode(of):
                out.mux(pkt)
    for of in res.resample(None):
        of.pts = sample_pos
        sample_pos += of.samples
        of.time_base = Fraction(1, sr)
        for pkt in oa.encode(of):
            out.mux(pkt)
    for pkt in oa.encode(None):
        out.mux(pkt)
    out.close()
    log("封装完成：%s（%.2f MB，音轨 %.1fs）" % (mp4, os.path.getsize(mp4) / 1e6, sample_pos / float(sr)))


def fmt_ts(sec):
    sec = max(0.0, sec)
    return "%d:%04.1f" % (int(sec // 60), sec % 60)


def write_docs(out_dir, segs, info, mp4, trim, factor, end_wall, log):
    raw = webm_duration(info["webm"])
    vdur = (min(raw, end_wall) if end_wall else raw) - trim
    # 旁白稿
    lines = ["# 5 分钟演示视频 · 旁白稿（自动生成）", "",
             "> 由 `week15_capstone/make_demo_video.py` 生成；视频 `%s`，时长 %s。"
             % (os.path.basename(mp4), fmt_ts(vdur)),
             "> 旁白为 SAPI（Microsoft Huihui Desktop）合成音；画面为 Playwright 驱动 Chrome 无头真实操作录屏。", "",
             "| 段 | 标题 | 视频内起点 | 旁白 | 旁白文本 |", "|---|---|---|---|---|"]
    for s in segs:
        lines.append("| %s | %s | %s | %.1fs | %s |" % (s["key"], s["title"], fmt_ts(s.get("video_start", 0)),
                                                     s["dur"], s["text"]))
    with open(os.path.join(out_dir, "旁白稿.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    # 录制日志
    sha = hashlib.sha256(open(mp4, "rb").read()).hexdigest()[:16]
    tail = ["", "== 汇总",
            "视角 %dx%d / 25fps；webm 容器 %.2fs（尾部 ffmpeg 缓冲裁到录屏结束 wall=%.2fs）→ 裁片头 %.2fs → 成片 %s（%.2f MB，sha256 前 16 位 %s）"
            % (VIEW_W, VIEW_H, raw, info["t_close"], trim, fmt_ts(vdur), os.path.getsize(mp4) / 1e6, sha),
            "时间轴：按实测画面事件（s8/s9 幻灯片切换）校验 webm 时间戳与录屏 monotonic 1:1（factor=%.4f，不缩放）；"
            "各段动作耗时：%s" % (factor, " ".join("%s=%.1fs" % (k, v) for k, v in sorted(info["actions"].items()))),
            "四页签动作结果：%s" % info["results"],
            "说明：片头空白（页面加载）与尾部静置已裁掉；旁白按各段起点落在音轨上，画面与旁白分段对齐。"]
    with open(os.path.join(out_dir, "录制日志.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(log.lines + tail) + "\n")


def load_tts(wav_dir, log):
    """复用已合成好的旁白 wav（文件名 <key>.wav），只量时长。"""
    segs = []
    for key, title, text in NARRATION:
        wav = os.path.join(wav_dir, key + ".wav")
        if not os.path.exists(wav):
            raise RuntimeError("缺少旁白 wav：%s（先用 --make-tts 生成）" % wav)
        with wave.open(wav, "rb") as w:
            if w.getnchannels() != 1 or w.getsampwidth() != 2:
                raise RuntimeError("旁白 wav 格式异常：%s" % wav)
            sr = w.getframerate()
            dur = w.getnframes() / float(sr)
        segs.append({"key": key, "title": title, "text": text, "wav": wav, "dur": dur, "sr": sr})
        log("旁白 %-3s %-16s %5.1fs（复用 %s）" % (key, title, dur, os.path.basename(wav)))
    log("旁白合计 %.1fs（%d 段）" % (sum(s["dur"] for s in segs), len(segs)))
    return segs


def post_process(segs, info, work, out_dir, log):
    """录屏 webm + 旁白 wav → 混音 → MP4，并写旁白稿 / 录制日志。

    时间轴：实测 webm 帧时间戳与录屏 monotonic 墙钟 1:1（s8/s9 幻灯片切换在 webm 171.96/197.76s，
    对应墙钟 172.3/198.1s，差 0.3s 常数），所以不缩放；只裁掉片头加载空白、裁掉 webm 超出
    录屏结束（ctx.close）的多余尾帧，旁白按各段墙钟起点平移落点。"""
    raw = webm_duration(info["webm"])
    factor = 1.0
    trim = max(0.35, info["starts"]["s1"] - 0.5)
    end_wall = info["t_close"] + 0.3
    vid_dur = min(raw, end_wall) - trim
    log("webm 容器 %.2fs，录屏 wall %.2fs；按 1:1 对齐，裁片头 %.2fs，裁尾 %.2fs → 成片 %.2fs"
        % (raw, info["t_close"], trim, max(0.0, raw - end_wall), vid_dur))
    wav = os.path.join(work, "narration.wav")
    build_audio(segs, info["starts"], factor, trim, wav, log, min_total=vid_dur)
    os.makedirs(out_dir, exist_ok=True)
    mp4 = os.path.join(out_dir, "华文小助手_5分钟演示.mp4")
    if os.path.exists(mp4):
        os.remove(mp4)
    mux_mp4(info["webm"], wav, mp4, trim, log, end_wall=end_wall)
    write_docs(out_dir, segs, info, mp4, trim, factor, end_wall, log)
    log("产物：%s" % mp4)
    return mp4


def main():
    if len(sys.argv) >= 4 and sys.argv[1] == "--tts-one":
        return tts_one(sys.argv[2], sys.argv[3])
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--out-dir", default=os.path.join(HERE, "demo_video"))
    ap.add_argument("--make-tts", default="", metavar="DIR", help="只合成九段旁白 wav 到 DIR 后退出")
    ap.add_argument("--tts-dir", default="", metavar="DIR", help="复用 DIR 里已有旁白 wav（跳过 SAPI 合成）")
    ap.add_argument("--work-dir", default="", metavar="DIR", help="工作目录（放 webm / 日志 / meta.json；默认临时目录）")
    ap.add_argument("--tts-only", action="store_true", help="只在临时目录合成旁白并打印时长")
    ap.add_argument("--record-only", action="store_true", help="只录屏并写 meta.json 到工作目录，不做封装")
    ap.add_argument("--mux-only", action="store_true", help="用工作目录的 meta.json + webm 与 --tts-dir 的旁白做封装")
    ap.add_argument("--keep-tmp", action="store_true", help="保留临时目录（仅默认工作目录时有效）")
    args = ap.parse_args()
    log = Log()
    if args.make_tts:
        os.makedirs(args.make_tts, exist_ok=True)
        tts_all(args.make_tts, log)
        log("--make-tts 完成：%s" % args.make_tts)
        return 0
    tmpdir = args.work_dir or tempfile.mkdtemp(prefix="wb_demo_video_")
    os.makedirs(tmpdir, exist_ok=True)
    keep = bool(args.work_dir) or args.keep_tmp
    try:
        log("工作目录 %s" % tmpdir)
        if args.mux_only:
            if not args.tts_dir:
                raise SystemExit("--mux-only 需要同时给 --tts-dir")
            with open(os.path.join(tmpdir, "meta.json"), encoding="utf-8") as f:
                info = json.load(f)
            segs = load_tts(args.tts_dir, log)
            mp4 = post_process(segs, info, tmpdir, args.out_dir, log)
            return 0 if os.path.exists(mp4) else 1
        segs = load_tts(args.tts_dir, log) if args.tts_dir else tts_all(tmpdir, log)
        if args.tts_only:
            log("--tts-only 结束")
            return 0
        chrome = check_prereqs(log)
        info = record(chrome, args.port, segs, tmpdir, log)
        if args.record_only:
            with open(os.path.join(tmpdir, "meta.json"), "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=1)
            log("--record-only 完成：meta.json 已写；webm %s" % info["webm"])
            return 0
        mp4 = post_process(segs, info, tmpdir, args.out_dir, log)
        return 0 if os.path.exists(mp4) else 1
    except Exception as e:  # noqa: BLE001
        import traceback
        log("ERROR %s: %s" % (type(e).__name__, e))
        log(traceback.format_exc()[-1500:])
        if keep:
            log("工作目录保留：%s" % tmpdir)
        return 1
    finally:
        if not keep:
            shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
