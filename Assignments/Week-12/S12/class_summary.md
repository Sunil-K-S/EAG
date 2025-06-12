# Session 12: Browser Agents – Class Notes & Code Traceability

---

## Table of Contents
1. [Introduction](#introduction)
2. [Technical Glossary & Explanations](#technical-glossary--explanations)
3. [Workflow Visualization](#workflow-visualization)
4. [Chapter 1: Architecture Evolution](#chapter-1-architecture-evolution)
5. [Chapter 2: Runtime Subsystems & Control Logic](#chapter-2-runtime-subsystems--control-logic)
6. [Chapter 3: BrowserAgent – Cognitive UI Interpreter](#chapter-3-browseragent--cognitive-ui-interpreter)
7. [Chapter 4: Memory, Plan Graph, and Traceability](#chapter-4-memory-plan-graph-and-traceability)
8. [Assignment: Build a Standalone BrowserAgent](#assignment-build-a-standalone-browseragent)
9. [Online References](#online-references)
10. [Code Traceability: S12 Implementation](#code-traceability-s12-implementation)

---

## Introduction

**Session 12** explores the evolution of agentic systems from simple tool invocations to advanced, browser-native agents capable of perception, planning, and action in complex web environments. The focus is on the design and implementation of a `BrowserAgent` that can perceive web UIs, plan multi-step interactions, and adapt to failures using memory and feedback.

---

## Technical Glossary & Explanations

- **DAG (Directed Acyclic Graph):**
  - A graph structure with nodes and directed edges, where you cannot return to a node by following the edges (no cycles). In agentic systems, a DAG is used to represent the plan or sequence of steps, including branches for retries or alternative strategies. Each node is a step, and edges show dependencies or execution order.
  - *Why it matters:* Enables flexible, non-linear planning—agents can replan, retry, or branch without getting stuck in loops.

- **Plan Graph:**
  - The internal representation of the agent's current plan as a DAG. Nodes are actions or decisions; edges show which steps depend on others. The plan graph evolves as the agent executes, retries, or replans.

- **Fallback:**
  - A backup plan or alternative action the agent tries if the main plan fails. In the plan graph, fallback branches are new nodes/edges added when a step fails, allowing the agent to recover and continue.

- **AX Tree (Accessibility Tree):**
  - A browser-generated structure representing the UI in a way that's accessible to screen readers and automation tools. It includes roles (button, textbox), labels, and relationships, making it more robust for agents than raw HTML DOM.
  - *Why it matters:* Agents use the AX tree to understand what's actually visible and interactive for users, not just what's in the HTML.

- **DOM (Document Object Model):**
  - The standard tree structure representing all elements on a web page. Used for querying, extracting, and interacting with page content.

- **Perception:**
  - The agent's process of observing the environment (web page, UI, etc.), extracting relevant information, and updating its internal state.

- **Decision:**
  - The planning phase where the agent decides the next step(s) based on current perception and plan graph.

- **Summarizer:**
  - The module that produces a final answer or summary after the agent completes its task, using all gathered information and results.

- **Session Memory:**
  - Persistent storage of all steps, perceptions, decisions, and results during an agent's run. Enables replay, debugging, and learning from past runs.

- **Retry Logic:**
  - Mechanisms that allow the agent to try alternative actions or plans if a step fails, often by creating fallback branches in the plan graph.

- **MCP (Modular Control Protocol):**
  - The interface/protocol for invoking external tools (e.g., browser automation, information extraction) in a modular, extensible way.

- **Variant:**
  - Different code or tool strategies for achieving the same step. The agent can try multiple variants if one fails.

- **Root Step:**
  - The initial node in the plan graph, representing the starting query or instruction.

- **Snapshot:**
  - A saved state of the agent's perception, decision, or execution at a particular step, used for traceability and debugging.

---

## Workflow Visualization

### Step-by-Step Workflow

1. **User Query**  
   The user provides a query (e.g., "Fill the contact form on example.com").

2. **Initial Perception**  
   - The agent observes the environment (web page, memory, context).
   - Extracts entities, requirements, and current state.

3. **Routing Decision**  
   - Perception module decides the next route:
     - **Decision**: More planning needed.
     - **Summarize**: Task is complete, ready to summarize.
     - **Browser**: UI interaction required.
     - **Tool**: External tool invocation.

4. **Planning (Decision Module)**  
   - If routed to Decision, the agent plans a sequence of steps (as a DAG/plan graph).
   - Multiple variants (alternative methods) may be generated for each step.

5. **Execution Loop**  
   - For each step:
     - **Execute**: Run the planned action (e.g., click, input, extract).
     - **Perceive**: After execution, re-observe the environment.
     - **Check**: Is the goal achieved? If not, replan or try fallback/alternative.
     - **Retry/Fallback**: If a step fails, try another variant or branch in the plan graph.

6. **Summarization**  
   - Once the goal is achieved or no further progress is possible, the Summarizer module generates the final response.

7. **Session Logging & Traceability**  
   - All steps, perceptions, decisions, and results are logged for traceability and debugging.

---

### Mermaid Diagram: Agentic Workflow (with Code Traceability)

```mermaid
flowchart TD
    A["User Query\n(main.py)"] --> B["Perception Module\n(perception/perception.py)"]
    B --> C{"Route?\n(agent/agent_loop3.py)"}
    C -- Decision --> D["Decision Module\n(decision/decision.py)"]
    D --> E["Execution Loop\n(agent/agent_loop3.py)"]
    E --> F["Perception (After Step)\n(perception/perception.py)"]
    F --> G{"Goal Achieved?\n(agent/agent_loop3.py)"}
    G -- No --> H["Retry/Fallback/Alternative\n(agent/contextManager.py, action/execute_step.py)"]
    H --> E
    G -- Yes --> I["Summarizer Module\n(summarization/summarizer.py)"]
    I --> J["Final Response\n(main.py)"]
    E -- Failure --> K["Summarizer (Partial/Failure)\n(summarization/summarizer.py)"]
    K --> J
    C -- Summarize --> I
    C -- Browser --> L["BrowserAgent (UI Actions)\n(agent/agent_loop3.py, mcp_servers/)"]
    L --> E
    C -- Tool --> M["Tool Invocation\n(mcp_servers/)"]
    M --> E
    subgraph "Session Logging & Traceability\n(agent/contextManager.py, memory/session_logs/)"
        B
        D
        E
        F
        I
        L
        M
    end
```

#### Legend / Code Reference
- **main.py**: Entry point, handles user query and final output.
- **agent/agent_loop3.py**: Main agent loop, routing, execution logic.
- **perception/perception.py**: Perception module (extracts info from environment).
- **decision/decision.py**: Planning and decision logic (creates plan graph/DAG).
- **action/execute_step.py**: Executes individual planned steps.
- **agent/contextManager.py**: Manages context, plan graph, retries, and memory.
- **summarization/summarizer.py**: Summarizes results and produces final output.
- **mcp_servers/**: Interfaces for tool and browser automation.
- **memory/session_logs/**: Stores session logs, execution traces, and snapshots.

---

**Key Points:**
- **Routing** is dynamic: after each perception, the agent may re-route to Decision, Summarize, Browser, or Tool.
- **Plan Graph/DAG** allows for alternative paths, retries, and fallback strategies.
- **Perception** is continuous: after every step, the agent checks if the goal is met or if replanning is needed.
- **Traceability**: Every step, decision, and result is logged for debugging and learning.

---

## Chapter 1: Architecture Evolution

- **From Modular Intelligence to Multi-Sensory Cognition**
  - Agents evolved from linear, modular tool use to multi-sensory, feedback-driven cognition.
  - The core loop is embodied in the `AgentLoop` class ([S12/agent/agent_loop3.py](agent/agent_loop3.py)).

- **Key Features**
  - Reflexive, reroutable, plan-aware agent loop
  - Rich DAG memory with lineage, retries, and perception state
  - Safer, reusable, failure-aware execution
  - Graph-embedded, retry-aware execution trace
  - Session as a full brain-state capsule (snapshots, memory, plan reasoning)

---

## Chapter 2: Runtime Subsystems & Control Logic

- **Subsystems**
  - **Context Manager**: Tracks steps, executed variants, session memory, failed nodes, and per-step perception ([S12/agent/contextManager.py](agent/contextManager.py)).
  - **Plan Graph**: Uses `networkx.DiGraph` to represent the plan, supports subtree renaming for retries.
  - **Step Execution Tracker**: Handles retries, root/step fail caps, and fallback logic.

- **Control Logic**
  - Perception fires after every execution (not just on failure).
  - Decision is conditional: only triggered if perception deems it necessary.
  - Retry logic and fallback planning are built-in.

- **Traceability**
  - Every call, result, and error is logged and time-stamped.
  - Forensic dumps of agent brain state for replay/training.

---

## Chapter 3: BrowserAgent – Cognitive UI Interpreter

- **Purpose**: Move from string scraping to spatial, semantic comprehension of live web pages.
- **Capabilities**:
  - Reads DOM and Accessibility (AX) trees for UI understanding.
  - Extracts headings, roles, images, inputs, dropdowns, and interactions.
  - Generates multi-step UI plans (click, input, scroll, check).
  - Adapts plans if elements fail or the page changes.
  - Summarizes end-state using vision, text, markdown, and tool logs.
  - Captures knowledge for strategy memory (what worked, what failed).

- **Suggested Loop**:
  ```plaintext
  Perceive (DOM + AX) → Plan UI Steps → Execute (click/input) → Check result →
  If goal not reached → Re-plan → Else → Summarize → Exit
  ```

- **Where It Fits**: Cross-cuts 10 capability modules (retrieval, parsing, planning, reasoning, compliance, output, memory, critique, etc.).

- **Code Reference**: See `BrowserAgent` logic in [S12/agent/agent_loop3.py](agent/agent_loop3.py) and related modules.

---

## Chapter 4: Memory, Plan Graph, and Traceability

- **Session Memory**: Stores perception, decision, execution, summarizer, and plan versions.
- **Plan Graph**: Live, mutable DAG with fallback branches and retry forks.
- **Traceability**: All steps, tool calls, and results are logged for audit and replay.
- **Code Reference**:
  - [S12/agent/contextManager.py](agent/contextManager.py): Step tracking, memory, and graph rendering.
  - [S12/memory/session_logs/](memory/session_logs/): Example execution traces and plan graphs.

---

## Assignment: Build a Standalone BrowserAgent

**Objective**: Design a standalone `BrowserAgent` (like Summarizer or Decision) that:
- Takes one instruction from Perception, but can do N steps internally until it succeeds.
- Finds and fills a form available on a specified website.

**Plan:**
1. **Input**: Receive a high-level instruction (e.g., "Fill the contact form on example.com").
2. **Perceive**: Use DOM + AX tree to extract all interactive elements (inputs, buttons, dropdowns).
3. **Plan**: Sequence the required UI actions (e.g., input text, select dropdown, click submit).
4. **Execute**: Perform each step, checking after each for success/failure.
5. **Adapt**: If a step fails, re-plan or try fallback strategies (e.g., alternative selectors).
6. **Summarize**: Capture the final state (success/failure, screenshots, logs).
7. **Trace**: Log all actions, results, and errors for replay/debugging.

**Code References for Implementation:**
- [S12/agent/agent_loop3.py](agent/agent_loop3.py): Main agent loop and execution logic.
- [S12/agent/contextManager.py](agent/contextManager.py): Step and memory management.
- [S12/action/execute_step.py](action/execute_step.py): Step execution logic.
- [S12/perception/perception.py](perception/perception.py): Perception module for DOM/AX extraction.
- [S12/decision/decision.py](decision/decision.py): Planning and decision logic.
- [S12/summarization/summarizer.py](summarization/summarizer.py): Summarization logic.

---

## Online References
- [Canvas Course Page](https://canvas.instructure.com/courses/11514125/pages/session-12-browser-agents)
- [Session 12 Transcript (Download)](https://canvas.instructure.com/courses/11514125/files/299829879/download?download_frd=1)
- [NetworkX Documentation (Plan Graphs)](https://networkx.org/documentation/stable/)
- [spaCy (NLP for Perception)](https://spacy.io/)
- [Python asyncio (Async Execution)](https://docs.python.org/3/library/asyncio.html)

---

## Code Traceability: S12 Implementation

| Concept/Feature                | S12 Code Reference(s)                                   |
|-------------------------------|--------------------------------------------------------|
| Agent Loop                    | [agent/agent_loop3.py](agent/agent_loop3.py)           |
| Context/Session Management    | [agent/contextManager.py](agent/contextManager.py)      |
| Perception (DOM/AX)           | [perception/perception.py](perception/perception.py)    |
| Decision/Planning             | [decision/decision.py](decision/decision.py)            |
| Summarization                 | [summarization/summarizer.py](summarization/summarizer.py) |
| Step Execution                | [action/execute_step.py](action/execute_step.py)        |
| Memory/Session Logs           | [memory/session_logs/](memory/session_logs/)            |
| Plan Graph (DAG)              | [agent/contextManager.py](agent/contextManager.py)      |
| Tool Use (MCP, Browser, etc.) | [mcp_servers/](mcp_servers/)                            |

---

**Tip:** For a deep dive, explore the session logs in `memory/session_logs/` to see real agent traces, plan graphs, and perception/decision/summarization snapshots.

---

*Prepared by synthesizing lecture content, HTML slides, and S12 codebase for maximum clarity and traceability.*


