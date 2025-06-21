import json
from datetime import datetime
from utils.utils import log_step, log_error, log_json_block
import re

class BrowserPerception:
    def __init__(self, multi_mcp):
        self.multi_mcp = multi_mcp

    async def run(self, url: str, session=None) -> dict:
        """Enhanced browser-specific perception: DOM, interactive elements, and browser state."""
        log_step(f"[BrowserPerception] Perceiving UI at {url}", symbol="👁️")
        try:
            # Get enhanced page structure (DOM, AX tree, etc.)
            result = await self.multi_mcp.call_tool(
                tool_name="get_enhanced_page_structure",
                arguments={"url": url}
            )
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
                log_error(f"[BrowserPerception] Unknown result type: {type(result)}, attributes: {dir(result)}")
                raise Exception(f"Unknown result type: {type(result)}, attributes: {dir(result)}")

            # Get interactive elements (structured output)
            interactive = await self.multi_mcp.call_tool(
                tool_name="get_interactive_elements",
                arguments={"structured_output": True}
            )
            # Parse the returned JSON string into a list of dicts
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
                log_error(f"[BrowserPerception] Unknown interactive type: {type(interactive)}, attributes: {dir(interactive)}")
                raise Exception(f"Unknown interactive type: {type(interactive)}, attributes: {dir(interactive)}")

            # Handle if interactive_data is a list of TextContent objects
            if isinstance(interactive_data, list) and interactive_data and hasattr(interactive_data[0], "text"):
                try:
                    interactive_data = json.loads(interactive_data[0].text)
                except Exception as e:
                    log_error(f"[BrowserPerception] Failed to parse TextContent[0].text as JSON: {e}")
                    interactive_data = []
            elif hasattr(interactive_data, "text"):
                try:
                    interactive_data = json.loads(interactive_data.text)
                except Exception as e:
                    log_error(f"[BrowserPerception] Failed to parse TextContent .text as JSON: {e}")
                    interactive_data = []

            # If the parsed JSON is a dict with a list of elements, extract it
            parsed_interactive = []
            if isinstance(interactive_data, dict):
                # Try common keys for element lists
                for key in ["elements", "fields", "interactive", "nav", "form_fields"]:
                    if key in interactive_data and isinstance(interactive_data[key], list):
                        parsed_interactive = interactive_data[key]
                        break
                else:
                    # If no known key, use all values that are lists
                    for v in interactive_data.values():
                        if isinstance(v, list):
                            parsed_interactive = v
                            break
            elif isinstance(interactive_data, list):
                parsed_interactive = interactive_data
            else:
                parsed_interactive = []

            # Optionally: Take a screenshot
            screenshot = None
            try:
                screenshot = await self.multi_mcp.call_tool(
                    tool_name="take_screenshot",
                    arguments={}
                )
            except Exception as e:
                log_error(f"[BrowserPerception] Screenshot failed: {e}")

            # Optionally: Get browser state
            browser_state = None
            try:
                browser_state = await self.multi_mcp.call_tool(
                    tool_name="get_browser_state",
                    arguments={}
                )
            except Exception as e:
                log_error(f"[BrowserPerception] Browser state failed: {e}")

            # Handle both dict and list for result_data
            if isinstance(result_data, dict):
                content = result_data.get("content", [])
            elif isinstance(result_data, list):
                content = result_data
            else:
                content = []
            content = [self._to_dict(item) for item in content]
            if isinstance(interactive_data, list):
                interactive = [self._to_dict(item) for item in interactive_data]
            else:
                interactive = interactive_data

            perception = {
                "url": url,
                "content": content,
                "interactive": parsed_interactive,
                "raw_interactive": interactive_data,  # Add raw for debugging
                "screenshot": getattr(screenshot, "content", None),
                "browser_state": getattr(browser_state, "content", None),
                "timestamp": datetime.utcnow().isoformat()
            }
            log_json_block("Browser Perception Result", perception)
            if session:
                session.add_perception_snapshot({
                    "phase": "browser_perception",
                    "input": {"url": url},
                    "output": perception
                })
            return perception
        except Exception as e:
            log_error(f"[BrowserPerception] Perception failed: {e}")
            if session:
                session.add_perception_snapshot({
                    "phase": "browser_perception",
                    "input": {"url": url},
                    "error": str(e)
                })
            return {"error": str(e)}

    def _to_dict(self, obj):
        if isinstance(obj, dict):
            return obj
        if hasattr(obj, "dict"):
            return obj.dict()
        if hasattr(obj, "__dict__"):
            return obj.__dict__
        if hasattr(obj, "text"):
            try:
                return json.loads(obj.text)
            except Exception:
                return {"text": obj.text}
        return str(obj)

    def _parse_interactive_elements(self, raw_text):
        """Parse raw text of interactive elements into a list of dicts (generic, no hardcoding)."""
        elements = []
        if not raw_text:
            return elements
        lines = raw_text.splitlines()
        select_buffer = None
        for line in lines:
            line = line.strip()
            # Match <input ...>
            input_match = re.match(r"\[\d+\]<input ([^>]+)>", line)
            if input_match:
                attrs = self._parse_attrs(input_match.group(1))
                el_type = attrs.get("type", "text")
                element = {"type": el_type, **attrs}
                elements.append(element)
                continue
            # Match <textarea ...>
            textarea_match = re.match(r"\[\d+\]<textarea ([^>]+)>", line)
            if textarea_match:
                attrs = self._parse_attrs(textarea_match.group(1))
                element = {"type": "textarea", **attrs}
                elements.append(element)
                continue
            # Match <select ...>
            select_match = re.match(r"\[\d+\]<select ([^>]+)>", line)
            if select_match:
                attrs = self._parse_attrs(select_match.group(1))
                select_buffer = {"type": "select", **attrs, "options": []}
                continue
            # If inside a select, collect options
            if select_buffer is not None:
                # End of select
                if line.endswith("/>"):
                    elements.append(select_buffer)
                    select_buffer = None
                else:
                    # Option line
                    option = line.strip()
                    if option:
                        select_buffer["options"].append(option)
                continue
            # Match <button ...> or submit input
            button_match = re.match(r"\[\d+\]<input ([^>]+)>", line)
            if button_match:
                attrs = self._parse_attrs(button_match.group(1))
                if attrs.get("type") == "submit":
                    element = {"type": "button", **attrs}
                    elements.append(element)
                    continue
        return elements

    def _parse_attrs(self, attr_str):
        """Parse HTML-like attribute string into a dict."""
        attrs = {}
        # Match key='value' or key="value"
        for match in re.finditer(r"(\w+)=(?:'([^']*)'|\"([^\"]*)\")", attr_str):
            key = match.group(1)
            value = match.group(2) if match.group(2) is not None else match.group(3)
            attrs[key] = value
        return attrs 