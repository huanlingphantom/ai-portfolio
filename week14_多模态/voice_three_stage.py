# -*- coding: utf-8 -*-
"""W14 作业 2：语音三段链路本机实测 —— L0 能说 / L1 能听 / L2 能打断。

- L0 能说：Windows SAPI 合成中文语音（wav）→ winsound 异步播放 → SND_PURGE 中途停止，量停止延迟。
- L1 能听：复用 multimodal.speech_to_text（faster-whisper small，离线）。
- L2 能打断：**本机离线模拟**（没有真实麦克风输入）——播放长语音的同时，把另一段
  "用户语音"按 20ms 一帧、实时节奏送进 20ms RMS 能量阈值（简易 VAD），
  一判到"人声"就立刻停播并计响应时间。
"""
import os
import sys
import time
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import weekpath  # noqa: E402

import av  # noqa: E402
import numpy as np  # noqa: E402
import pyttsx3  # noqa: E402
import winsound  # noqa: E402


def pick_voice(engine):
    for v in engine.getProperty("voices"):
        if "ZH-CN" in str(getattr(v, "languages", "")) or "Huihui" in v.name:
            engine.setProperty("voice", v.id)
            return v.name
    raise RuntimeError("本机没有中文 SAPI 语音")


def tts_wav(text, path, rate=170):
    engine = pyttsx3.init()
    name = pick_voice(engine)
    engine.setProperty("rate", rate)
    engine.save_to_file(text, path)
    engine.runAndWait()
    return name


def decode_mono(path, sr=16000):
    """任何音频 → 16k 单声道 float32（-1..1）。"""
    c = av.open(path)
    res = av.AudioResampler(format="s16", layout="mono", rate=sr)
    chunks = []
    for fr in c.decode(audio=0):
        for rf in res.resample(fr):
            chunks.append(rf.to_ndarray())
    for rf in res.resample(None):
        chunks.append(rf.to_ndarray())
    c.close()
    return np.concatenate(chunks, axis=1).flatten().astype(np.float32) / 32768.0


def rms_20ms(audio, sr=16000):
    n = int(sr * 0.02)
    return np.sqrt(np.mean(audio[: (len(audio) // n) * n].reshape(-1, n) ** 2, axis=1))


def main():
    tmp = weekpath.root_path("week14_多模态", "_voice_tmp")
    os.makedirs(tmp, exist_ok=True)
    long_wav = os.path.join(tmp, "assistant_long.wav")
    user_wav = os.path.join(tmp, "user_bargein.wav")

    print("=== L0 能说：TTS 合成 + 播放 + 中途停止 ===")
    t0 = time.time()
    name = tts_wav("各位同学，今天我们复习课文《愚公移山》。请大家先读一遍课文，注意生字的读音。",
                   long_wav)
    print("语音引擎:", name, "| 合成耗时 %.2fs" % (time.time() - t0))
    with wave.open(long_wav, "rb") as w:
        dur = w.getnframes() / w.getframerate()
    print("wav 时长 %.2fs" % dur)

    try:
        winsound.PlaySound(long_wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
        time.sleep(0.8)
        t_stop = time.perf_counter()
        winsound.PlaySound(None, winsound.SND_PURGE)
        print("停止调用返回 %.1f ms（PlaySound(SND_PURGE) 同步返回）" % ((time.perf_counter() - t_stop) * 1000))
    except Exception as e:  # noqa: BLE001
        print("播放失败（可能无音频设备）:", type(e).__name__, e)

    print("\n=== L1 能听：本地 Whisper 转写 ===")
    import multimodal
    audio = weekpath.data_path("student_speech.mp3")
    t1 = time.time()
    text = multimodal.speech_to_text(audio)
    print("转写（%.2fs / 24.14s 音频）: %s" % (time.time() - t1, text))

    print("\n=== L2 能打断（本机离线模拟，无麦克风） ===")
    tts_wav("好的，我们来听下一题。", user_wav)
    user_audio = decode_mono(user_wav)
    frames = rms_20ms(user_audio)

    winsound.PlaySound(long_wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
    t_play = time.perf_counter()
    t_detect = None
    stop_latency = None
    for i, e in enumerate(frames):
        time.sleep(0.02)                      # 实时节奏：一帧 20ms
        if e > 0.02:                          # 简易 VAD 阈值
            t_detect = time.perf_counter()
            winsound.PlaySound(None, winsound.SND_PURGE)
            stop_latency = (time.perf_counter() - t_detect) * 1000
            break
    if t_detect is None:
        winsound.PlaySound(None, winsound.SND_PURGE)
        print("未检测到人声")
    else:
        print("判到人声用时 %.0f ms（播放开始后）| 打断→停播 %.1f ms" % (
            (t_detect - t_play) * 1000, stop_latency))
        print("打断响应 < 300 ms：%s" % ("是" if stop_latency < 300 else "否"))

    # 重复测 5 次停止延迟，看分布（单次测量受 Windows 调度抖动影响大）
    lat = []
    for delay in (0.3, 0.6, 0.9, 1.2, 1.5):
        winsound.PlaySound(long_wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
        time.sleep(delay)
        t = time.perf_counter()
        winsound.PlaySound(None, winsound.SND_PURGE)
        lat.append((time.perf_counter() - t) * 1000)
        time.sleep(0.15)
    lat_sorted = sorted(lat)
    print("停止延迟 5 次(ms): " + " / ".join("%.0f" % x for x in lat) +
          "  -> 中位 %.0f，最大 %.0f" % (lat_sorted[len(lat_sorted) // 2], max(lat)))


if __name__ == "__main__":
    main()
