# 朗读偏误诊断（W14 作业 4 · 开源项目自选作业定稿）

**一句话**：把 `faster-whisper`（听）、`pypinyin`（注音拆声韵调）、`jieba`（词典判词）
三个开源项目合成一条链路，给学生的普通话朗读做「逐字筛查 + 语速停顿 + 教学建议」，
并在三个库的源码里各打了一处补丁（共 +104 行）；三条自编音频真实跑通，日志、音频、
diff 全部在仓库里。

> 定位：**教师课后复核用的筛查工具**，不是自动评分器。声调差异与漏读仍可能来自 ASR 误差，
> 输出只标「待核」，由人耳确认。

---

## 1. 目录

| 文件 | 用途 |
|---|---|
| `pron_diagnose.py` | 主程序（五步链路 + 命令行 + 纯逻辑自测） |
| `make_demo_audio.py` | 用本机 SAPI 合成三条自编测试音频（音频已入库，不必重跑） |
| `demo_audio/A_正确朗读.mp3` | 用例 A：正确朗读（21 字） |
| `demo_audio/B_声调偏误.mp3` | 用例 B：把「银行 yín háng」读成「印行 yìn háng」 |
| `demo_audio/C_漏读.mp3` | 用例 C：漏读「很好」 |
| `patches/apply_patches.py` | 给三个库打补丁（幂等）+ 打后自校验 |
| `patches/01_faster_whisper_split_cjk_words.patch` | 改造 1 的统一 diff |
| `patches/02_pypinyin_align_pinyin.patch` | 改造 2 的统一 diff |
| `patches/03_jieba_is_word.patch` | 改造 3 的统一 diff |
| `改造说明.md` | **交付物 2**：≥3 处改造（改了什么 / 为什么 / 哪文件哪段）+ 为什么单库做不到 |
| `许可证核查表.md` | **交付物 3**：代码 / 权重 / 数据分开查 |
| `改动对照.md` | **交付物 4**：diff 摘要与前后对照 |
| `AI使用披露.md` | **交付物 5**：AI 写了什么、我读了什么、改了什么 |
| `实验日志_朗读偏误诊断.txt` | **交付物 1 的运行证据**：本次完整 stdout（含 DeepSeek 建议） |

---

## 2. 安装

```bash
pip install faster-whisper av pypinyin jieba pyttsx3 openai python-dotenv
python patches/apply_patches.py        # 幂等；最后打印 verify ok 才算成功
```

- 首次运行 ASR 会自动从 hf-mirror 下载 `Systran/faster-whisper-small` 到 `models/whisper/`
  （约 461 MB，已在 `.gitignore`，不入库）。
- 只有重造演示音频（`make_demo_audio.py`）需要 `pyttsx3` 与 Windows 中文语音；跑诊断不需要。
- 教学建议可选：需要根目录 `.env` 里的 `DEEPSEEK_API_KEY`；没有就加 `--no-llm`，诊断不受影响。

---

## 3. 启动命令

```bash
cd week14_多模态/作业4_朗读偏误诊断

python pron_diagnose.py --selftest     # 纯逻辑自测：4 组断言，不需要音频/网络
python pron_diagnose.py                # 跑三条演示音频（含 DeepSeek 教学建议）
python pron_diagnose.py --no-llm       # 同上，但不调 LLM
python pron_diagnose.py --target "我昨天去银行办了事情。" --audio demo_audio/B_声调偏误.mp3
python make_demo_audio.py              # 可选：重造三条音频
```

---

## 4. 本次实测结果（2026-12-07，`实验日志_朗读偏误诊断.txt`）

| 用例 | ASR 文本 | 逐字一致 | 结论 | 语速 |
|---|---|---:|---|---:|
| A 正确朗读 | 这道题的做法真是画龙点睛。老师一讲我就明白了。 | 21/21 | 无待核项；停顿 1 处（「睛」后 0.46 s） | 257.1 字/分 |
| B 声调偏误 | 我昨天去印行办了事情。 | 9/10 | 「银 yín → 印 yìn」声母韵母相同、仅声调不同 → 待核 | 275.2 字/分 |
| C 漏读 + 同音 | 今天天气,我们去公园放风箏。 | 11/14 | 漏读「很好」2 字；「筝→箏」同音异形被 `jieba.is_word` 判为 ASR 同音误写并回填「风筝」 | 225.0 字/分 |

- 三条均实际调用本地 `faster-whisper small`（int8 / CPU），ASR 用时 2.24–5.66 s，
  音频 2–4 秒，约 **0.4–1.0× 实时**。
