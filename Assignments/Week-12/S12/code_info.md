# Code Analysis: S12 Agentic System

## 1. Code Summary

The S12 codebase implements an agentic query assistant that can perceive, plan, and act in a multi-step, tool-using fashion. It is designed to answer complex queries by orchestrating perception (understanding the query and context), decision (planning a sequence of tool-based actions), and summarization (producing a final answer). The system integrates with multiple MCP (Modular Control Protocol) servers to access a variety of browser automation and information extraction tools, enabling it to interact with web pages, fill forms, extract content, and more. The architecture is modular, extensible, and supports persistent session memory, step tracking, and robust error handling.

## 2. Code Flow

1. **Startup & User Interaction**
   - The entry point is `main.py`, which launches an interactive loop for user queries.
   - On startup, it loads MCP server configurations and initializes a `MultiMCP` dispatcher to manage tool servers.
   - An `AgentLoop` instance is created, which manages the perception-decision-action cycle for each query.

2. **Processing a Query**
   - The user enters a query. The system constructs a context string from the conversation history.
   - The query is passed to `AgentLoop.run()`, which orchestrates the following steps:
     1. **Session Initialization**: Sets up session state, context manager, and memory search.
     2. **Perception**: The `Perception` module (LLM-powered) analyzes the query and context, producing a structured output (entities, goals, route, etc.).
     3. **Early Exit Check**: If the goal is already achieved or the route is 'summarize', the system proceeds to summarization.
     4. **Decision Loop**: If further action is needed, the `Decision` module (LLM-powered) generates a plan graph, next step, and code variants for tool use.
     5. **Step Execution**: The system executes planned steps using the `execute_step_with_mode` function, which runs code variants (possibly in parallel or fallback mode) via the MCP tool interface.
     6. **Perception After Step**: After each step, perception is rerun to assess progress and update the plan if needed.
     7. **Loop/Retry**: The loop continues, replanning or retrying as needed, until the goal is achieved or max steps/retries are reached.
     8. **Summarization**: When the task is complete, the `Summarizer` module produces a final answer and session summary.

3. **Session Management & Logging**
   - All steps, perceptions, decisions, and executions are tracked in the session and context manager.
   - Rich logging and visualization utilities are used for debugging and traceability.
   - Session data is saved for audit and replay.

## 3. Classes Functionality

### Agentic Core

- **AgentLoop** (`agent/agent_loop3.py`)
  - Orchestrates the main perception-decision-action loop for each query.
  - Attributes: perception, decision, summarizer, multi_mcp, strategy, status, session, context, memory, etc.
  - Methods: `run`, `_initialize_session`, `_run_initial_perception`, `_run_decision_loop`, `_execute_steps_loop`, `_handle_failure`, etc.
  - Interacts with: Perception, Decision, Summarizer, ContextManager, AgentSession, MultiMCP, and step execution utilities.

- **ContextManager** (`agent/contextManager.py`)
  - Manages the step graph, global variables, and session memory for each query.
  - Attributes: session_id, original_query, globals, session_memory, failed_nodes, graph (networkx DiGraph), etc.
  - Methods: `add_step`, `is_step_completed`, `update_step_result`, `mark_step_completed`, `mark_step_failed`, `attach_perception`, `conclude`, `get_latest_node`, `get_context_snapshot`, etc.
  - Used by AgentLoop to track and update the plan and execution state.

- **AgentSession** (`agent/agentSession.py`)
  - Tracks all snapshots (perception, decision, execution, summarizer) and plan versions for a session.
  - Attributes: session_id, original_query, perception_snapshots, decision_snapshots, execution_snapshots, summarizer_snapshots, plan_versions, state, status, completed_at, etc.
  - Methods: `add_perception_snapshot`, `add_decision_snapshot`, `add_execution_snapshot`, `add_summarizer_snapshot`, `add_plan_version`, `to_json`, `get_snapshot_summary`, etc.

- **Step, ToolCode, PerceptionSnapshot, DecisionSnapshot, ExecutionSnapshot, SummarizerSnapshot** (`agent/agentSession.py`)
  - Data classes for representing steps and various stages of agent reasoning and execution.

### Perception, Decision, Summarization

- **Perception** (`perception/perception.py`)
  - Handles the perception phase using an LLM to analyze the query and context, producing structured outputs.
  - Methods: `run` (async, sends prompt to LLM and parses output), `build_perception_input` (utility).
  - Interacts with: AgentSession (for snapshotting), ModelManager (for LLM calls).

- **Decision** (`decision/decision.py`)
  - Handles the decision/planning phase using an LLM to generate a plan graph, next step, and code variants.
  - Methods: `run` (async, sends prompt to LLM and parses output), `build_decision_input` (utility).
  - Interacts with: MultiMCP (for tool descriptions), AgentSession (for snapshotting), ModelManager (for LLM calls).

- **Summarizer** (`summarization/summarizer.py`)
  - Handles the summarization phase using an LLM to produce a final answer and session summary.
  - Methods: `run` (async, sends prompt to LLM), `summarize` (orchestrates summary and session completion).
  - Interacts with: AgentSession (for snapshotting), ModelManager (for LLM calls).

### Tool/Action Layer

- **MultiMCP** (`mcp_servers/multiMCP.py`)
  - Manages multiple MCP tool servers, tool discovery, and tool invocation.
  - Attributes: server_configs, tool_map, server_tools, client_cache.
  - Methods: `initialize`, `call_tool`, `function_wrapper`, `tool_description_wrapper`, etc.
  - Used by Decision and step execution to access browser and automation tools.

- **MCP** (`mcp_servers/multiMCP.py`)
  - Represents a single MCP server connection and session.
  - Methods: `ensure_session`, `list_tools`, `call_tool`, `shutdown`.

- **execute_step_with_mode** (`action/execute_step.py`)
  - Executes code variants for a step, either in parallel or fallback mode, using the MCP tool interface.
  - Handles result aggregation, retries, and error reporting.

### Utilities

- **log_step, log_error, log_json_block, render_graph, save_final_plan, etc.** (`utils/utils.py`)
  - Rich logging, visualization, and session persistence utilities for debugging and traceability.

---

This analysis covers the main agentic loop, session and context management, perception/decision/summarization modules, tool integration, and key data structures. For further details, see the respective module files and class docstrings. 