"""
Plan + Execute 模式
===================

两阶段：
1. Planner — 收到任务后，先制定执行计划（JSON 数组）
2. Executor — 逐条执行计划中的每个步骤

对比 OpenClaw 的 sub-agent：
- Planner 类似 orchestrator，Executor 类似 leaf worker
- 每个 step 执行完后结果返回给主流程
- 最终合成所有结果
"""

import json
import re
from typing import Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from .prompts import PLANNER_SYSTEM, EXECUTOR_SYSTEM
from tools.file_tools import read_file, write_file, edit_file, list_files
from tools.search_tools import grep_search, find_files
from tools.exec_tools import exec_shell


TOOL_MAP = {
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
    "list_files": list_files,
    "grep_search": grep_search,
    "find_files": find_files,
    "exec_shell": exec_shell,
}


def _extract_json(text: str) -> Optional[list]:
    """从 LLM 输出提取 JSON 计划。"""
    # 尝试 ```json ... ``` 格式
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    # 尝试纯 JSON
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass
    return None


def run_plan_execute_agent(
    user_message: str,
    workspace: str,
    model_name: str = "gpt-4o",
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    verbose: bool = True,
) -> str:
    """
    Plan + Execute 两阶段 Agent。

    阶段1: Planner 制定计划
    阶段2: Executor 逐条执行
    """

    llm_kwargs: dict = {"model": model_name, "temperature": 0}
    if api_key:
        llm_kwargs["api_key"] = api_key
    if base_url:
        llm_kwargs["base_url"] = base_url
    if "deepseek" in model_name.lower():
        llm_kwargs["extra_body"] = {"thinking": {"type": "disabled"}}
    llm = ChatOpenAI(**llm_kwargs)

    # ────────── 阶段 1: 制定计划 ──────────
    if verbose:
        print("=" * 50)
        print("📋 阶段 1: Planner — 制定执行计划")
        print("=" * 50)

    plan_resp = llm.invoke([
        SystemMessage(content=PLANNER_SYSTEM),
        HumanMessage(content=f"任务：{user_message}\n\n请输出执行计划的 JSON 数组。"),
    ])

    plan_text = str(plan_resp.content) if plan_resp.content else ""
    plan = _extract_json(plan_text)

    if plan is None:
        if verbose:
            print(f"⚠️ Planner 未产出有效 JSON，原始输出:\n{plan_text[:500]}")
        # 降级：用 ReAct 硬编码模式处理
        from .react_loop import run_hardcoded_loop_agent
        return run_hardcoded_loop_agent(
            user_message, workspace, model_name=model_name,
            api_key=api_key, base_url=base_url, verbose=verbose,
        )

    if verbose:
        print(f"\n计划 ({len(plan)} 步骤):")
        for s in plan:
            step_num = s.get("step", "?")
            desc = s.get("description", "无描述")
            tool = s.get("tool", "?")
            print(f"  {step_num}. [{tool}] {desc}")

    # ────────── 阶段 2: 逐步执行 ──────────
    if verbose:
        print(f"\n{'='*50}")
        print("⚡ 阶段 2: Executor — 逐条执行")
        print("=" * 50)

    results: list[dict] = []

    for i, step in enumerate(plan):
        step_num = step.get("step", i + 1)
        desc = step.get("description", "")
        tool_name = step.get("tool", "")
        params = step.get("params", {})

        if verbose:
            print(f"\n--- Step {step_num}: {desc} ---")

        func = TOOL_MAP.get(tool_name)
        if func is None:
            results.append({"step": step_num, "error": f"Unknown tool: {tool_name}"})
            if verbose:
                print(f"  ❌ 未知工具: {tool_name}")
            continue

        # 注入 workspace + 过滤 None
        params = {k: v for k, v in params.items() if v is not None}
        params["workspace"] = workspace

        try:
            output = func(**params)
            results.append({"step": step_num, "ok": True, "output": output})
            if verbose:
                print(f"  ✅ {output[:300]}")
        except Exception as e:
            results.append({"step": step_num, "ok": False, "error": str(e)})
            if verbose:
                print(f"  ❌ {e}")

    # ────────── 合成最终报告 ──────────
    if verbose:
        print(f"\n{'='*50}")
        print("📊 执行总结")
        print("=" * 50)

    success_count = sum(1 for r in results if r.get("ok"))
    fail_count = len(results) - success_count

    summary_parts = [f"## 执行完成\n"]
    summary_parts.append(f"计划 {len(plan)} 步，成功 {success_count}，失败 {fail_count}\n")

    for r in results:
        s = r.get("step", "?")
        if r.get("ok"):
            output = r.get("output", "")[:300]
            plan_desc = plan[s - 1].get("description", "") if isinstance(s, int) and s <= len(plan) else ""
            summary_parts.append(f"### Step {s}: {plan_desc}\n{output}\n")
        else:
            summary_parts.append(f"### Step {s}: ❌ {r.get('error', '')}\n")

    final = "\n".join(summary_parts)
    if verbose:
        print(final)
    return final