- 三次 DeepSeek 建议均返回（`deepseek-chat`，0.83–1.12 s / 次，费用 0.00079–0.00123 元 / 次）。
- `--selftest` 输出：`selftest ok: 4 组断言全过（同音回填 / 声调差异 / 漏读 / 风筝-风证）`。

一个值得注意的现场：第一次探针（音频为同文本另行合成）Whisper 把「画龙点睛」写成了
**「话龙点睛」**——读音完全正确，朴素逐字 diff 会误报成错字；本链路用
「逐字同音 + 目标词成词 + 识别串不成词」判定为 ASR 同音误写并回填，不计偏误。
用例 C 里的「风箏」是同一类问题的真实现场（Whisper 输出了繁体字）。

---

## 5. 这条链路怎么跑（五步）

```text
音频 mp3/wav
  → ① multimodal._decode_audio（PyAV 解码 16k 单声道）
  → ② faster-whisper small  transcribe(word_timestamps=True)     [改造 1：split_cjk_words 逐字时间]
  → ③ difflib 按字对齐「目标文本 vs ASR 文本」
  → ④ pypinyin align_pinyin：逐字 comparison                  [改造 2：initial/final/tone]
        同带调拼音 → 同音异形 → jieba.is_word 判谁成词        [改造 3]
        声母韵母同、调不同 → 声调差异（待核）
        声母/韵母不同 → 声母 / 韵母 / 声韵母差异（待核）
        缺字 → 漏读；多字 → 增读（待核）
  → ⑤ 逐字时间戳算语速 / 停顿 → DeepSeek 生成 3 条以内教学建议（可关）
```

---

## 6. 已知限制（按 11.4「已知限制」口径写清）

1. **声调差异与漏读是「待核」，不是结论**：ASR 自己就可能听错声调或吞字；工具只负责把可疑位置
   和证据（声母 / 韵母 / 声调分解、词典成词性）摆出来，必须人耳复核。
2. **只比汉字**：数字、字母、标点不参与对齐；中英混读文本会跳过非汉字部分。
3. **同音回填依赖 jieba 主词典**：目标词若不在词典（人名、校名、生造词），不会回填，退回「同音异形·待核」。
4. **`small` 模型在本机 CPU 上约 0.7–1.2× 实时**（2–5 秒语音要 2.2–5.7 秒）；整段 10 分钟课堂录音
   会明显变慢，且长音频 `word_timestamps` 更易抖动。适合课后逐句跑，不适合实时课堂。
5. **演示音频是 SAPI 合成音**（Windows 自带中文语音），文本自编；不含任何真实学生录音。
   真实使用时必须按课程红线先脱敏 / 取得授权。
6. **已接入 Capstone（2026-12-21 更新）**：`week15_capstone/app.py` 已有「④ 朗读诊断（W14 作业 4）」
   页签，直接调 `pron_diagnose.asr_with_words()` / `diagnose_text()`（可选 `llm_feedback()`）；
   实测证据见 `week15_capstone/app_实测日志.txt` 与 `week15_capstone/screenshots/04a_朗读诊断_B声调.png`。
   因此 11.5 主张「组合使用（+1）」「组合 + 创新（+3）」「带进 Capstone（+5）」。作业 4 的
   补强版本入库时（2026-12-21 白天）Capstone 尚未建，当时文档只主张 +1 / +3；当日晚 Capstone v2.0
   落成并接入本链路，口径以本条为准。
7. **依赖已改过的 site-packages**：换机器 / 重装库后要重跑 `patches/apply_patches.py`；
   改动以 `.patch` 文件为准（见 `改动对照.md`）。
8. **F0 声学证据尝试过、未采用**：写过 YIN 基频探针（逐字 F0 半音斜率），想为「声调差异」
   补物理证据；实测一声 / 二声的平均斜率符号都不稳定（+11.9 / −14.1 半音每秒，与调值预期相反）。
   根因：Whisper 逐字时间戳（词块均分）与真实音节边界差 50–150 ms、SAPI 合成音调值不严格、
   单字只有 7–14 个 F0 采样点。探针未入库，不可靠的 F0 数字也没有写进诊断结果。

---

## 7. 合规

- 代码许可：三库均为 MIT，补丁同样按 MIT 回馈；逐项核查见 `许可证核查表.md`。
- 隐私：ASR / 拼音 / 分词全在本机；只有「自编文本 + 统计数字」会发给 DeepSeek 做建议
  （`--no-llm` 可完全离线）。真实学生录音不上传任何第三方。
- 语音合成披露：演示音频由 **Windows SAPI（Microsoft Huihui Desktop）** 合成，属系统自带
  组件、**不是本项目引入的开源 TTS**；三条音频仅作自编文本的测试素材。
