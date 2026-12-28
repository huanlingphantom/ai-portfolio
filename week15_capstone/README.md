# 华文小助手 · Capstone v2.0

把一学期的产出装进一个可现场演示的 Streamlit 单页：**问答（W8）+ 备课（W11）+ 多模态（W14）+
朗读偏误诊断（W14 作业 4）**，四个页签，上课时 `streamlit run` 打开即可演示。

状态：**已完成并实测**（四页签均从界面真实点击跑通，日志见 `app_实测日志.txt`）。

## 六件交付物对照

| # | 交付物 | 位置 / 链接 |
| --- | --- | --- |
| ① | Capstone v2.0 源码（tag `v2.0`） | 仓库根 `app.py`（薄入口，`streamlit run app.py`）→ `week15_capstone/app.py`；[Release v2.0](https://github.com/huanlingphantom/ai-portfolio/releases/tag/v2.0) |
| ② | README（安装 / 启动 / 已知限制） | 本文件 |
| ③ | 演示视频（≤5 分钟） | [`demo_video/华文小助手_5分钟演示.mp4`](https://github.com/huanlingphantom/ai-portfolio/blob/main/week15_capstone/demo_video/华文小助手_5分钟演示.mp4)（3:32.2，自动录屏；旁白稿与日志同目录） |
| ④ | 项目报告（约 1000 字，五段） | `项目报告_1000字.md`（项目流程 / 学科价值 / 技术亮点 / 伦理反思 / AI 使用披露） |
| ⑤ | 路演材料（3 分钟现场展示） | `路演_现场3分钟.md`（演示 90 秒 + 价值与取舍 60 秒 + 提问 30 秒）+ `路演脚本_5分钟.md` |
| ⑥ | 开源贡献记录（C1–C4） | `../week11_智能体/开源贡献记录.md` 第九节 |

## 四个页签

| 页签 | 复用模块 | 做什么 | 依赖 |
| --- | --- | --- | --- |
| ① 问答（W8） | `week8/assistant_v1.py` + `week7/rag_qa.py` | Chroma 检索 `data/` 语料 → 双引擎回答，带 `出处：[n]` | 本地 Ollama `nomic-embed-text` + DeepSeek（或回退 local） |
| ② 备课（W11） | `week11_智能体/planner_agent.py` | 4 步 Plan-then-Execute 备课单（要点/目标/框架/3 道练习） | DeepSeek |
| ③ 多模态（W14） | `week14_多模态/multimodal.py` | `deepseek-flash` 看图出题（`thinking=disabled`）；本地 `faster-whisper small` 转写 + 流利度点评 | `data/pic1.jpg`、`data/student_speech.mp3`、`models/whisper/` |
| ④ 朗读诊断（W14 作业 4） | `week14_多模态/作业4_朗读偏误诊断/pron_diagnose.py` | 逐字时间 + 声韵调比对 + 词典同音回填 → 待核表 + 语速停顿 + 可选 DeepSeek 教学建议 | 三库补丁（见下） |

`+5 带进 Capstone` 的对应：朗读诊断页签就是组合链路进入 Capstone v2.0 的接入口；
补的短板是「换用例时不污染目标文本（`on_change` 同步 `session_state`）」「`diagnose_text` 带消融开关
`fix_homophones`」「界面里把同音回填与待核分开呈现，避免把 ASR 误识算到学生头上」。

## 学期技术整合矩阵（≥3 项，每项有可验证痕迹）

| 学期技术 | 来源周 | 在 Capstone 里的落点 | 可验证痕迹 |
| --- | --- | --- | --- |
| RAG 检索问答 | W7 + W8 | ① 问答：`week7/rag_qa.py` / `week8/assistant_v1.py`，`app.py` 的 `qa_btn` | `app_实测日志.txt` ①、`screenshots/01_问答_W8.png`、`出处：[3]` |
| 双引擎与回退 | W6 | `app.py` `get_llm()` → `week6/llm.py`（`prefer="api"`，Ollama 不可用自动切） | `app_实测日志.txt`「实际引擎=api」、`week6/` 边界测试 |
| 多步规划 + 注入防护 | W11 | ② 备课：`week11_智能体/planner_agent.py`（4 步计划、`[待人工确认]`、资料指令不执行） | `screenshots/02_备课_W11.png`、`week11_智能体/注入实验记录.md` |
| 多模态 · 视觉 | W14 | ③ 看图：`deepseek-flash`（`thinking=disabled`）出题 + 评分要点 | `screenshots/03a_多模态_看图写话.png`、`week14_多模态/实验日志_*.txt` |
| 多模态 · 本地 ASR | W14 | ③ 语音：本地 `faster-whisper small` 转写 + 流利度点评 | `screenshots/03b_多模态_语音转写点评.png` |
| 三库组合 + 源码补丁 | W14 作业 4 | ④ 朗读诊断：`pron_diagnose.py`（whisper 时间戳 + pypinyin 声韵调 + jieba 同音回填） | `screenshots/04a_朗读诊断_B声调.png`、`eval_ablation.py` 31/31、`patches/apply_patches.py` |
| 形象（自绘表情） | W13 | ④ 诊断结果旁复用 `week13_小游戏/faces/*.svg`（0 待核 → correct，有待核 → explain） | `app.py` 诊断块 `W13 表情复用`、`week13_小游戏/faces/` |

## 安装

```bash
cd <仓库根目录>
pip install -r week15_capstone/requirements.txt   # 本机若走代理不通，先清 HTTP(S)_PROXY 再装
python week14_多模态/作业4_朗读偏误诊断/patches/apply_patches.py   # 幂等，应输出 verify ok: yín True
cp .env.example .env   # 填 DEEPSEEK_API_KEY（.env 已忽略，绝不入库）
```

素材脚本（需重建时）在 `week14_多模态/make_pic.py`、`week14_多模态/make_speech.py`。

## 启动

```bash
ollama serve                        # ① 问答的 RAG 嵌入（nomic-embed-text）
streamlit run app.py                # 仓库根薄入口：等价于下面一条，浏览器 http://localhost:8501
streamlit run week15_capstone/app.py
```

## 实测自检

```bash
# 渲染检查（不点按钮）
python week15_capstone/_selftest_app.py
# 实点五个按钮 + 两个诊断用例（会真实调 DeepSeek 与本机 Whisper）
HF_HUB_OFFLINE=1 python week15_capstone/_selftest_app.py --live
```

最近一次 `--live` 结果（2026-12-28 13:00 复跑，完整输出见 `app_实测日志.txt`）：

- 渲染：四页签 `exception=0 error=0 warning=0`
- ① 问答：`实际引擎=api`，1.21 s，回答中等阶段 5456 词语 / 1800 汉字 / 424 语法点，出处 `[3]`
- ② 备课：《愚公移山》四步备课单
- ③ 看图：看图写话练习 + 3 条评分要点；语音：转写 + 流利度点评
- ④ 诊断 B：「银 yín → 印 yìn」→ 声调差异，待核 1；诊断 C：漏读「很好」2 字 + `筝→箏` 同音回填 1 处
- 末行：`selftest ok: 四页签真实点击全过（问答/备课/看图/语音/诊断B/诊断C）`

## 截图（`screenshots/`）

由真实启动 `streamlit run week15_capstone/app.py` 后用 Chrome 无头点按钮采集，不是摆拍：

| 文件 | 页面状态 |
| --- | --- |
| `00_初始页.png` | 首屏（① 问答默认问题，侧栏只显示「已配置（.env）」） |
| `01_问答_W8.png` | 提问后：5456 词语 / 1800 汉字 / 424 语法点，出处 `[3]` |
| `02_备课_W11.png` | 生成备课单：《愚公移山》教学要点梳理 |
| `03a_多模态_看图写话.png` | 看图出题 + 3 条评分要点 |
| `03b_多模态_语音转写点评.png` | 语音转写文本 + 流利度框架点评 |
| `04a_朗读诊断_B声调.png` | 诊断 B：`银 yín → 印 yìn`，待核（声调差异），语速 275.2 字/分 |

## 发布：`v2.0`（annotated tag + GitHub Release）

- 标签 `v2.0`（annotated）打在收官提交上，与阶段项目一 `v1.0`（`f54d9f1`，W8）一前一后；
  Release：<https://github.com/huanlingphantom/ai-portfolio/releases/tag/v2.0>，正文见 `RELEASE_v2.0.md`
  （功能 / 安装 / 用法 / 验收证据 / 已知限制五段，与 `v1.0` 的 Release 同构）。
- 补打原因：Capstone 收官时只推了提交，未像 `v1.0` 那样打 tag 与发 Release，评分反馈「缺少 tag 2.0」。
- 拉取标签：`git fetch --tags`，核对 `git ls-remote --tags origin` 应同时有 `v1.0` 与 `v2.0`。

## 已知限制

1. **DeepSeek 不接收音频**：语音链路只能本地 `faster-whisper small`（CPU int8，约 0.3× 实时，
   模型在 `models/whisper/`，已忽略不入库）；换机器首次运行需下载约 605 MB。
2. **图像依赖 `deepseek-flash` + 关闭思考模式**：否则 `content` 为空；`.env` 若缺少 `DEEPSEEK_API_KEY`，
   问答/备课/图像/建议四类云端功能不可用（界面会报错，不会假成功）。
3. **问答 RAG 需要本机 Ollama**：`ollama serve` 未启动时页面会警告并退回不检索直接回答。
4. **无多用户、无持久化**：单机演示，不存对话；上传音频只在本机临时文件处理，用完删除。
5. **素材合规**：演示素材为自绘简笔画（`data/pic1.jpg`）与 SAPI 合成音频，无真实学生照片/录音。
6. **诊断结果定位为「待核线索」**：不是自动评分，声调差异可能来自 ASR 误识，须人耳复核。

## 相关文档

- `项目报告_1000字.md`：五段——项目流程 / 学科价值 / 技术亮点 / 伦理反思 / AI 使用披露
- `路演_现场3分钟.md`：现场 3 分钟（演示 90 秒 + 价值取舍 60 秒 + 提问 30 秒）
- `路演脚本_5分钟.md`：5 分钟逐段时间轴与台词、备用方案、预期提问
- `demo_video/`：自动录屏成片、旁白稿、录制日志；录制脚本 `make_demo_video.py`
- `RELEASE_v2.0.md`：GitHub Release `v2.0` 正文（功能 / 安装 / 用法 / 验收证据 / 已知限制）
- `Capstone启动_盘点与范围.md`：W14 作业 3 的作品清单与 v2.0 范围
- `week14_多模态/作业4_朗读偏误诊断/README.md`：组合链路与 31 条消融评测细节
