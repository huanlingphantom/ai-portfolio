# -*- coding: utf-8 -*-
"""用本机 Windows 自带中文语音（SAPI，Microsoft Huihui Desktop）合成一段
「学生口语」素材，输出 data/student_speech.mp3。

说明：文本为自编，声音为系统合成音、不含真人声纹；不涉及任何真实学生录音。
依赖：pip install pyttsx3（封装 SAPI）；转 mp3 用 PyAV（av）。
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import weekpath  # noqa: E402

import pyttsx3  # noqa: E402
import av  # noqa: E402

TEXT = (
    "大家好，今天我想说说我的周末。"
    "上个周末，我和朋友一起去公园玩。天气很好，我们骑自行车去的。"
    "公园里有很多人，我们先吃了午饭，然后坐在湖边看了一会儿鱼。"
    "虽然那天有点儿累，但是我很高兴。"
)


def wav_to_mp3(wav_path, mp3_path, rate=16000):
    """wav → 16k 单声道 mp3。"""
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


def main():
    engine = pyttsx3.init()
    voice_name = None
    for v in engine.getProperty("voices"):
        if "ZH-CN" in str(getattr(v, "languages", "")) or "Huihui" in v.name:
            engine.setProperty("voice", v.id)
            voice_name = v.name
            break
    if not voice_name:
        raise RuntimeError("本机没有中文 SAPI 语音，无法合成")
    engine.setProperty("rate", 165)  # 略慢，接近学生朗读

    wav_tmp = os.path.join(tempfile.gettempdir(), "student_speech_tts.wav")
    engine.save_to_file(TEXT, wav_tmp)
    engine.runAndWait()
    out = weekpath.data_path("student_speech.mp3")
    wav_to_mp3(wav_tmp, out)
    os.remove(wav_tmp)
    print("声音:", voice_name)
    print("文本: " + TEXT)
    print("已生成", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
