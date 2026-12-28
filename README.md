# 华文小助手 · AI 辅助教学作品集

《人工智能在学习环境中的应用与实践》（407P1122）16 周课程的产出仓库。每周一个目录，代码可直接运行；运行记录、验收单、反思一并留档，作为学习过程证据。

当前进度：**W14–W16 · Capstone v2.0 已收官并发布**（`week15_capstone/app.py` 四页签实点跑通，报告、路演脚本与 5 分钟演示视频已入库；最新发布 [**`v2.0`**](https://github.com/huanlingphantom/ai-portfolio/releases/tag/v2.0) ｜ 阶段项目一 [`v1.0`](https://github.com/huanlingphantom/ai-portfolio/releases/tag/v1.0)）

## 期末六件交付物（Capstone v2.0）

| # | 交付物 | 位置 / 链接 |
|---|---|---|
| ① | Capstone v2.0 源码（tag `v2.0`） | 根 `app.py` 薄入口 → `week15_capstone/app.py`；[Release v2.0](https://github.com/huanlingphantom/ai-portfolio/releases/tag/v2.0) |
| ② | README（安装 / 启动 / 已知限制） | `week15_capstone/README.md` |
| ③ | 演示视频（3:32.2，≤5 分钟） | [`demo_video/华文小助手_5分钟演示.mp4`](https://github.com/huanlingphantom/ai-portfolio/blob/main/week15_capstone/demo_video/华文小助手_5分钟演示.mp4)（自动录屏，附 `旁白稿.md`、`录制日志.txt`） |
| ④ | 项目报告（约 1000 字，五段） | `week15_capstone/项目报告_1000字.md` |
| ⑤ | 路演材料（3 分钟现场） | `week15_capstone/路演_现场3分钟.md` + `路演脚本_5分钟.md` |
| ⑥ | 开源贡献记录（C1–C4） | `week11_智能体/开源贡献记录.md` 第九节 |

## 目录

| 目录 / 文件 | 周次 | 内容 |
|---|---|---|
| `week1/` | W1 | 环境自检、AI 任务单 |
| `week2/prompt-library/` | W2 | 教学提示词库（出题、作文批改、教案扩展、生词筛查、语法讲练、课堂活动） |
| `week3/` | W3 | 读生词表 CSV 生成造句/填空练习；扫描版 PDF 取词（OCR） |
| `week4/` | W4 | 命令行学科问答机器人（API 版）、参数体验记录、密钥安全自查表 |
| `week5/` | W5 | Ollama 本地部署：本地 vs 云端对比、思考题与作业 |
| `week6/` | W6 | `llm.py` 双引擎封装（`prefer` 切换、双向回退）+ 边界测试记录 |
| `week7/` | W7 | RAG 知识库问答：加载→分块→向量化→检索→生成；幻觉对照表、离场验收单 |
| **`week8/`** | **W8** | **阶段项目一 v1.0：`assistant_v1.py`（粘合层 + `use_rag` 开关）、四段式 README、三问十二次实测、5 行映射表、互评表** |
| `week9/` | W9 | 手写工具调用循环（`tool_agent.py`：4 个工具 + 四道防线）、5 条调用轨迹、离场验收单、课后作业（失败案例会诊 + 课文难度评估）、W10 预习（Function Calling / MCP / 普通 API 三者辨析）；加分选做：smolagents 版 `smolagents_demo.py` + 5 行映射表与反思 |
| **`week10_MCP/`** | **W10** | **MCP 与工具生态：`hsk_mcp_server.py`（3 个工具）+ `demo_client.py` 最小客户端、`mcp_practice.md`（配置记录 / 调用证据 / 三者辨析）、M1 会话协议草案、预习记录** |
| **`week11_智能体/`** | **W11** | **Plan-then-Execute 备课智能体：`planner_agent.py`（4 步 + 计划审阅 + `[待人工确认]` + 注入防护）、`注入实验记录.md`（基线/劫持现场/4 条防护/消毒验证）、`备课单_愚公移山.md`、`课后作业2_计划审阅.md`、五份实验日志、预习记录；**作业 4：`开源贡献记录.md` + `probe_tool_docstring.py`（smolagents `@tool` docstring 截断的独立复现与修复验证）**；学期开源贡献 C1–C4 已对外提交（[jieba PR #1076](https://github.com/fxsjy/jieba/pull/1076)、[smolagents #3192 评论](https://github.com/huggingface/smolagents/issues/3192#issuecomment-7983816401)、[jieba #974 回答](https://github.com/fxsjy/jieba/issues/974#issuecomment-7983817120)，详见 `开源贡献记录.md` 第九节） |
| **`week12_低代码/`** | **W12** | **阶段项目二 · 学科教学智能体（作文批改）：`system_prompt.md`（三段式 + 例句 + 需教师复核 + 情绪标签，平台与代码通用）、`Coze搭建步骤.md`（五步操作清单 + 100 字人设压缩版 + 常见坑）、`测试语料与预期.md`（三篇作文分别触发鼓励/讲解/纠错，含实测记录与核对清单）、`screenshots/`（三张 Coze 实测截图：鼓励 N=1 / 讲解 N=3 / 纠错 N=6）、`选型反思.md`（三维度打分 + 300 字正文 + 停服迁移方案）** |
| **`week13_小游戏/`** | **W13** | **实验 4：`subject_game.html` 成语接龙（54 行骨架 → 卡片式成语 + 情绪形象 + 答错给例子，7 处改动覆盖结构/样式/逻辑）、`实验4_改动说明.md`（改动表 + 3 轮迭代 + AI 披露）、`_selftest.js`（26 项 DOM stub 自测）、`预习记录.md`（三段定位 + 四条判定 + 第一轮目标）、`faces/`（三张自绘 SVG 表情）** |
| **`week14_多模态/`** | **W14** | **`multimodal.py`（图像 `deepseek-flash` + 语音本地 `faster-whisper small`）、`multimodal_feature.md`（作业 1 定稿：两次接入 + 学科用途 + 合规边界）、`语音三段链路.md`（作业 2：L0/L1/L2 + M3 服务边界）、`make_pic.py` / `make_speech.py`（自绘图片 + SAPI 合成音频）、两份实测日志；素材 `data/pic1.jpg`、`data/student_speech.mp3`** |
| **`week15_capstone/`** | **W15/W16** | **Capstone v2.0：`app.py`（Streamlit 单页四页签：问答 W8 / 备课 W11 / 多模态 W14 / 朗读诊断 W14 作业 4）、`_selftest_app.py`（AppTest 渲染与 `--live` 实点自检）、`app_实测日志.txt`（四页签真实点击全过）、`项目报告_1000字.md`（五段含 AI 使用披露）、`路演脚本_5分钟.md`、`路演_现场3分钟.md`、`RELEASE_v2.0.md`、`README.md`（安装 / 启动 / 已知限制）、`requirements.txt`、`screenshots/`（Chrome 无头真实点击四页签的 6 张截图）、`demo_video/华文小助手_5分钟演示.mp4`（3:32.2，`make_demo_video.py` 自动录屏：SAPI 旁白 + Playwright 真点四页签，附 `旁白稿.md`、`录制日志.txt`）；`Capstone启动_盘点与范围.md`（作业 3 盘点）** |
| `app.py` | — | **Capstone v2.0 仓库根薄入口**：`streamlit run app.py` 即转交 `week15_capstone/app.py`（四页签） |
| `data/` | — | 学科语料：等级标准节选（词汇/汉字/语法量化指标）、生词表、课文《愚公移山》 |
| `weekpath.py` | — | 跨周模块导入 / 数据路径 / `.env` 加载的统一入口 |
| `setup_check.py` | — | 环境自检（Python / Git / Ollama / 依赖包 / `.env` / 数据 / 网络，零第三方依赖） |
| `requirements.txt` | — | 全量依赖清单（按周装当周那几行即可） |
| `.env.example` | — | 密钥与本地模型的占位模板（复制成 `.env` 使用，`.env` 不入库） |

## 怎么跑

先从仓库根目录装依赖，再进对应周目录运行；跨周 import 依赖根目录的 `weekpath.py`，**不要在根目录直接跑周脚本**。

```bash
# 0) 环境自检（零依赖，先跑这个；缺什么按提示装）
python setup_check.py

# 0.5) 依赖（按需，W1–W3 无第三方依赖）
pip install -r requirements.txt

# W8：学科智能问答助手 v1.0（需先装 Ollama 并 pull 模型，详见 week8/README.md）
cd week8
python assistant_v1.py                  # 三问三答演示（默认本地引擎 + RAG）

# W9：手写工具调用循环（含 API 调用，需根目录 .env）
python week9/tool_agent.py "帮我算一下 35*24 等于多少"
python week9/tool_agent.py "这段课文对 HSK4 的学生难不难？北山有位叫愚公的老人，快九十岁了……"
python week9/trace_demo.py             # 重跑 4 个案例，生成 轨迹记录.json

# W11：多步备课智能体（--cloud 走云端，本地优先则不加；--no-guard 复现无防护状态）
python week11_智能体/planner_agent.py --cloud

# W13 实验 4：纯前端单文件，双击即玩（不联网、不需密钥）
week13_小游戏/subject_game.html
node week13_小游戏/_selftest.js        # 26 项逻辑自测，退出码 0 = 全通过

# W14：多模态（图像走 DeepSeek，语音走本地 whisper；素材由脚本自造，无真实学生数据）
python week14_多模态/make_pic.py       # 自绘简笔画 → data/pic1.jpg
python week14_多模态/make_speech.py    # SAPI 合成 → data/student_speech.mp3
python week14_多模态/multimodal.py     # 看图写话出题 + 语音转写 + 流利度点评
python week14_多模态/voice_three_stage.py   # L0 能说 / L1 能听 / L2 模拟打断

# W14 作业 4：朗读偏误诊断（faster-whisper + pypinyin + jieba 三库组合，先打源码补丁）
python week14_多模态/作业4_朗读偏误诊断/patches/apply_patches.py   # 幂等；最后打印 verify ok
python week14_多模态/作业4_朗读偏误诊断/pron_diagnose.py --selftest   # 4 组逻辑断言
python week14_多模态/作业4_朗读偏误诊断/pron_diagnose.py              # 三条演示音频（--no-llm 可离线）
python week14_多模态/作业4_朗读偏误诊断/eval_ablation.py             # 31 条受控评测消融
python week14_多模态/作业4_朗读偏误诊断/eval_ablation.py --selftest   # 评测断言：31 条分类/回填全过

# W15/W16 Capstone v2.0：四页签单页（先 ollama serve + .env 密钥）
python week15_capstone/_selftest_app.py            # 渲染自检（不点按钮）
HF_HUB_OFFLINE=1 python week15_capstone/_selftest_app.py --live   # 实点问答/备课/看图/语音/诊断 B、C
streamlit run app.py                               # 仓库根薄入口（等价于 week15_capstone/app.py），http://localhost:8501
streamlit run week15_capstone/app.py               # 等价写法

# W9 加分：smolagents 版（先 pip install "smolagents==1.26.0"）
python week9/smolagents_demo.py

# W11 作业 4：复现 smolagents @tool 的参数描述截断（纯本地，不需 Key）
python week11_智能体/probe_tool_docstring.py

# W7：RAG 单问单答（先 ollama pull nomic-embed-text）
cd week7
python rag_qa.py "HSK4 词汇量要求是多少" --show

# W6：双引擎对照
cd week6
python llm.py "给《愚公移山》出一道 HSK4 阅读题" --prefer local

# W3：生成练习（无需第三方库）
python week3/vocab_tool.py
```

## 依赖

- W1–W3：无第三方依赖
- W4：`openai`、`python-dotenv`
- W5–W6：Ollama（Windows 安装包）+ `openai`、`requests`、`python-dotenv`
- W7–W8：`langchain-community`、`langchain-chroma`、`langchain-ollama`、`langchain-text-splitters`、`chromadb`，以及 `ollama pull nomic-embed-text`（274 MB）
- W9：`openai`、`python-dotenv`（手写版无额外依赖）；加分选做另需 `smolagents==1.26.0`
- W14：`faster-whisper`、`av`、`pyttsx3`（另需 `openai`、`python-dotenv`）；Whisper `small` 模型 ~461MB 自动下载到 `models/whisper/`（已忽略不入库）
- W15/W16 Capstone：`streamlit`、`openai`、`python-dotenv`、`requests`、`faster-whisper`、`av`、`pypinyin`、`jieba`、`chromadb`、`langchain-*`（清单见 `week15_capstone/requirements.txt`）
- 完整清单见根目录 `requirements.txt`（按周装即可；W8 另有自包含的 `week8/requirements.txt`）。`python setup_check.py` 会告知本周还缺哪个包。

## 约定

- **`.env` 不入库**：仓库只有 `.env.example`；`.gitignore` 已排除 `.env`、`.env.*`、`chroma_db/`、`__pycache__/`。
- **向量库不提交**：`chroma_db/` 是二进制中间产物，首次运行自动重建。
- **产物路径统一**：数据走 `weekpath.data_path()`，产物走 `weekpath.root_path()`，从任意目录运行都不丢文件。
- **密钥只用环境变量**：代码里一律 `os.getenv()`，不写死。

## 已知问题

按周记录，不藏：

- **W8**：`qwen2.5:0.5b` 读不懂四列数字表，「HSK4 词汇量」常回「资料中未提及」；小模型也不稳定写「出处：[n]」。要演示稳定请用 `qwen2.5:1.5b` 或 `prefer="api"`。完整六条见 [`week8/README.md`](week8/README.md#已知问题)。
- **W7**：检索引擎按余弦距离取 top-k，语料只覆盖等级标准节选，语法教学法类问题会拒答（这是边界，不是 bug）。
- **W5–W6**：本地模型响应慢于云端（1.5b 单问 10–25 秒），CPU 机器上更明显。
