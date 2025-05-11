# modules/perception.py

from typing import List, Optional
from pydantic import BaseModel
from modules.model_manager import ModelManager
from modules.tools import load_prompt, extract_json_block
from core.context import AgentContext

import json


# Optional logging fallback
try:
    from agent import log
except ImportError:
    import datetime
    def log(stage: str, msg: str):
        now = datetime.datetime.now().strftime("%H:%M:%S")
        print(f"[{now}] [{stage}] {msg}")

model = ModelManager()


def select_perception_prompt_path(strategy: str) -> str:
    if strategy == "conservative":
        return "prompts/perception_prompt_conservative.txt"
    elif strategy == "exploratory":
        return "prompts/perception_prompt_exploratory.txt"
    elif strategy == "strategic":
        return "prompts/perception_prompt_strategic.txt"
    else:
        return "prompts/perception_prompt.txt"  # default

class PerceptionResult(BaseModel):
    intent: str
    entities: List[str] = []
    tool_hint: Optional[str] = None
    tags: List[str] = []
    selected_servers: List[str] = []  # 🆕 NEW field

async def extract_perception(user_input: str, mcp_server_descriptions: dict, last_tool: str = None, last_result: str = None, synthesis_only: bool = False, strategy: str = "default") -> PerceptionResult:
    """
    Extracts perception details and selects relevant MCP servers based on the user query and context.
    """

    server_list = []
    for server_id, server_info in mcp_server_descriptions.items():
        description = server_info.get("description", "No description available")
        server_list.append(f"- {server_id}: {description}")

    servers_text = "\n".join(server_list)

    prompt_path = select_perception_prompt_path(strategy)
    prompt_template = load_prompt(prompt_path)

    last_tool_block = f"Last tool used: {last_tool}" if last_tool else ""
    last_result_block = f"Last tool result: {last_result}" if last_result else ""
    context_state_block = "Agent is in synthesis mode: Please suggest synthesizing an answer from the last tool result." if synthesis_only else ""

    prompt = prompt_template.format(
        servers_text=servers_text,
        user_input=user_input,
        last_tool_block=last_tool_block,
        last_result_block=last_result_block,
        context_state_block=context_state_block
    )

    try:
        raw = await model.generate_text(prompt)
        raw = raw.strip()
        log("perception", f"Raw output: {raw}")

        # Try parsing into PerceptionResult
        json_block = extract_json_block(raw)
        result = json.loads(json_block)

        # If selected_servers missing, fallback
        if "selected_servers" not in result:
            result["selected_servers"] = list(mcp_server_descriptions.keys())
        print("result", result)

        return PerceptionResult(**result)

    except Exception as e:
        log("perception", f"⚠️ Perception failed: {e}")
        # Fallback: select all servers
        return PerceptionResult(
            intent="unknown",
            entities=[],
            tool_hint=None,
            tags=[],
            selected_servers=list(mcp_server_descriptions.keys())
        )


async def run_perception(context: AgentContext, user_input: Optional[str] = None):
    """
    Clean wrapper to call perception from context, now context-aware and strategy-aware.
    """
    strategy = getattr(getattr(context, "agent_profile", None), "strategy", None)
    strategy_type = getattr(strategy, "type", "default") if strategy else "default"
    return await extract_perception(
        user_input = user_input or context.user_input,
        mcp_server_descriptions=context.mcp_server_descriptions,
        last_tool=getattr(context, "last_tool", None),
        last_result=getattr(context, "last_tool_result", None),
        synthesis_only=getattr(context, "synthesis_only", False),
        strategy=strategy_type
    )

