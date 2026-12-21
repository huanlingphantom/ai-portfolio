# W14 多模态接入：图像理解（云端视觉模型）+ 语音转写（本地离线 ASR）
# 平台自选（讲义第五节）：本机 .env 里唯一可用的是 DeepSeek 密钥——
#   · 图像：deepseek-flash 实测可读图（红/蓝/绿纯色图三问三对），走 OpenAI 兼容端点；
#   · 语音：DeepSeek 不收音频（input_audio 422、/audio/transcriptions 404），
#     转写走本地 faster-whisper（离线兜底路线，讲义 11.1「本机离线口语转写」）。
# 依赖：pip install openai python-dotenv faster-whisper av（PyAV 用来解码音频）
import os
import sys
import base64

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import weekpath  # noqa: E402  数据路径 + 加载 .env

weekpath.load_env()

import openai  # noqa: E402

MODEL_VISION = "deepseek-flash"           # 换成你平台上的视觉模型即可
VISION_BASE_URL = "https://api.deepseek.com/v1"
WHISPER_SIZE = "small"                    # 本机 CPU、int8，~461MB；base 会把"骑"听成"急"
WHISPER_PROMPT = "以下是普通话的句子，使用简体中文。"  # 不加这句会出繁体

_vl = None
_asr = None


def vl_client():
    """视觉模型客户端（OpenAI 兼容）。缺密钥时给出可操作的报错。"""
    global _vl
    if _vl is None:
        key = os.getenv("DEEPSEEK_API_KEY")
        if not key:
            raise RuntimeError("未配置 DEEPSEEK_API_KEY，图像功能不可用（语音功能不受影响）")
        _vl = openai.OpenAI(base_url=VISION_BASE_URL, api_key=key)
    return _vl


def _decode_audio(path, sr=16000):
    """把 mp3/wav 解码成 16k 单声道 float32。PyAV 19 与 faster-whisper 1.2 传路径会
    报 metadata_errors 参数不兼容，所以自己解码后把数组交给 transcribe。"""
    import av
    import numpy as np

    container = av.open(path)
    resampler = av.AudioResampler(format="s16", layout="mono", rate=sr)
    chunks = []
    for frame in container.decode(audio=0):
        for f in resampler.resample(frame):
            chunks.append(f.to_ndarray())
    for f in resampler.resample(None):
        chunks.append(f.to_ndarray())
    container.close()
    return np.concatenate(chunks, axis=1).flatten().astype(np.float32) / 32768.0


def asr_model():
    """本地 Whisper（faster-whisper）。首次运行会从 HF 镜像下载模型。"""
    global _asr
    if _asr is None:
        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        from faster_whisper import WhisperModel
        _asr = WhisperModel(
            WHISPER_SIZE, device="cpu", compute_type="int8",
            download_root=weekpath.root_path("models", "whisper"))
    return _asr


def image_to_exercise(image_path):
    """看图生成'看图写话'练习题（图片 → base64 → image_url 内容块）。"""
    with open(image_path, "rb") as f:
        img = base64.b64encode(f.read()).decode()
    r = vl_client().chat.completions.create(
        model=MODEL_VISION,
        max_tokens=1200,
        # deepseek-flash 默认开思考模式：不关掉时 1500 tokens 会被推理吃光，content 返回空串
        extra_body={"thinking": {"type": "disabled"}},
        messages=[{"role": "user", "content": [
            {"type": "text", "text": "基于这张图出一道国际中文'看图写话'练习题，并附 3 条评分要点。"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,%s" % img}},
        ]}],
    )
    return r.choices[0].message.content


def speech_to_text(audio_path):
    """语音转写：音频 → 16k 单声道 → 本地 Whisper → 简体文本。"""
    audio = _decode_audio(audio_path)
    segments, info = asr_model().transcribe(
        audio, language="zh", vad_filter=True, beam_size=5,
        initial_prompt=WHISPER_PROMPT)
    return "".join(s.text for s in segments).strip()


if __name__ == "__main__":
    pic = weekpath.data_path("pic1.jpg")
    audio = weekpath.data_path("student_speech.mp3")

    if os.path.exists(pic):
        print("【看图写话】\n", image_to_exercise(pic))
    else:
        print("跳过图像：未找到 data/pic1.jpg（自行放入一张教学图片即可）")

    if os.path.exists(audio):
        text = speech_to_text(audio)
        print("【转写文本】\n", text)
        from llm import LLM
        print("【口语点评】\n", LLM().ask("请按口语流利度框架点评这段转写文本：\n" + text, prefer="api"))
    else:
        print("跳过语音：未找到 data/student_speech.mp3")

# 隐私纪律：放入真实学生作文/录音/照片前必须脱敏并取得授权；
# data/private/ 已在 .gitignore 中排除，绝不提交进公开仓库。
