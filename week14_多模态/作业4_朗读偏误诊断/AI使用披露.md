# AI 使用披露（W14 作业 4 · 交付物 5）

披露口径：① 哪些代码是 AI 写的；② 我读了没有；③ 我改了什么。不含糊写「辅助完成」。

## 1. AI 写了什么

本目录下列内容由 AI 助手（WorkBuddy）生成初稿，我再核对 / 运行：

- `pron_diagnose.py`：五步链路、`_phonetic_kind()` 分类、`_try_homophone_fix()` 同音回填、
  `compute_fluency()`、`build_feedback_prompt()`、命令行与 4 组 `--selftest` 断言。
- `patches/apply_patches.py` 与三份 `.patch`：三处库改造的代码与锚点补丁脚本。
- `make_demo_audio.py` + `demo_audio/*.mp3`：SAPI 合成的三条自编测试音频。
- `改造说明.md`、`许可证核查表.md`、`改动对照.md`、`README.md` 及 `许可证核查表.md` 里的
  许可查询命令。
- 日志中的【教学建议】三小段是**运行时由 DeepSeek API（`deepseek-chat`）生成**的，
  不是人写的，也不是离线规则拼的（见 `实验日志_朗读偏误诊断.txt` 的「引擎=api」）。

**没有用 AI 的地方**：没有用 AI 生成或克隆任何真人声音；演示音频是系统 SAPI 合成音；
没有让 AI 编造库的许可证号——许可信息是查 `dist-info`、HF 模型卡 API、GitHub API 得到的。

## 2. 我读了没有（提交前核对清单）

- 读了三处改造的**原文位置**：`faster_whisper/transcribe.py` 的 `Word` / `add_word_timestamps`、
  `pypinyin/core.py` 的 `pinyin()`、`jieba/__init__.py` 的 `get_FREQ`，确认 AI 的补丁没有改原逻辑、
  只做新增并被 `__init__.py` 导出（`patches/apply_patches.py --check` 五行全 `[已打]`）。
- 读了 `pron_diagnose.py` 的两段判定：`_phonetic_kind()`（同音 / 声调 / 声母 / 韵母 / 声韵母）
  与 `_try_homophone_fix()`（必须「目标词成词 + 识别串不成词 + 整词同音」才回填），
  确认没有把「待核」写成「确定错误」。
- 读了 `许可证核查表.md`：确认 Whisper 权重许可是单独一行（`Systran/faster-whisper-small`
  模型卡 MIT；上游 `openai/whisper-small` HF 卡 Apache-2.0 只作说明），没有写成「代码 MIT 所以权重也 MIT」。
- 读了 `实验日志_朗读偏误诊断.txt` 三条结果，和 `README.md` 第 4 节表格逐格对过
  （21/21、9/10、11/14；257.1 / 275.2 / 225.0 字每分）。

## 3. 我改了什么（口径与取舍，代码逻辑之外）

这一轮**没有手改 AI 初稿里的代码行**；我改的是方向与判定口径：

1. **方向**：把作业 4 从「改一个库」推到 11.5 组合式使用与创新——三个库合成一条链路，
   而不是停在单库的小改造（原问题是「作业 4 有没有更有创新点的」）。
2. **判定口径（最关键的一条）**：声调差异与漏读只能列「待核」，不能直接判学生读错——
   ASR 自己会听错（探针里 Whisper 把「画龙点睛」写成「话龙点睛」、把「风筝」写成「风箏」）。
   只有「同音异形 + 目标词是主词典词 + 识别串不是词」这一情形才允许回填并标为「ASR 同音误写，不计偏误」。
3. **素材口径**：三条测试音频必须是自编文本 + 合成音，不用真实学生录音；真实使用时先脱敏 / 授权。
4. **加分口径（2026-12-21 晚更新，不虚报）**：补强版入库时（2026-12-21 白天）Capstone `app.py`
   尚未建，当时只主张 11.5 的 +1（组合使用）与 +3（组合创新）；当日晚 Capstone v2.0 落成，
   「④ 朗读诊断（W14 作业 4）」页签接入本链路（`asr_with_words()` / `diagnose_text()` /
   `compute_fluency()`），实测见 `week15_capstone/app_实测日志.txt` 与
   `screenshots/04a_朗读诊断_B声调.png`，因此现一并主张 **+5（带进 Capstone）**。
5. **补强方向**：要求「更有创新点」后，先试 F0 声学证据；AI 写了两版 YIN 探针，实测一声 / 二声
   平均斜率符号与调值预期相反（逐字时间戳误差 50–150 ms、TTS 调值不严格），**F0 探针放弃、不入库**；
   改做 31 条受控评测消融，数字见 `评测日志_消融.txt`。不把测不稳的数字写进结果。

## 4. 我验了什么（可复现）

```bash
python patches/apply_patches.py --check       # 5 行 [已打]
python patches/apply_patches.py               # verify ok: yín True
python pron_diagnose.py --selftest            # selftest ok: 4 组断言全过
python pron_diagnose.py                       # 三条 demo，输出见 实验日志_朗读偏误诊断.txt
python eval_ablation.py --selftest            # selftest ok: 31 条分类/回填全部符合预期
python eval_ablation.py                       # 31/31 分类正确，输出见 评测日志_消融.txt
```

- 三条演示音频实际解码 → 本地 Whisper → 三库组合判定 → DeepSeek 建议，整条链路实际跑通（日志为证）。
- 确认 `.env` 未被提交（根目录 `.gitignore` 排除；`git status` 无 `.env`），演示音频里无真人声纹。

## 5. 一句话总结

**思路、口径和「不许把 ASR 误差算到学生头上」这条底线由我拍板；代码初稿、补丁和文档由 AI 落笔；
所有数字来自本机实际运行，没跑通的不写。**
