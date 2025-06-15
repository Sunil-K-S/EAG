import asyncio
from typing import Optional, Dict, Any
from agent.agentSession import AgentSession
from mcp_servers.multiMCP import MultiMCP
from utils.utils import log_step, log_error, log_json_block

class BrowserAgent:
    def __init__(self, browser_prompt_path: str, multi_mcp: MultiMCP, model: str = "gemini-2.0-flash"):
        self.browser_prompt_path = browser_prompt_path
        self.multi_mcp = multi_mcp
        self.model = model
        # TODO: Add any other initialization needed (e.g., LLM, tool registry)

    async def _perceive_ui(self, url: str, session: Optional[AgentSession] = None) -> dict:
        """
        Use the MCP/browser automation interface to get the page structure for the given URL.
        Returns a structured representation of the UI (fields, buttons, etc.).
        """
        log_step(f"[BrowserAgent] Perceiving UI at {url}", symbol="👁️")
        try:
            # Example: Call the MCP tool to get enhanced page structure
            # This assumes the MultiMCP interface has a method/function for this
            # You may need to adapt this to your actual MCP API
            result = await self.multi_mcp.call_tool(
                tool_name="get_enhanced_page_structure",
                tool_arguments={"url": url}
            )
            log_json_block("Perception Result", result)
            # Session traceability
            if session:
                session.add_perception_snapshot({
                    "phase": "browser_agent_perception",
                    "input": {"url": url},
                    "output": result
                })
            # TODO: Optionally, make an LLM call here for advanced perception/interpretation
            return result
        except Exception as e:
            log_error(f"[BrowserAgent] Perception failed: {e}")
            if session:
                session.add_perception_snapshot({
                    "phase": "browser_agent_perception",
                    "input": {"url": url},
                    "error": str(e)
                })
            return {"error": str(e)}

    FIELD_TYPE_EXAMPLES = {
        "email": "test@example.com",
        "name": "John Doe",
        "first": "John",
        "last": "Doe",
        "phone": "123-456-7890",
        "address": "123 Main St",
        "comment": "This is a sample comment.",
        "message": "Hello, this is a test.",
        "inquiry": "Sales Inquiry",
        "default": "Sample Value"
    }

    def infer_field_type(self, label: str) -> str:
        label = (label or "").lower()
        for key in self.FIELD_TYPE_EXAMPLES:
            if key in label:
                return key
        return "default"

    def _plan_actions(self, perception: dict, instruction: dict, session: Optional[AgentSession] = None) -> list:
        """
        Generalized: Analyze the perceived UI and build a plan (list of steps) to fill and submit the form.
        Each step is a dict with action type, target, and value (if needed).
        """
        log_step("[BrowserAgent] Planning actions based on perception (generalized)", symbol="📝")
        plan = []
        content = perception.get("content", [])

        for element in content:
            if element.get("type") in ("input", "select"):
                label = (
                    element.get("label") or
                    element.get("name") or
                    element.get("placeholder") or
                    element.get("id") or
                    ""
                )
                field_type = self.infer_field_type(label)
                value = self.FIELD_TYPE_EXAMPLES.get(field_type, self.FIELD_TYPE_EXAMPLES["default"])
                action = "input_text" if element.get("type") == "input" else "select_dropdown_option"
                plan.append({
                    "action": action,
                    "target": element.get("id"),
                    "value": value,
                    "label": label,
                    "field_type": field_type
                })
        # Find and add the submit button step
        for element in content:
            if element.get("type") == "button" and "submit" in (element.get("role", "") + element.get("label", "")).lower():
                plan.append({
                    "action": "click_button",
                    "target": element.get("id"),
                    "label": element.get("label", "submit")
                })
                break
        # Fallback: if no submit button found, add a generic submit step
        if not any(step["action"] == "click_button" for step in plan):
            plan.append({
                "action": "click_button",
                "target": None,
                "label": "submit (fallback)"
            })

        log_json_block("Planned Actions", plan)
        if session:
            session.add_decision_snapshot({
                "phase": "browser_agent_planning",
                "input": {"perception": perception, "instruction": instruction},
                "output": plan
            })
        # TODO: Optionally, make an LLM call here for advanced planning/step generation
        return plan

    async def _execute_plan(self, plan: list, url: str, session: Optional[AgentSession] = None) -> list:
        """
        Execute each step in the plan using the MCP/browser automation interface.
        Returns a list of action results.
        """
        log_step("[BrowserAgent] Executing plan actions", symbol="⚙️")
        results = []
        for step in plan:
            action = step["action"]
            target = step["target"]
            value = step.get("value")
            label = step.get("label")
            try:
                if action == "input_text":
                    result = await self.multi_mcp.call_tool(
                        tool_name="input_text",
                        tool_arguments={"element_id": target, "value": value, "url": url}
                    )
                elif action == "select_dropdown_option":
                    result = await self.multi_mcp.call_tool(
                        tool_name="select_dropdown_option",
                        tool_arguments={"element_id": target, "value": value, "url": url}
                    )
                elif action == "click_button":
                    result = await self.multi_mcp.call_tool(
                        tool_name="click_element_by_index",
                        tool_arguments={"element_id": target, "url": url}
                    )
                else:
                    result = {"error": f"Unknown action: {action}"}
                log_json_block(f"Action Result: {action} ({label})", result)
                results.append({"step": step, "result": result})
                if session:
                    session.add_execution_snapshot({
                        "phase": "browser_agent_action",
                        "step": step,
                        "result": result
                    })
            except Exception as e:
                log_error(f"[BrowserAgent] Action failed: {action} ({label}): {e}")
                results.append({"step": step, "error": str(e)})
                if session:
                    session.add_execution_snapshot({
                        "phase": "browser_agent_action",
                        "step": step,
                        "error": str(e)
                    })
                # TODO: Add error handling, retries, and fallback logic
        return results

    async def _check_goal(self, url: str, session: Optional[AgentSession] = None) -> dict:
        """
        Re-perceive the UI after executing actions to check for confirmation or success.
        Returns a dict with goal status and any confirmation message found.
        """
        log_step("[BrowserAgent] Checking goal achievement (re-perceiving UI)", symbol="✅")
        perception = await self._perceive_ui(url, session=session)
        # Simple heuristic: look for confirmation message or success indicator in content
        content = perception.get("content", [])
        confirmation = None
        for element in content:
            text = (element.get("text") or "").lower()
            if any(word in text for word in ["thank you", "success", "submitted", "confirmation", "received"]):
                confirmation = element.get("text")
                break
        goal_achieved = confirmation is not None
        log_json_block("Goal Check Result", {"goal_achieved": goal_achieved, "confirmation": confirmation})
        if session:
            session.add_summarizer_snapshot({
                "phase": "browser_agent_goal_check",
                "input": {"url": url},
                "output": {"goal_achieved": goal_achieved, "confirmation": confirmation}
            })
        return {"goal_achieved": goal_achieved, "confirmation": confirmation, "perception": perception}

    async def run(self, instruction: Dict[str, Any], session: Optional[AgentSession] = None) -> Dict[str, Any]:
        """
        Main entry point for the BrowserAgent. Receives a high-level instruction and session.
        Internally loops through perception, planning, and action steps until the goal is achieved or fails.
        """
        log_step("[BrowserAgent] Starting run() with instruction:", symbol="→")
        log_json_block("Instruction", instruction)
        
        url = instruction.get("url")
        if not url:
            log_error("[BrowserAgent] No URL provided in instruction.")
            return {"status": "error", "message": "No URL provided in instruction."}

        # 1. Initial Perception
        perception = await self._perceive_ui(url, session=session)
        if "error" in perception:
            return {"status": "error", "message": "Perception failed.", "details": perception}

        # 2. Plan actions
        plan = self._plan_actions(perception, instruction, session=session)

        # 3. Execute actions
        execution_results = await self._execute_plan(plan, url, session=session)

        # 4. Goal checking & summarization
        goal_check = await self._check_goal(url, session=session)
        summary = {
            "status": "success" if goal_check["goal_achieved"] else "failure",
            "confirmation": goal_check["confirmation"],
            "message": "Form submitted and confirmation received." if goal_check["goal_achieved"] else "Form submission may have failed. No confirmation detected.",
            "perception": goal_check["perception"]
        }

        # 5. Log final summary to session
        if session:
            session.final_summary = summary

        return {
            "status": "complete",
            "perception": perception,
            "plan": plan,
            "execution_results": execution_results,
            "summary": summary
        } 