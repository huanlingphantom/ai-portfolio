# W10 实验 3 · mcp_practice.md

> 三样：配置记录 / 调用证据 / 三者辨析。全部为本机 2026-11-23 实跑原文。
> 环境：Windows 11 · Python 3.13.14（托管 venv）· `mcp 2.3.0` · 服务端 `week10_MCP/hsk_mcp_server.py`

## 一、配置记录

### 客户端 A：桌面客户端的 JSON 配置

```json
{
  "mcpServers": {
    "hsk-tools": {
      "command": "C:\\Users\\huanl\\.workbuddy\\binaries\\python\\envs\\default\\Scripts\\python.exe",
      "args": ["C:\\Users\\huanl\\Downloads\\华文小助手_代码骨架\\week10_MCP\\hsk_mcp_server.py"]
    }
  }
}
```

两处故意写成绝对路径：

- **`command` 写解释器全路径**，不写 `python`。因为 `mcp` 装在托管 venv 里，客户端若用系统 `python` 拉起服务端，会直接
  `ModuleNotFoundError: No module named 'mcp'`——这正是讲义第八节列的第一个坑。
- **`args` 写脚本全路径**，因为服务端里 `weekpath.data_path("生词表.csv")` 按脚本位置找 `data/`，客户端的工作目录与 `week10_MCP/` 无关。

### 客户端 B：自写最小客户端 `demo_client.py`（stdio 子进程）

不依赖任何图形客户端，把「发现 → 调用」两步摊开看：

```python
params = StdioServerParameters(command=sys.executable, args=["hsk_mcp_server.py"])
async with stdio_client(params) as (r, w):
    async with ClientSession(r, w) as s:
        await s.initialize()
        tools = await s.list_tools()                        # 第一步：发现
        res = await s.call_tool("hsk_level", {"word": "把"})  # 第二步：调用
```

`command` 用 `sys.executable`——保证「装库的 python」和「被拉起的 python」是同一个。

> 踩坑记录：`mcp 2.x` 的 `Tool` 字段叫 `input_schema`（1.x 叫 `inputSchema`），照旧教程写 `t.inputSchema` 会
> `AttributeError: 'Tool' object has no attribute 'inputSchema'`。脚本里两个名字都认。

## 二、调用证据

```text
$ python demo_client.py
工具列表： ['hsk_level', 'list_by_level', 'count_by_level']
  - hsk_level        参数：['word'] | 查询某个词属于 HSK 几级。
  - list_by_level    参数：['level'] | 列出某一 HSK 等级的全部词汇。
  - count_by_level   参数：['level'] | 统计某一 HSK 等级有多少个词，并列出这些词。
hsk_level('把')        → 把 -> 3 级
count_by_level('4')    → HSK 4 级：4 个词 —— 把字句、商量、感动、坚持
list_by_level('1')     → 该等级暂无词汇
```

`list_by_level('1')` 返回空是**数据事实**，不是 bug：本仓库 `data/生词表.csv` 只有 13 个词（3/4/5/6 级），没有一级词。

协议层原始报文（`initialize` / `tools/list` / `tools/call` 的 JSON）见 `预习记录.md` 第 3 节；`tools/list` 里能看到
`inputSchema.properties.word` 是 `@mcp.tool()` 从类型注解 `word: str` 自动生成的——这就是「客户端怎么知道参数」的答案。

## 三、三者辨析三句话（照讲义第三节口径）

| 三句话 | 字数 | 在哪一侧 | 解决什么 | 谁定接口 | 本课程对应 |
|---|---|---|---|---|---|
| **Function Calling：模型侧机制，把「调什么工具」说成结构化调用。** | 18 | 模型侧 | 模型怎么「点名」要调哪个工具 | 模型与应用之间的调用格式 | W9 `tool_agent.py` 的 `TOOLS` 字典与 `run()` |
| **MCP：工具侧协议，统一工具的发现与调用方式。** | 17 | 工具侧 | 工具怎么被统一发现和调用 | 工具提供方与使用方之间的协议 | W10 `hsk_mcp_server.py` 与客户端配置 |
| **普通 API：程序侧写死，调什么、何时调由代码决定。** | 18 | 程序侧 | 代码怎么直接请求一个服务 | 服务提供方的 API 文档 | W4 `week4_api_bot.py` 调 DeepSeek |

判分红线自查：**MCP ≠ 模型压缩、≠ 量化（Quantization）**。两个缩写撞脸，但第 5 讲的量化是模型体积问题，跟本讲无关。

## 四、第 3 个工具（作业 2）

```python
@mcp.tool()
def count_by_level(level: str) -> str:
    """统计某一 HSK 等级有多少个词，并列出这些词。"""
```

- **输入**：`level`（字符串，如 `"3"` / `"4"`）。类型注解 `str` 决定客户端看到的 `inputSchema` 里 `level` 必填。
- **输出**：
  - 有该级词：`HSK 4 级：4 个词 —— 把字句、商量、感动、坚持`
  - 无该级词：`HSK 1 级：0 个词（生词表里没有这一级）`
- **为什么返回「数量 + 清单」而不是只返回数字**：模型拿到清单就能顺带回答「HSK4 都有哪些词」，不用再调一次
  `list_by_level`——少一次往返，少一次模型自己编词的机会（W9 会诊里那条教训：工具输出越薄，模型的记忆就越多）。
- **验证**：`demo_client.py` 的工具列表出现第三个工具，且 `count_by_level('4')` 返回如上（见第二节原文）。

**没做 `get_example` 的原因（数据对不上）**：讲义推荐它「返回生词表里的例句字段」，但本仓库 `data/生词表.csv` 的字段是
`词汇 / HSK等级 / 词性 / 释义 / 备注`，**没有例句字段**；例句在另一个文件 `data/例句库.csv`（字段 `句子 / 目标词 / 来源`）。
硬按讲义的字面实现只会返回空串，所以选了 `count_by_level`。如果要做 `get_example`，正确做法是读 `例句库.csv` 并按
`目标词` 过滤——一行 `if row["目标词"] == word`，但那是第 4 个工具的事。

## 五、安全自查

- 配置示例里没有密钥；`hsk-tools` 完全离线，只读本地 `data/生词表.csv`，不发任何网络请求。
- 讲义第七节那条「服务端是别人写的代码」：本服务端只 `open()` 一个相对 `data/` 的 CSV，没有 `subprocess`、没有网络调用——
  接第三方 server 之前，先看它 `import` 了什么、`open` 了什么。
- `.env` 未入库（`git status` 里没有 `.env`）。
