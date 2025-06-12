# Session 12 – Browser Agents

## Table of Contents

1. [Session Overview](#session-overview)
2. [Key Concepts & Definitions](#key-concepts--definitions)
3. [Main Topics & Subtopics](#main-topics--subtopics)
    - [1. Evolution of Agentic Systems](#1-evolution-of-agentic-systems)
    - [2. Agent Loop (AgentLoop) Architecture](#2-agent-loop-agentloop-architecture)
    - [3. Runtime Subsystems & Control Logic](#3-runtime-subsystems--control-logic)
    - [4. Session State Management](#4-session-state-management)
    - [5. Execution Engine](#5-execution-engine)
    - [6. BrowserAgent: Cognitive UI Interpreter](#6-browseragent-cognitive-ui-interpreter)
    - [7. Output Formats & AX Tree](#7-output-formats--ax-tree)
    - [8. BrowserAgent Capabilities](#8-browseragent-capabilities)
4. [Examples & Practical Insights](#examples--practical-insights)
5. [Assignment: Build a Standalone BrowserAgent](#assignment-build-a-standalone-browseragent)
    - [Assignment Objective](#assignment-objective)
    - [Requirements](#requirements)
    - [Suggested Agent Loop](#suggested-agent-loop)
    - [Implementation Plan](#implementation-plan)
6. [References & Further Reading](#references--further-reading)

---

## Session Overview

**Session 12** focuses on the evolution and architecture of browser agents within agentic systems, highlighting the transition from modular intelligence to multi-sensory cognition. The session introduces the BrowserAgent, a cognitive UI interpreter capable of perceiving, planning, and executing complex UI tasks on live web pages, moving beyond traditional scraping or automation.

---

## Key Concepts & Definitions

- **Agentic System:** A software architecture where autonomous agents perceive, plan, and act in an environment to achieve goals.
- **Agent Loop (AgentLoop):** The core cycle of perception, decision, and action in an agent.
- **BrowserAgent:** A specialized agent that interacts with live web pages, perceiving the DOM and Accessibility (AX) tree, planning UI actions, and executing them to fulfill tasks.
- **AX Tree (Accessibility Tree):** A semantic representation of a web page, richer than the DOM, used for better UI understanding and label matching.
- **Perception-Decision Coupling:** The tight integration between what the agent perceives and the decisions it makes.
- **Modal Sub-Agent:** An agent that is activated for specific types of tasks (e.g., UI-intensive queries).

---

## Main Topics & Subtopics

### 1. Evolution of Agentic Systems

- **From Modular Intelligence to Multi-Sensory Cognition:**  
  - Earlier versions (V11) used modular, linear intelligence.
  - V12 introduces multi-sensory, plan-aware, and reflexive cognition.

### 2. Agent Loop (AgentLoop) Architecture

- **Improvements in V12:**
  - More reflexive and reroutable.
  - Plan-aware with step-level retries.
  - Richer summaries and better perception-decision coupling.

### 3. Runtime Subsystems & Control Logic

- **Runtime Subsystems:**
  - Transition from linear calls to DAG-aware (Directed Acyclic Graph) reasoning.
  - Enhanced context management, plan graphs, edge types, and memory hooks.

- **Control Logic:**
  - Modularized with perception gates after every step.
  - Plan tracking and robust retry logic.

### 4. Session State Management

- **Unified Brain State:**
  - Stores snapshots, plan text, and final state.
  - Supports playback and audit/replay.

### 5. Execution Engine

- **Runtime AI Syscall Environment:**
  - Secure, reflective, and stateful capsules.
  - AST transformers, safe globals, error handling.
  - Parallel execution and audit/replay capabilities.

### 6. BrowserAgent: Cognitive UI Interpreter

- **Capabilities:**
  - Moves from string scraping to spatial semantic comprehension.
  - Uses Playwright to read the DOM and AX tree.
  - Extracts interactive elements and generates semantic markdown and structured JSON for LLMs.

- **Core Modules:**
  - `get_state_summary`
  - `extract_all_interactive_elements`
  - `flatten_ax_tree`
  - `create_structured_elements_output`
  - `get_comprehensive_page_markdown`

### 7. Output Formats & AX Tree

- **Output Formats:**
  - Markdown summaries
  - Structured JSON
  - Raw text
  - Captioned output
  - Logs/snapshots

- **AX Tree:**
  - Provides richer, more semantic information than the DOM.
  - Enables better label matching and UI understanding.

### 8. BrowserAgent Capabilities

- Maintains state across page loads.
- Perceives live DOM/AX.
- Executes UI plans (click, input, etc.).
- Adapts to feedback and re-plans as needed.
- Summarizes end-states and captures knowledge for strategy memory.

---

## Examples & Practical Insights

- **Difference from Traditional Automation:**  
  BrowserAgent does not just automate clicks or scrape text; it understands the UI semantically, plans multi-step actions, and adapts based on feedback.

- **Use of Playwright:**  
  Enables reading both the DOM and AX tree, extracting actionable UI elements for robust interaction.

- **Structured Output:**  
  Generates both human-readable (markdown) and machine-readable (JSON) summaries for downstream reasoning.

---

## Assignment: Build a Standalone BrowserAgent

### Assignment Objective

**Design a standalone BrowserAgent** (like Summarizer or Decision) that takes one instruction from Perception but can perform multiple internal steps until it succeeds.

- **Task:** Find and fill a form available on a specified website.

### Requirements

- The agent should be **stateful**.
- Must perceive the UI (DOM + AX tree).
- Should plan and execute multi-step UI actions (click, input, etc.).
- Must adapt to feedback (e.g., if a step fails, re-plan).
- Should summarize the result at the end.
- Should be a **modal sub-agent**, activated for UI-intensive queries or when perception routes to "browser".

### Suggested Agent Loop

```
Perceive (DOM+AX)
    ↓
Plan UI Steps
    ↓
Execute (click/input)
    ↓
Check Result
    ↓
If not done → Re-plan
Else → Summarize and Exit
```

### Implementation Plan

1. **Module Design:**
    - Implement the BrowserAgent as a dedicated module/class.
    - Ensure it can be invoked as a modal sub-agent.

2. **Perception:**
    - Use Playwright to extract the DOM and AX tree.
    - Identify all interactive elements (inputs, buttons, forms).

3. **Planning:**
    - Generate a plan (sequence of UI actions) to achieve the goal (e.g., fill and submit a form).
    - Use semantic understanding of labels and element roles.

4. **Execution:**
    - Perform planned UI actions (click, input, select, etc.).
    - After each action, re-perceive the UI to check for changes or errors.

5. **Adaptation:**
    - If the plan fails (e.g., form not found, input rejected), re-plan based on the new state.
    - Implement robust retry and error handling logic.

6. **Summarization:**
    - At the end, generate a summary of actions taken and the final state (success/failure, data submitted, etc.).
    - Output both markdown and structured JSON summaries.

7. **Integration:**
    - Register the BrowserAgent as a named agent role in the agentic system.
    - Ensure it is invoked for UI-intensive or browser-routed queries.

---

## References & Further Reading

- [Playwright Documentation](https://playwright.dev/)
- [W3C Accessibility Tree](https://www.w3.org/TR/core-aam-1.2/)
- [Agentic Systems and Cognitive Architectures](https://en.wikipedia.org/wiki/Cognitive_architecture)
- EAG V1 Course Materials

---

**End of Study Guide** 