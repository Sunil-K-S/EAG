@software{browser_use2024,
  author = {Müller, Magnus and Žunič, Gregor},
  title = {Browser Use: Enable AI to control your browser},
  year = {2024},
  publisher = {GitHub},
  url = {https://github.com/browser-use/browser-use}
}

All browser automation related code is copied from browser-use.

Here are the available options:

{"click_element_by_index": {"index": 44}}
{"input_text": {"index": 45, "text": "myusername"}}
{"go_back": {}}
{"scroll_down": {"amount": 500}}
{"scroll_up": {"amount": 500}}
{"open_tab": {"url": "https://example.com"}}
{"close_tab": {"page_id": 1}}
{"switch_tab": {"page_id": 1}}
{"save_pdf": {}}
{"get_dropdown_options": {"index": 12}}
{"select_dropdown_option": {"index": 12, "text": "Option Text"}}
{"extract_content": {"goal": "extract all emails", "should_strip_link_urls": true}}
{"drag_drop": {
    "element_source": "xpath_or_css_selector",
    "element_target": "xpath_or_css_selector",
    "element_source_offset": null,
    "element_target_offset": null,
    "coord_source_x": null,
    "coord_source_y": null,
    "coord_target_x": null,
    "coord_target_y": null,
    "steps": 10,
    "delay_ms": 5
}}
{"send_keys": {"keys": "Enter"}}
{"scroll_to_text": {"text": "Some visible text"}}

click_element_by_index: Click a button, link, etc. by its index.
input_text: Type text into an input or textarea by its index.
go_back: Go back in browser history.
scroll_down / scroll_up: Scroll the page by a pixel amount.
open_tab: Open a new tab with a given URL.
close_tab: Close a tab by its page ID.
switch_tab: Switch to a tab by its page ID.
save_pdf: Save the current page as a PDF.
get_dropdown_options: Get all options from a dropdown by index.
select_dropdown_option: Select a dropdown option by index and visible text.
extract_content: Extract structured content from the page.
drag_drop: Drag and drop between elements or coordinates.
send_keys: Send special keys (e.g., Enter, Escape, Ctrl+T).
scroll_to_text: Scroll to a specific visible text on the page.

# Design and Architecture

## Overview

The `browserMCP` system is a modular, server-based framework for browser automation using a tool-based protocol (MCP). It exposes an ASGI application that communicates via Server-Sent Events (SSE) and HTTP POST endpoints, allowing clients to list available tools and invoke them dynamically.

---

## Folder Structure

```
browserMCP/
│
├── agent/         # Agent logic (browser automation)
├── browser/       # Browser-specific code/utilities
├── controller/    # Controllers for orchestrating actions
├── dom/           # DOM manipulation utilities
├── dumps/         # Data dumps or logs
├── mcp_utils/     # Utility functions for MCP protocol
├── telemetry/     # Telemetry and logging
├── tests/         # Test cases
│
├── __init__.py
├── browser_mcp_sse.py         # Main ASGI app with SSE and POST endpoints
├── browser_mcp_stdio.py       # (Likely) stdio-based server variant
├── mcp_tools.py               # Tool registry and tool call handler
├── mcp_future_implementations.py # Future/experimental tool implementations
├── utils.py                   # General utilities
├── README.md
```

---

## Main Components

### 1. ASGI Server (`browser_mcp_sse.py`)
- Handles incoming HTTP and SSE requests.
- Registers endpoints for listing tools and calling tools.
- Uses `SseServerTransport` for managing SSE and POST communication.
- Delegates tool listing and invocation to the tool registry and handler.

### 2. Tool Registry and Handler (`mcp_tools.py`)
- `get_tools()`: Returns a list of available tools with metadata.
- `handle_tool_call(name, arguments)`: Dispatches tool calls to the correct implementation and returns results.

### 3. Transport Layer
- Manages communication between client and server using SSE and HTTP POST.
- Handles connection setup, message parsing, and error reporting.

### 4. Modular Logic
- Browser, DOM, agent, and controller logic are organized in separate subfolders for maintainability and extensibility.

---

## Request Flow

1. **Listing Tools**
    - Client connects to `/sse` (SSE) or sends a POST to `/messages`.
    - Calls the `list_tools` endpoint.
    - Server responds with a list of available tools from `get_tools()`.

2. **Calling a Tool**
    - Client sends a tool invocation request (via SSE or POST).
    - Server receives the request and calls `handle_tool_call(name, arguments)`.
    - The result is sent back to the client.

---

## Error Handling
- All endpoints have try/except blocks.
- On error, a 500 response is sent with the error message.

---

## Extensibility
- **Adding Tools**: Implement a new tool in `mcp_tools.py` (or a submodule) and register it in `get_tools()`.
- **Domain Logic**: Place browser/DOM/agent logic in the respective subfolders.
- **Testing**: Add test cases in the `tests/` directory.

---

## Architecture Diagram

```mermaid
flowchart TD
    Client -- "/sse" or "/messages" --> ASGI_App
    ASGI_App -- list_tools/call_tool --> Server
    Server -- get_tools/handle_tool_call --> mcp_tools.py
    mcp_tools.py -- tool logic --> [agent, browser, dom, controller, ...]
    Server -- response --> ASGI_App
    ASGI_App -- SSE/HTTP --> Client
```

---

## Summary
- **Modular**: Tools and logic are decoupled for easy extension.
- **ASGI-based**: Supports async, scalable connections (SSE, HTTP).
- **MCP Protocol**: Standardizes tool listing and invocation.
- **Error-Resilient**: Handles and reports errors gracefully.

For more details on adding tools or extending the system, see the code comments and subfolder documentation.

---

## How Elements (Icons, Text, etc.) Are Detected and Indexed

### 1. DOM Parsing and Tree Construction
- The system uses a custom DOM parser to traverse the web page's DOM.
- It recursively walks through all nodes (elements and text nodes), filtering out invisible or irrelevant nodes (like `<script>`, `<style>`, etc.).
- For each node, it checks:
  - **Visibility**: Is the node (or its parent) visible in the viewport?
  - **Interactivity**: Is the node clickable, focusable, or otherwise actionable? (e.g., buttons, links, icons with event listeners, etc.)
  - **Type**: Is it a text node, an icon, a button, etc.?

### 2. Assigning Indices (Highlight Indices)
- As the DOM is traversed, each interactive or significant element is assigned a unique **highlight index**.
- This index is used to reference the element in tool calls (e.g., "click element 3").
- The index is stored in the element's data structure (`highlight_index` in Python, or as an attribute in JS).

### 3. Icon and Text Detection
- **Icons**: Icons are usually detected as elements with specific tag names (like `<svg>`, `<i>`, or `<span>` with icon classes), or as elements with ARIA roles or event listeners that make them interactive.
- **Text**: Text nodes are included if they are visible and not just whitespace. The system checks if their parent is visible and not a script/style tag.
- **Interactive Heuristics**: The system uses heuristics to detect elements that are likely to be actionable, even if they don't have a standard tag (e.g., a `<div>` with a click handler or a role of "button").

### 4. Building the Index Map
- As elements are indexed, a mapping from index to element metadata is built.
- This metadata includes:
  - The element's type (button, link, icon, text, etc.)
  - Its visible text (if any)
  - Its position and size (bounding box)
  - Any relevant attributes (like `href`, `aria-label`, etc.)

### 5. Using Indices in Tool Calls
- When a user or agent wants to interact with an element (e.g., click a button, read a text), they refer to it by its index.
- The backend resolves the index to the actual DOM element using the mapping, and performs the requested action.

### 6. Example: How a Button or Icon is Detected
- The DOM walker finds a `<button>` or an `<svg>` with a click handler.
- It checks if the element is visible and interactive.
- It assigns the next available highlight index (e.g., 5).
- The element is added to the index map as `{ index: 5, type: 'button', text: 'Submit', ... }`.
- The UI or agent can now refer to "button 5" in commands.

### 7. Text Node Handling
- Text nodes are included if they are visible and not inside a hidden or script element.
- Each visible text node is also assigned an index, allowing for actions like "read text 7".

### 8. Icon Handling
- Icons are detected by tag, class, or ARIA role.
- If an icon is interactive (e.g., a clickable `<svg>`), it is indexed just like a button or link.

---

### Summary Table

| Element Type | Detection Method | Indexed? | Example |
|--------------|-----------------|----------|---------|
| Button       | `<button>`, role, click handler | Yes | "button 2" |
| Link         | `<a href>`, role, click handler | Yes | "link 3" |
| Icon         | `<svg>`, `<i>`, ARIA role, click handler | Yes (if interactive) | "icon 4" |
| Text         | Visible text node | Yes | "text 5" |
| Input        | `<input>`, `<textarea>`, etc. | Yes | "input 6" |

---

### References in Code
- **DOM Traversal & Indexing**: `dom/buildDomTree.js`, `dom/views.py`
- **Interactive Element Extraction**: `mcp_utils/page_to_enhanced_json.py`, `dom/clickable_element_processor/service.py`
- **Element Categorization**: `mcp_utils/utils.py`
- **Text/Similarity Matching**: `mcp_utils/page_to_markdown.py`
