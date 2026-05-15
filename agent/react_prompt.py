"""
ReAct 模式一：Prompt 驱动（模仿 OpenClaw）
=========================================

核心思路：不写死循环逻辑，靠 System Prompt 中的 "Execution Bias" 段落
引导 LLM 自己判断何时继续、何时停止。LLM 就是编排引擎。

对比：OpenClaw 用同样的思路——system-prompt.ts 的 Execution Bias 段落
告诉模型 "Continue until done or genuinely blocked; do not finish with
a plan/promise when tools can move it forward."
"""

from typing import Optional
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool as langchain_tool

from .prompts import PROMPT_DRIVEN_REACT_SYSTEM
from tools.file_tools import read_file as _read_file, write_file as _write_file
from tools.file_tools import edit_file as _edit_file, list_files as _list_files
from tools.search_tools import grep_search as _grep_search, find_files as _find_files
from tools.exec_tools import exec_shell as _exec_shell


def build_prompt_driven_agent(
    workspace: str,
    model_name: str = "gpt-4o",
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
):
    """构建 Prompt 驱动的 ReAct Agent。

    返回 (agent_graph, checkpointer) — agent_graph 是编译好的 LangGraph，
    checkpointer 用于持久化和恢复对话。
    """

    # ── 工具工厂（把 workspace 闭包注入） ──
    @langchain_tool
    def read_file(filepath: str, offset: int = 0, limit: int = 0) -> str:
        """读取文件内容。offset=起始行号(可选), limit=最大行数(可选)"""
        kwargs = {"workspace": workspace}
        if offset:
            kwargs["offset"] = offset
        if limit:
            kwargs["limit"] = limit
        return _read_file(filepath, **kwargs)

    @langchain_tool
    def write_file(filepath: str, content: str) -> str:
        """创建或覆写文件。content=文件内容"""
        return _write_file(filepath, content, workspace=workspace)

    @langchain_tool
    def edit_file(filepath: str, old_string: str, new_string: str) -> str:
        """精确替换文件中的文本。old_string必须唯一"""
        return _edit_file(filepath, old_string, new_string, workspace=workspace)

    @langchain_tool
    def list_files(directory: str = ".") -> str:
        """列出目录内容"""
        return _list_files(directory, workspace=workspace)

    @langchain_tool
    def grep_search(pattern: str, path: str = ".", glob: str = "", ignore_case: bool = False) -> str:
        """在文件中搜索正则表达式。glob=文件名过滤, ignore_case=忽略大小写"""
        return _grep_search(pattern, path, glob or None, ignore_case, workspace=workspace)

    @langchain_tool
    def find_files(pattern: str = "*", path: str = ".") -> str:
        """按glob模式查找文件"""
        return _find_files(pattern, path, workspace=workspace)

    @langchain_tool
    def exec_shell(command: str, cwd: str = "", timeout_sec: int = 60) -> str:
        """运行shell命令。cwd=工作目录(可选,默认workspace)"""
        return _exec_shell(command, cwd or None, timeout_sec, workspace=workspace)

    tools = [read_file, write_file, edit_file, list_files, grep_search, find_files, exec_shell]

    # ── LLM ──
    llm_kwargs: dict = {"model": model_name, "temperature": 0}
    if api_key:
        llm_kwargs["api_key"] = api_key
    if base_url:
        llm_kwargs["base_url"] = base_url
    if "deepseek" in model_name.lower():
        llm_kwargs["extra_body"] = {"thinking": {"type": "disabled"}}
    llm = ChatOpenAI(**llm_kwargs)

    # ── Checkpointer（持久化会话） ──
    memory = MemorySaver()

    # ── 构建 Agent ──
    # create_react_agent 内部就是 ReAct 循环，但停止条件由 LLM 判断
    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=PROMPT_DRIVEN_REACT_SYSTEM,
        checkpointer=memory,
    )

    return agent, memory


def run_prompt_agent(
    agent,
    memory: MemorySaver,
    user_message: str,
    thread_id: str = "default",
):
    """运行 prompt-driven agent，流式返回结果。"""
    config = {"configurable": {"thread_id": thread_id}}

    final_message = ""
    for chunk in agent.stream(
        {"messages": [("user", user_message)]},
        config=config,
        stream_mode="values",
    ):
        if "messages" in chunk:
            last_msg = chunk["messages"][-1]
            # 流式打印 AI 回复
            if hasattr(last_msg, "type") and last_msg.type == "ai":
                content = last_msg.content if hasattr(last_msg, "content") else str(last_msg)
                if content and content != final_message:
                    new_part = content[len(final_message):]
                    print(new_part, end="", flush=True)
                    final_message = content

    print()  # trailing newline
    return final_message
