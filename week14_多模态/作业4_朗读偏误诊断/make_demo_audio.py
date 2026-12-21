# -*- coding: utf-8 -*-
"""用本机 SAPI（Microsoft Huihui Desktop）合成三条自编朗读音频 → demo_audio/*.mp3。

说明：三条文本为自编，声音为系统合成音，不含任何真实学生录音；A 为正确朗读，
B 故意把「银行」读成「印行」（声调偏误），C 故意漏读「很好」。
依赖：pip install pyttsx3 av（音频已随仓库提交，只有重造素材才需要跑本脚本）。
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "demo_audio")

CASES = [
    ("A_正确朗读.mp3", "这道题的做法真是画龙点睛，老师一讲我就明白了。"),
    ("B_声调偏误.mp3", "我昨天去印行办了事情。"),
    ("C_漏读.mp3", "今天天气，我们去公园放风筝。"),
]


def wav_to_mp3(wav_path, mp3_path, rate=16000):
    """wav → 16k 单声道 mp3（与 week14_多模态/make_speech.py 同一写法）。"""
    import av
    inp = av.open(wav_path)
    out = av.open(mp3_path, "w")
    stream = out.add_stream("mp3", rate=rate)
    res = av.AudioResampler(format="s16", layout="mono", rate=rate)
    for frame in inp.decode(audio=0):
        for rf in res.resample(frame):
            rf.pts = None
            for pkt in stream.encode(rf):
                out.mux(pkt)
    for rf in res.resample(None):
        rf.pts = None
        for pkt in stream.encode(rf):
            out.mux(pkt)
    for pkt in stream.encode(None):
        out.mux(pkt)
    out.close()
    inp.close()


def tts_to_wav(text, wav_path):
    import pyttsx3
    engine = pyttsx3.init()
    for v in engine.getProperty("voices"):
        if "ZH-CN" in str(getattr(v, "languages", "")) or "Huihui" in v.name:
            engine.setProperty("voice", v.id)
            break
    engine.setProperty("rate", 165)
    engine.save_to_file(text, wav_path)
    engine.runAndWait()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, text in CASES:
        wav = os.path.join(tempfile.gettempdir(), "_pron_" + name + ".wav")
        mp3 = os.path.join(OUT_DIR, name)
        tts_to_wav(text, wav)
        wav_to_mp3(wav, mp3)
        os.remove(wav)
        print("生成 %s（%d bytes）← %s" % (name, os.path.getsize(mp3), text))


if __name__ == "__main__":
    main()
