#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""华文小助手 · 个人机部署体检报告（阶段 A 预习用）

跑法（任选其一）：
  1) 双击本文件（Windows 需已关联 .py）
  2) 终端：python env_check.py
  3) 终端：python env_check.py --json    （输出机器可读结果，便于汇总）

它做什么：
  1. 检查开发环境：Python / pip / Git / 编辑器 / 磁盘 / 内存 / GPU
  2. 检查依赖包（按周）
  3. 检查配置：.env 是否存在、变量名是否读得到（绝不显示密钥值）
  4. 检查本机可用的声音设备（麦克风 / 扬声器）
  5. 检查端口占用与常用服务端口
  6. 检查出网能力（模型 API / 代码托管 / 公网通道）
  7. 最后给出一句话结论：你这台机器现在能稳定做到哪一档

它不做什么：修改任何文件、不安装任何东西、不上传任何数据、不显示任何密钥内容。
"""
import os
import sys
import json
import shutil
import socket
import platform
import subprocess
import importlib.util

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OK, WARN, MISS = "[OK]", "[!!]", "[XX]"
rows = []
state = {
    "ram": None, "gpu": None, "gpu_vendor": None,
    "mic": None, "speaker": None,
    "ollama_ok": False, "deepseek_ok": False, "qwen_ok": False, "github_ok": False,
    "ports_free": [], "ports_used": [],
}


def add(item, ok, detail, fix=""):
    """ok: True=通过 / None=警告 / False=缺失"""
    rows.append((item, ok, detail, fix))


def run(cmd, timeout=15):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True,
                             timeout=timeout, errors="replace")
        return (out.stdout or "").strip()
    except Exception:
        return ""


# ---------------------------------------------------------------- 硬件探测
def total_ram_gb():
    try:
        if platform.system() == "Windows":
            import ctypes

            class MEMSTAT(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            s = MEMSTAT()
            s.dwLength = ctypes.sizeof(MEMSTAT)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return round(s.ullTotalPhys / (1024 ** 3), 1)
        if platform.system() == "Darwin":
            v = run(["sysctl", "-n", "hw.memsize"])
            return round(int(v) / (1024 ** 3), 1) if v.isdigit() else None
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal:"):
                return round(int(line.split()[1]) / (1024 ** 2), 1)
    except Exception:
        return None
    return None


def free_disk_gb(path="."):
    try:
        if hasattr(os, "statvfs"):
            st = os.statvfs(path)
            return round(st.f_bavail * st.f_frsize / (1024 ** 3), 1)
        import ctypes
        free = ctypes.c_ulonglong()
        ctypes.windll.kernel32.GetDiskFreeSpaceExW(
            ctypes.c_wchar_p(os.path.abspath(path)), None, None, ctypes.byref(free))
        return round(free.value / (1024 ** 3), 1)
    except Exception:
        return None


def detect_gpu():
    """返回 (名称, 是否独显)。尽力而为，读不到就返回 (None, None)。"""
    system = platform.system()
    if system == "Windows":
        out = run(["powershell", "-NoProfile", "-Command",
                   "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name"],
                  timeout=25)
        names = [x.strip() for x in out.splitlines() if x.strip()]
        if not names:
            return None, None
        joined = " / ".join(names)
        discrete = any(k in joined.lower() for k in
                       ("nvidia", "geforce", "rtx", "radeon rx", "arc a", "quadro"))
        return joined, discrete
    if system == "Darwin":
        out = run(["system_profiler", "SPDisplaysDataType"], timeout=25)
        name = out.split("Chipset Model:")[1].strip().splitlines()[0] \
            if "Chipset Model:" in out else None
        return name, None
    if shutil.which("nvidia-smi"):
        out = run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"])
        if out:
            return out.splitlines()[0].strip(), True
    return None, None


def detect_audio():
    """探测麦克风与扬声器是否存在。返回 (麦克风, 扬声器)。"""
    system = platform.system()
    mic = speaker = None
    if system == "Windows":
        out = run(["powershell", "-NoProfile", "-Command",
                   "Get-CimInstance Win32_SoundDevice | Select-Object -ExpandProperty Name"],
                  timeout=25)
        names = [x.strip() for x in out.splitlines() if x.strip()]
        mic = bool(names)
        speaker = bool(names)
    elif system == "Darwin":
        out = run(["system_profiler", "SPAudioDataType"], timeout=25)
        mic = "Input:" in out
        speaker = "Output:" in out
    else:
        if shutil.which("arecord"):
            out = run(["arecord", "-l"], timeout=10)
            mic = "card" in out.lower()
        if shutil.which("aplay"):
            out = run(["aplay", "-l"], timeout=10)
            speaker = "card" in out.lower()
    return mic, speaker


def port_free(port, host="127.0.0.1"):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def net_ok(host, port=443, timeout=4):
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- 结论判定
def verdict():
    """根据体检结果给出你能做到哪一档的结论。"""
    ram = state["ram"] or 0
    gpu = state["gpu"]
    discrete = state["gpu_vendor"]
    mic = state["mic"]
    net = state["deepseek_ok"] or state["qwen_ok"]

    lines = []
    # 形态档位（阶段 A→D 的 L0/L1/L2）
    if net:
        lines.append("阶段A Web 对话界面：可以（L0/L1 都要用）")
    else:
        lines.append("阶段A Web 对话界面：模型 API 不通，先解决出网或改用本地 Ollama")
    if net or state["ollama_ok"]:
        lines.append("阶段B 2D 形象（口型+表情）：可以（纯 CPU，无需显卡）")
    else:
        lines.append("阶段B 2D 形象：需要先有可用的模型来源")
    if discrete and ram >= 8:
        lines.append("阶段B 视频数字人：可能可行（检测到独显 %s，显存仍需实测确认）" % gpu)
    else:
        lines.append("阶段B 视频数字人：本地不可行，走云 GPU 或教师演示端（不影响评分）")
    if mic:
        lines.append("阶段C 语音输入输出：可以（已检测到声音设备）")
    else:
        lines.append("阶段C 语音输入输出：未检测到麦克风，请检查系统声音设置")
    if state["github_ok"] or net:
        lines.append("阶段D 多端同步：可以（你的电脑即服务端，用隧道让手机连上）")
    else:
        lines.append("阶段D 多端同步：出网不可用，手机无法经隧道连上——先解决网络再验收")

    route = "C"
    if ram >= 16 and state["ollama_ok"]:
        route = "A"
    elif ram >= 8:
        route = "B"
    if not net and not state["ollama_ok"]:
        route = "C（离线受限）"
    return route, lines


def main():
    print("=" * 66)
    print("华文小助手 · 个人机部署体检报告（阶段 A 预习）")
    print("=" * 66)
    base = os.path.dirname(os.path.abspath(__file__))

    # 当前解释器路径：排查「命令行能跑、VS Code 跑不通」的第一证据。
    # 常见坑：VS Code 选了另一个 Python（如 uv 托管的 3.14），包装在了 A 环境、
    # 运行用的是 B 环境 → No module named 'mcp'。一眼看清用的是哪个解释器。
    print("当前解释器：%s" % sys.executable)
    print("当前版本：%s" % platform.python_version())
    if ".venv" in sys.executable.replace("\\", "/"):
        print("环境类型：项目虚拟环境 .venv（推荐，包都装这里）")
    else:
        print("环境类型：系统解释器（注意：VS Code 若选了另一个解释器，包可能不在这个环境）")
    print("-" * 66)

    # 1. 基础工具
    v = sys.version_info
    add("Python", v >= (3, 9), platform.python_version(),
        "建议 Python 3.10+（安装时勾选 Add to PATH）" if v < (3, 9) else "")
    add("pip", importlib.util.find_spec("pip") is not None, "可用",
        "python -m ensurepip" if importlib.util.find_spec("pip") is None else "")
    git = shutil.which("git")
    add("Git", bool(git),
        (run(["git", "--version"]).replace("git version", "").strip() if git else "未找到"),
        "" if git else "安装 Git：https://git-scm.com/download/win")
    code = shutil.which("code")
    add("编辑器（可选）", True if code else None,
        "VS Code 已安装" if code else "未检测到 VS Code（其他编辑器亦可）", "")

    # 2. 依赖包
    pkgs = [("openai", "W4+"), ("dotenv", "W4+"), ("requests", "W5+"), ("ollama", "W5+"),
            ("langchain", "W7+"), ("chromadb", "W7+"), ("mcp", "W10"),
            ("fastapi", "阶段A"), ("uvicorn", "阶段A"), ("websockets", "阶段A"),
            ("streamlit", "W15")]
    for name, wk in pkgs:
        found = importlib.util.find_spec(name) is not None
        add("包 %s（%s）" % (name, wk), True if found else None,
            "已安装" if found else "未安装（该周前 pip install %s）" % name,
            "" if found else "pip install %s" % name)

    # 3. 配置（只读变量名，绝不显示值）
    env_path = os.path.join(base, ".env")
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path, override=False)
    except Exception:
        pass
    if not os.path.exists(env_path):
        add(".env 文件", None, "不存在", "复制 .env.example 为 .env 并填入你的密钥")
    else:
        keys = []
        try:
            for line in open(env_path, encoding="utf-8"):
                if "=" in line and not line.strip().startswith("#"):
                    k = line.split("=", 1)[0].strip()
                    if k:
                        keys.append(k)
        except Exception:
            pass
        real = [k for k in keys if os.getenv(k)]
        add(".env 文件", True if real else None,
            "已存在，检测到 %d 个有效变量" % len(real) if real else "已存在但未读到有效变量",
            "" if real else "确认变量名拼写正确、值不带引号与空格")

    # 4. 代码包完整性
    for f in ["weekpath.py", "requirements.txt", ".env.example", ".gitignore",
              "week09_工具调用/tool_agent.py"]:
        add("文件 %s" % f, os.path.exists(os.path.join(base, f)),
            "存在" if os.path.exists(os.path.join(base, f)) else "缺失", "")

    # 5. 硬件
    ram = total_ram_gb()
    state["ram"] = ram
    add("物理内存", None if ram is None else (ram >= 8),
        ("%.1f GB —— %s" % (ram, "可跑 8B 量化模型" if ram >= 16 else
                            "可跑小模型，建议 1.5B 以下" if ram >= 8 else
                            "偏低，本地模型只做演示，主线走云端"))
        if ram is not None else "无法读取",
        "" if (ram or 0) >= 8 else "内存低于 8GB：本地部署降级为演示，主线交付不受影响")
    disk = free_disk_gb(base)
    add("可用磁盘", (disk or 0) >= 5, "%.1f GB" % (disk or 0),
        "" if (disk or 0) >= 5 else "清理空间（本地模型每个约 0.5–1.5 GB）")

    gpu, discrete = detect_gpu()
    state["gpu"] = gpu
    state["gpu_vendor"] = discrete
    add("显卡", True if gpu else None,
        "%s%s" % (gpu, "（独立显卡）" if discrete else "（集成显卡）") if gpu else "未读取到显卡信息",
        "" if discrete else "集成显卡不影响主线；阶段 B 的视频数字人走云 GPU")

    # 6. 声音设备（阶段 C 前提）
    mic, speaker = detect_audio()
    state["mic"] = mic
    state["speaker"] = speaker
    add("麦克风", True if mic else None,
        "已检测到声音设备" if mic else "未检测到录音设备",
        "" if mic else "检查系统「设置 → 声音 → 输入」，并确认未被静音")
    add("扬声器", True if speaker else None,
        "可用" if speaker else "未检测到输出设备",
        "" if speaker else "检查系统「设置 → 声音 → 输出」")
    add("浏览器麦克风权限", None,
        "需在浏览器弹窗里允许；注意：非 localhost 的 http 页面无法获取麦克风，"
        "必须用 https（阶段 D 的隧道正好提供 https）", "")

    # 7. 端口
    for p, who in [(8000, "阶段A 会话服务"), (8501, "Streamlit"), (11434, "Ollama")]:
        free = port_free(p)
        (state["ports_free"] if free else state["ports_used"]).append(p)
        add("端口 %d（%s）" % (p, who), True if free else None,
            "空闲" if free else "已被占用",
            "" if free else "换端口启动，或关掉占用它的程序")

    # 8. Ollama（本地兜底）
    oll = shutil.which("ollama")
    if not oll:
        add("Ollama（本地模型兜底）", None, "未安装",
            "W5 本地部署需要；不装也不影响，主线走云端 API")
    else:
        add("Ollama", True, "已安装")
        if net_ok("127.0.0.1", 11434, timeout=2):
            models = run(["ollama", "list"])
            n = max(len(models.splitlines()) - 1, 0)
            add("Ollama 服务", True, "运行中，已装模型 %d 个" % n)
            state["ollama_ok"] = True
        else:
            add("Ollama 服务", False, "未运行", "启动 Ollama 应用后重试")

    # 9. 出网
    state["deepseek_ok"] = net_ok("api.deepseek.com")
    state["qwen_ok"] = net_ok("token-plan.maas.qianwenaiapi.com")
    state["github_ok"] = net_ok("github.com")
    add("出网 api.deepseek.com", state["deepseek_ok"],
        "可达" if state["deepseek_ok"] else "不可达",
        "" if state["deepseek_ok"] else "检查代理/防火墙；或改用 Token Plan / 本地 Ollama")
    add("出网 token-plan.maas.qianwenaiapi.com", state["qwen_ok"],
        "可达" if state["qwen_ok"] else "不可达",
        "" if state["qwen_ok"] else "W14 多模态默认通道；不可达时检查代理/防火墙")
    add("出网 github.com", state["github_ok"],
        "可达" if state["github_ok"] else "不可达",
        "" if state["github_ok"] else "可先本地 commit，恢复后再 push")
    add("出网 gitee.com", net_ok("gitee.com"),
        "可达" if net_ok("gitee.com") else "不可达", "")

    # ---- 输出 ----
    print()
    w = max(len(r[0]) for r in rows)
    for item, ok, detail, fix in rows:
        mark = OK if ok is True else (WARN if ok is None else MISS)
        print("%s  %-*s  %s" % (mark, w, item, detail))
        if fix and ok is not True:
            print("        -> 处理：%s" % fix)
    print()

    miss = [r for r in rows if r[1] is False]
    warn = [r for r in rows if r[1] is None]
    print("-" * 66)
    print("通过 %d 项 / 警告 %d 项 / 缺失 %d 项" %
          (sum(1 for r in rows if r[1] is True), len(warn), len(miss)))
    if miss:
        print("必须先解决（缺失项）：")
        for r in miss:
            print("   - %s" % r[0])
    elif warn:
        print("核心环境已就绪；警告项多为「本周还没用到」，按需安装即可。")
    else:
        print("全部就绪。")
    print("-" * 66)

    route, lines = verdict()
    print()
    print("=" * 66)
    print("你的机器现在能稳定做到：")
    for ln in lines:
        print("   · %s" % ln)
    print("配置路径：%s 路径（与课程既有的 A/B/C 分档一致）" % route)
    print("=" * 66)

    if "--json" in sys.argv:
        out = {
            "python": platform.python_version(),
            "system": platform.system(),
            "ram_gb": state["ram"],
            "gpu": state["gpu"],
            "gpu_discrete": state["gpu_vendor"],
            "mic": state["mic"],
            "speaker": state["speaker"],
            "ollama_running": state["ollama_ok"],
            "net_deepseek": state["deepseek_ok"],
            "net_github": state["github_ok"],
            "ports_free": state["ports_free"],
            "ports_used": state["ports_used"],
            "pass_count": sum(1 for r in rows if r[1] is True),
            "warn_count": len(warn),
            "miss_count": len(miss),
            "route": route,
        }
        with open(os.path.join(base, "env_report.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print("机器可读结果已写入：env_report.json（可提交此文件作为预习证据）")

    print()
    print("提示：本脚本不显示任何密钥内容。需要帮助就把本段输出截图发给老师。")
    if "--no-pause" not in sys.argv:
        try:
            input("\n按回车键退出...")
        except Exception:
            pass


if __name__ == "__main__":
    main()
