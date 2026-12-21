# 华文小助手 · Capstone v2.0（README 骨架 · W14 作业 3 草稿）

> 一句话：把 W8 问答 / W11 备课 / W12 作文反馈 / W14 看图与口语点评，装进一个 Streamlit 单页入口，
> 上课时 `streamlit run` 打开就能演示。
> 状态：**草稿（README 骨架已写，`app.py` 待 W16 前补齐）**。

## 安装

```bash
cd <仓库根目录>
pip install -r week15_capstone/requirements.txt   # streamlit / openai / python-dotenv / faster-whisper / av
cp .env.example .env    # 填入 DEEPSEEK_API_KEY（.env 已在 .gitignore，绝不入库）
```

## 启动

```bash
streamlit run week15_capstone/app.py
# 浏览器打开 http://localhost:8501
# 或（可选）对外访问：streamlit run ... --server.address 0.0.0.0  / cloudflared tunnel
```

## 已知限制

1. **语音转写走本地**：DeepSeek 不接收音频，ASR 用 `faster-whisper small`（CPU int8，~0.3× 实时，
   首次运行会下载 ~461MB 到 `models/whisper/`，已忽略不入库）；没有云端 ASR/TTS 的实时链路。
2. **图像出题依赖 `deepseek-flash`**：默认开思考模式，必须 `thinking: disabled`，否则 `content` 为空。
3. **无多用户 / 无持久化**：单本机演示，不存对话记录；每次上传的素材仅本地处理（除发往 DeepSeek 的图文请求）。
4. **素材合规**：演示素材均为自绘简笔画（`make_pic.py`）与 SAPI 合成语音（`make_speech.py`），
   未使用任何真实学生照片 / 录音。
5. **`app.py` 未完成**：本目录目前只有盘点与范围文档，应用壳在下一周补齐并实测上线。
