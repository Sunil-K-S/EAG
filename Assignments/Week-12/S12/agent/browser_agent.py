import asyncio
from typing import Optional, Dict, Any, List
from agent.agentSession import AgentSession
from mcp_servers.multiMCP import MultiMCP
from utils.utils import log_step, log_error, log_json_block
from .personal_info import PersonalInfo
from datetime import datetime
import uuid
import json
from .contextManager import ContextManager
from .browser_perception import BrowserPerception

class BrowserContext(ContextManager):
    def __init__(self, session_id: str, original_query: str):
        super().__init__(session_id, original_query)
        self.current_browser_state = None  # Add browser-specific state here
        # You can add more browser-specific fields as needed

class BrowserAgent:
    def __init__(self, browser_prompt_path: str, multi_mcp: MultiMCP, model: str = "gemini-2.0-flash"):
        self.browser_prompt_path = browser_prompt_path
        self.multi_mcp = multi_mcp
        self.model = model
        self.personal_info = PersonalInfo()
        self.browser_perception = BrowserPerception(multi_mcp)
        
        # State management
        self.state = {
            "current_url": None,
            "last_action": None,
            "error_count": 0,
            "max_retries": 3,
            "history": [],
            "ui_context": {},
            "session_id": str(uuid.uuid4())
        }

    def to_dict(self, obj):
        # If it's already a dict, return as is
        if isinstance(obj, dict):
            return obj
        # If it has a .dict() method, use it
        if hasattr(obj, "dict"):
            return obj.dict()
        # If it has a .__dict__, use it
        if hasattr(obj, "__dict__"):
            return obj.__dict__
        # If it has a .text attribute that looks like JSON, try to parse it
        if hasattr(obj, "text"):
            try:
                return json.loads(obj.text)
            except Exception:
                return {"text": obj.text}
        return str(obj)

    async def _perceive_ui(self, url: str, session: Optional[AgentSession] = None) -> dict:
        """Enhanced UI perception using DOM and AX tree."""
        log_step(f"[BrowserAgent] Perceiving UI at {url}", symbol="👁️")
        try:
            # Get enhanced page structure
            result = await self.multi_mcp.call_tool(
                tool_name="get_enhanced_page_structure",
                arguments={"url": url}
            )
            # Robustly extract dict from CallToolResult
            if hasattr(result, "content"):
                result_data = result.content
            elif hasattr(result, "data"):
                result_data = result.data
            elif hasattr(result, "result"):
                result_data = result.result
            elif hasattr(result, "to_dict"):
                result_data = result.to_dict()
            elif isinstance(result, dict):
                result_data = result
            else:
                log_error(f"[BrowserAgent] Unknown result type: {type(result)}, attributes: {dir(result)}")
                raise Exception(f"Unknown result type: {type(result)}, attributes: {dir(result)}")
            
            # Get interactive elements
            interactive = await self.multi_mcp.call_tool(
                tool_name="get_interactive_elements",
                arguments={}
            )
            if hasattr(interactive, "content"):
                interactive_data = interactive.content
            elif hasattr(interactive, "data"):
                interactive_data = interactive.data
            elif hasattr(interactive, "result"):
                interactive_data = interactive.result
            elif hasattr(interactive, "to_dict"):
                interactive_data = interactive.to_dict()
            elif isinstance(interactive, dict):
                interactive_data = interactive
            else:
                log_error(f"[BrowserAgent] Unknown interactive type: {type(interactive)}, attributes: {dir(interactive)}")
                raise Exception(f"Unknown interactive type: {type(interactive)}, attributes: {dir(interactive)}")
            
            # Handle both dict and list for result_data
            if isinstance(result_data, dict):
                content = result_data.get("content", [])
            elif isinstance(result_data, list):
                content = result_data
            else:
                content = []

            # For interactive_data, just use as is (likely a list)
            # Convert all items to dicts
            content = [self.to_dict(item) for item in content]
            if isinstance(interactive_data, list):
                interactive = [self.to_dict(item) for item in interactive_data]
            else:
                interactive = interactive_data
            perception = {
                "url": url,
                "content": content,
                "interactive": interactive,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Update UI context
            self.state["ui_context"] = perception
            
            log_json_block("Perception Result", perception)
            
            if session:
                session.add_perception_snapshot({
                    "phase": "browser_agent_perception",
                    "input": {"url": url},
                    "output": perception
                })
            
            return perception
            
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
        """Dynamic planning based on UI state and goal, with no hardcoded field names."""
        log_step("[BrowserAgent] Planning actions", symbol="📝")
        plan = []
        # Prefer structured fields if available
        elements = []
        raw = perception.get("raw_interactive", {})
        if isinstance(raw, dict):
            if "forms" in raw and isinstance(raw["forms"], list):
                elements.extend(raw["forms"])
            if "buttons" in raw and isinstance(raw["buttons"], list):
                elements.extend(raw["buttons"])
        if not elements:
            elements = perception.get("interactive", [])
        # Log all elements for debugging
        for element in elements:
            print(f"[DEBUG] Full element: {element}")
            element_type = (element.get("type", "") or "").lower()
            element_id = element.get("id", "")
            element_name = element.get("name", "")
            element_label = element.get("label", "")
            element_desc = element.get("desc", "")
            value = self.personal_info.match_field(element_label or element_name or element_desc)
            # Debug log for each field
            print(f"[DEBUG] Planning input for id={element_id}, label={element_label}, name={element_name}, desc={element_desc}, type={element_type}, value={value}")
            # --- FORCE attribute-based selection for all input_text actions ---
            attr = None
            attr_value = None
            if element.get("name") and isinstance(element["name"], str):
                attr = "name"
                attr_value = element["name"]
            elif element.get("id") and isinstance(element["id"], str):
                attr = "id"
                attr_value = element["id"]
            elif element.get("placeholder") and isinstance(element["placeholder"], str):
                attr = "placeholder"
                attr_value = element["placeholder"]
            args = {
                "index": element_id,
                "text": value
            }
            if attr and attr_value:
                args["attribute"] = attr
                args["attribute_value"] = attr_value
            print(f"[DEBUG] Planned input_text args: {args}")
            if value and (element_type in ("input", "textarea") or element.get("action") == "input_text"):
                plan.append({
                    "action": "input_text",
                    "arguments": args
                })
            elif (element_type in ("select", "select_dropdown_option") or element.get("action") == "select_dropdown_option"):
                options = element.get('options', [])
                print(f"[DEBUG] Select field options for id={element_id}: {options}")
                # Always pick a valid dropdown option, not a value from personal info
                real_options = [opt for opt in options if opt and 'select' not in opt.lower()]
                option_to_use = real_options[0] if real_options else (options[0] if options else "Sample Value")
                plan.append({
                    "action": "select_dropdown_option",
                    "arguments": {
                        "index": element_id,
                        "option_text": option_to_use
                    }
                })
        # Button logic: log and fallback
        button_candidates = []
        for element in elements:
            desc = (element.get("desc", "") or "").lower()
            label = (element.get("label", "") or "").lower()
            if element.get("action") == "click_element_by_index":
                button_candidates.append(element)
                print(f"[DEBUG] Button candidate: id={element.get('id')}, desc={desc}, label={label}")
        # Try to match by keywords
        clicked = False
        for element in button_candidates:
            desc = (element.get("desc", "") or "").lower()
            label = (element.get("label", "") or "").lower()
            if any(word in desc or word in label for word in ["continue", "submit", "next", "done", "send"]):
                plan.append({
                    "action": "click_element_by_index",
                    "arguments": {"index": element["id"]}
                })
                clicked = True
                break
        # Fallback: if only one button, click it
        if not clicked and len(button_candidates) == 1:
            plan.append({
                "action": "click_element_by_index",
                "arguments": {"index": button_candidates[0]["id"]}
            })
        log_json_block("Planned Actions", plan)
        if session:
            session.add_decision_snapshot({
                "phase": "browser_agent_planning",
                "input": {"perception": perception, "instruction": instruction},
                "output": plan
            })
        return plan

    async def _execute_plan(self, plan: list, url: str, session: Optional[AgentSession] = None) -> list:
        """Execute plan with error recovery and adaptation."""
        log_step("[BrowserAgent] Executing plan", symbol="⚙️")
        results = []
        
        for step in plan:
            try:
                # Execute action
                result = await self.multi_mcp.call_tool(
                    tool_name=step["action"],
                    arguments=step["arguments"]
                )
                
                # Update state
                self.state["last_action"] = step
                self.state["history"].append({
                    "step": step,
                    "result": result,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                results.append({
                    "step": step,
                    "result": result,
                    "status": "success"
                })
                
                if session:
                    session.add_execution_snapshot({
                        "phase": "browser_agent_action",
                        "step": step,
                        "result": result
                    })
                
                # Check if we need to re-plan
                if result.get("needs_replan", False):
                    new_perception = await self._perceive_ui(url, session)
                    new_plan = self._plan_actions(new_perception, step.get("instruction", {}), session)
                    results.extend(await self._execute_plan(new_plan, url, session))
                
            except Exception as e:
                log_error(f"[BrowserAgent] Action failed: {step['action']}: {e}")
                results.append({
                    "step": step,
                    "error": str(e),
                    "status": "error"
                })
                self.state["error_count"] += 1
                
                if session:
                    session.add_execution_snapshot({
                        "phase": "browser_agent_action",
                        "step": step,
                        "error": str(e)
                    })
                
                # Try to recover from error
                if self.state["error_count"] < self.state["max_retries"]:
                    recovery_plan = self.multi_mcp.call_tool(
                        tool_name="recover_from_error",
                        arguments={
                            "error": str(e),
                            "step": step,
                            "state": self.state
                        }
                    )
                    if recovery_plan:
                        results.extend(await self._execute_plan(recovery_plan, url, session))
        
        return results

    async def _check_goal(self, url: str, session: Optional[AgentSession] = None) -> dict:
        """Enhanced goal checking with UI state analysis."""
        log_step("[BrowserAgent] Checking goal achievement", symbol="✅")
        
        # Re-perceive UI
        perception = await self._perceive_ui(url, session=session)
        
        # Take screenshot for verification
        screenshot = await self.multi_mcp.call_tool(
            tool_name="take_screenshot",
            arguments={}
        )
        
        # Check for success indicators
        content = perception.get("content", [])
        success_indicators = [
            "thank you", "success", "submitted", "confirmation", "received"
        ]
        
        confirmation = None
        for element in content:
            text = (element.get("text", "") or "").lower()
            if any(indicator in text for indicator in success_indicators):
                confirmation = element.get("text")
                if isinstance(confirmation, dict) and 'text' in confirmation:
                    confirmation = confirmation['text']
                print(f"[DEBUG] confirmation type before strip: {type(confirmation)}, value: {confirmation}")
                if isinstance(confirmation, str):
                    confirmation = confirmation.strip()
                print(f"[DEBUG] confirmation type after strip: {type(confirmation)}, value: {confirmation}")
                break
        
        goal_achieved = confirmation is not None
        
        result = {
            "goal_achieved": goal_achieved,
            "confirmation": confirmation,
            "screenshot": screenshot,
            "perception": perception
        }
        
        log_json_block("Goal Check Result", result)
        
        if session:
            session.add_summarizer_snapshot({
                "phase": "browser_agent_goal_check",
                "input": {"url": url},
                "output": result
            })
        
        return result

    async def run(self, instruction: Dict[str, Any], session: Optional[AgentSession] = None) -> Dict[str, Any]:
        """Main execution loop: perceive and plan once, execute full plan, only replan on failure or route change."""
        log_step("[BrowserAgent] Starting run", symbol="→")
        log_json_block("Instruction", instruction)
        url = instruction.get("url")
        if not url:
            log_error("[BrowserAgent] No URL provided in instruction.")
            return {"status": "error", "message": "No URL provided in instruction."}
        ctx = BrowserContext(session_id=str(uuid.uuid4()), original_query=instruction.get("goal", url))
        ctx.globals["instruction"] = instruction
        ctx.globals["url"] = url
        try:
            # Always open the tab before first perception
            await self.multi_mcp.call_tool(
                tool_name="open_tab",
                arguments={"url": url}
            )
            # 1. Initial Perception and Planning
            perception = await self.browser_perception.run(url, session=session)
            if "error" in perception:
                return {"status": "error", "message": "Perception failed.", "details": perception}
            ctx.attach_perception("ROOT", perception)
            log_json_block("[DEBUG] Initial Perception", perception)
            max_replans = 3
            replan_count = 0
            execution_results = []
            early_exit = False
            filled_indices = set()
            while True:
                # Plan once per loop (replan only on failure)
                plan = self._plan_actions(perception, instruction, session=session)
                plan = [step for step in plan if step["arguments"].get("index") not in filled_indices]
                log_json_block("[DEBUG] Plan for this loop", plan)
                if not plan:
                    log_step("[DEBUG] No more actions to execute. Exiting main loop.")
                    break
                code_variants = {}
                for idx, step in enumerate(plan):
                    step_id = f"STEP_{idx}"
                    ctx.add_step(step_id, description=step["action"], step_type="CODE", from_node="ROOT")
                    code_variants[step_id] = {
                        f"CODE_{step_id}A": step,
                        f"CODE_{step_id}B": step,
                        f"CODE_{step_id}C": step
                    }
                # Execute the full plan in sequence
                for idx, step in enumerate(plan):
                    step_id = f"STEP_{idx}"
                    variants = code_variants.get(step_id, {})
                    variant_success = False
                    for suffix in ["A", "B", "C"]:
                        variant_key = f"CODE_{step_id}{suffix}"
                        if variant_key not in variants:
                            continue
                        variant_step = variants[variant_key]
                        try:
                            result = await self.multi_mcp.call_tool(
                                tool_name=variant_step["action"],
                                arguments=variant_step["arguments"]
                            )
                            ctx.update_step_result(step_id, self.to_dict(result))
                            execution_results.append({"step": variant_step, "variant": variant_key, "result": self.to_dict(result)})
                            log_json_block(f"[DEBUG] Success: Step {step_id} Variant {variant_key}", result)
                            variant_success = True
                            filled_indices.add(variant_step["arguments"].get("index"))
                            break
                        except Exception as e:
                            log_error(f"[BrowserAgent] Step {step_id} variant {variant_key} failed: {e}")
                            ctx.mark_step_failed(step_id, f"{variant_key}: {str(e)}")
                            execution_results.append({"step": variant_step, "variant": variant_key, "error": str(e)})
                            log_step(f"[DEBUG] Failure: Step {step_id} Variant {variant_key} - {e}")
                    if not variant_success:
                        log_error(f"[BrowserAgent] All variants failed for step {step_id}")
                        replan_count += 1
                        if replan_count > max_replans:
                            log_error("[BrowserAgent] Max replans reached. Aborting.")
                            early_exit = True
                            log_step("[DEBUG] Early exit: Max replans reached.")
                            break
                        # Re-perceive and replan if action fails
                        perception = await self.browser_perception.run(url, session=session)
                        ctx.attach_perception(step_id, perception)
                        log_json_block(f"[DEBUG] Replan triggered after failure at step {step_id}", perception)
                        break  # Restart plan loop
                    # After each action, check for route change (but do not replan unless route changes)
                    route = perception.get("route")
                    if route is not None and route != "browser":
                        early_exit = True
                        log_step(f"[DEBUG] Early exit: Route changed to {route} after step {step_id}.")
                        break
                if early_exit:
                    break
                # If we broke out of the for-loop due to a failed action, continue to replan
                if not variant_success:
                    continue
                # If all steps succeeded, break
                break
            # 4. Goal checking & summarization
            goal_check = await self._check_goal(url, session=session)
            ctx.attach_summary(goal_check)
            summary = {
                "status": "success" if goal_check["goal_achieved"] else "failure",
                "goal_analysis": goal_check,
                "message": goal_check.get("message", "Goal check completed."),
                "perception": goal_check.get("perception"),
                "history": self.state["history"]
            }
            if isinstance(summary["message"], dict) and 'text' in summary["message"]:
                summary["message"] = summary["message"]['text']
            print(f"[DEBUG] summary['message'] type before strip: {type(summary['message'])}, value: {summary['message']}")
            if isinstance(summary["message"], str):
                summary["message"] = summary["message"].strip()
            print(f"[DEBUG] summary['message'] type after strip: {type(summary['message'])}, value: {summary['message']}")
            if session:
                session.final_summary = summary
            return {
                "status": "complete",
                "perception": perception,
                "plan": plan,
                "execution_results": execution_results,
                "summary": summary,
                "context_snapshot": ctx.get_context_snapshot(),
                "state": self.state
            }
        except Exception as e:
            log_error(f"[BrowserAgent] Run failed: {e}")
            return {
                "status": "error",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
                "state": self.state
            } 