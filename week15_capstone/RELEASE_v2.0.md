# v2.0 · 华文小助手 Capstone（Streamlit 单页四页签）

华文小助手 Capstone v2.0：把一学期的产出装进一个可现场演示的 Streamlit 单页——
**问答（W8）、备课（W11）、多模态（W14）、朗读偏误诊断（W14 作业 4）**。

## 功能

- ① **问答（W8）**：Chroma 检索 `data/` 语料 + 本地 Ollama / DeepSeek 双引擎，回答末尾带「出处：[n]」
- ② **备课（W11）**：4 步 Plan-then-Execute（教学要点 / 教学目标 / 教案框架 / 3 道练习），带注入防护
- ③ **多模态（W14）**：`deepseek-flash` 看图写话出题（关闭思考模式）；本地 `faster-whisper small` 转写 + 流利度点评
- ④ **朗读偏误诊断（W14 作业 4）**：逐字时间 + 声韵调比对 + 词典同音回填 → 逐字待核表 + 语速停顿 + 可选 DeepSeek 教学建议
- 全自动演示视频：`week15_capstone/demo_video/华文小助手_5分钟演示.mp4`（3:32.2，`make_demo_video.py`：SAPI 旁白 + Playwright 真点四页签）

## 安装

    cd <仓库根目录>
    pip install -r week15_capstone/requirements.txt
    python week14_多模态/作业4_朗读偏误诊断/patches/apply_patches.py   # 幂等，应输出 verify ok: yín True
    cp .env.example .env      # 填 DEEPSEEK_API_KEY（.env 已忽略，不入库）
    ollama pull nomic-embed-text

首次运行 ASR 需 `models/whisper/` 下的 faster-whisper small（约 605 MB，已 `.gitignore`）。

## 用法

    ollama serve
    streamlit run app.py                     # 仓库根薄入口（等价于下一条），http://localhost:8501
    streamlit run week15_capstone/app.py
    python week15_capstone/_selftest_app.py --live   # 可选：四页签实点自检

## 验收证据（均可复跑）

- 四页签真实点击全过：`week15_capstone/app_实测日志.txt`、`week15_capstone/screenshots/`（6 张）
- 演示视频与旁白稿：`week15_capstone/demo_video/`（成片、`旁白稿.md`、`录制日志.txt`）；录制脚本 `week15_capstone/make_demo_video.py`
- 朗读诊断受控消融 31/31：`week14_多模态/作业4_朗读偏误诊断/eval_ablation.py`；三处库补丁 `patches/apply_patches.py`
- 项目报告：`week15_capstone/项目报告_1000字.md`；路演：`week15_capstone/路演_现场3分钟.md`、`路演脚本_5分钟.md`

## 已知限制

- DeepSeek 不接收音频：语音链路只能本地 faster-whisper small（CPU int8，约 0.3× 实时）
- 看图依赖 `deepseek-flash` + 关闭思考模式；缺少 `DEEPSEEK_API_KEY` 时云端功能报错、不假成功
- 问答 RAG 依赖本机 Ollama（`ollama serve`）；未启动时页面警告并退回不检索直接回答
- 单机演示，无多用户、无持久化；上传音频仅本机临时文件处理
- 诊断结果定位为「待核线索」，不是自动评分器，声调/漏读差异须人耳复核
- 演示素材为自绘简笔画 + SAPI 合成音频，不含真实学生数据
