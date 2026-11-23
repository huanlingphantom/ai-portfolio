# W10 最小客户端：把服务端当子进程拉起 → 发现工具 → 调用
# 依赖：pip install "mcp[cli]"
# 用法（在 week10_MCP 目录）：
#   python demo_client.py                     # 固定演示：列工具 + 调 2 次
#   python demo_client.py --interactive        # 手动输入：hsk_level 把 / count_by_level 4
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main(interactive=False):
    # command 用当前解释器，避免"装库的 python"和"跑脚本的 python"不是同一个
    params = StdioServerParameters(command=sys.executable, args=["hsk_mcp_server.py"])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()          # 第一步：发现
            print("工具列表：", [t.name for t in tools.tools])
            for t in tools.tools:
                # mcp 1.x 字段叫 inputSchema，2.x 改成 input_schema，这里两种都认
                schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {}
                props = schema.get("properties", {}) if isinstance(schema, dict) else {}
                print("  - %-16s 参数：%s | %s" % (t.name, list(props), (t.description or "").strip()))

            if not interactive:
                res = await s.call_tool("hsk_level", {"word": "把"})      # 第二步：调用
                print("hsk_level('把')        →", res.content[0].text)
                res = await s.call_tool("count_by_level", {"level": "4"})
                print("count_by_level('4')    →", res.content[0].text)
                res = await s.call_tool("list_by_level", {"level": "1"})
                print("list_by_level('1')     →", res.content[0].text)
                return

            print("\n输入「工具名 参数」，例如：hsk_level 把 ／ count_by_level 4（空行退出）")
            while True:
                line = input("> ").strip()
                if not line:
                    break
                name, _, arg = line.partition(" ")
                key = "word" if name == "hsk_level" else "level"
                try:
                    res = await s.call_tool(name, {key: arg.strip()})
                    print("  ", res.content[0].text)
                except Exception as e:
                    print("   调用失败：", type(e).__name__, e)


if __name__ == "__main__":
    asyncio.run(main("--interactive" in sys.argv))
