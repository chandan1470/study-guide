# Submission Write-Up: StudyGuide Agent

## Problem Statement
Students and self-learners often struggle with structure and pacing when preparing for exams or learning new subjects. They struggle to find high-quality educational resources, establish realistic daily study hours, or organize unstructured lecture materials. At the same time, academic helpers must be secure: they must protect personal data (PII) and prevent users from cheating (such as asking for direct homework answers). 

`StudyGuide` addresses these problems by acting as a secure, structured educational concierge. It breaks down goals, calculates optimal learning paces, provides curated recommendations, and guides students with human-in-the-loop plans.

---

## Solution Architecture

The agent is implemented as a multi-agent state graph using the **ADK 2.0 Workflow API**.

```mermaid
graph TD
    START("START") -->|user input| SC("Security Checkpoint<br>(PII Redact + Anti-Cheat)")
    SC -->|pass| OA("Orchestrator Agent<br>(LlmAgent)")
    SC -->|block| SF("Security Fail Node<br>(FunctionNode)")
    
    OA -->|delegates via AgentTool| SP("Study Planner Agent<br>(LlmAgent)")
    OA -->|delegates via AgentTool| SG("Summary Generator Agent<br>(LlmAgent)")
    
    SP -->|uses tools| MCP("MCP Server Tools<br>(Pace / Block / Search)")
    SG -->|uses tools| MCP
    
    OA --> RD("Route Decision Node<br>(FunctionNode)")
    RD -->|needs_review| RN("Review Node<br>(Human-in-the-Loop)")
    RD -->|direct_output| FO("Final Output Node<br>(FunctionNode)")
    
    RN -->|feedback| OA
    RN -->|approved| FO
```

---

## Concepts Used

This project showcases the primary capabilities of the Google Agent Development Kit (ADK) 2.0:

1. **ADK 2.0 Workflow Graph**: Configured in [agent.py](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/app/agent.py#L214-L228), defining nodes and edges using explicit `Edge` routing classes to control execution paths.
2. **LlmAgent**: Defines the specialist personas `study_planner` and `summary_generator` in [agent.py](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/app/agent.py#L42-L69) and the central coordinator `orchestrator_agent`.
3. **AgentTool**: Declared in [agent.py](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/app/agent.py#L86) to expose the specialist agents (`study_planner`, `summary_generator`) as callable tools to the orchestrator.
4. **MCP Server**: Implemented using FastMCP in [mcp_server.py](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/app/mcp_server.py), which is launched and connected via stdio in [agent.py](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/app/agent.py#L71-L79).
5. **Security Checkpoint**: Implemented as the first node in [agent.py](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/app/agent.py#L90-L162), providing safety gates for student inputs.
6. **Agents CLI**: Project scaffolded with `agents-cli scaffold create` and configured via [agents-cli-manifest.yaml](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/agents-cli-manifest.yaml) for deployment readiness.

---

## Security Design

To align with educational guidelines, the security checkpoint in [agent.py](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/app/agent.py#L90-L162) enforces three distinct controls:
* **PII Scrubbing**: Replaces sensitive data such as emails, phone numbers, and Student IDs (`STU-\d{6}`) with redacted tokens. This prevents leaking student data into LLM parameters or execution logs.
* **Prompt Injection Defense**: Scans input for common jailbreak keywords (e.g. `ignore previous instructions`, `override system prompt`) and immediately terminates routing to the LLM agent.
* **Domain-Specific Anti-Cheating Gate**: Denies queries containing keywords like `do my homework` or `give me the answers`, preserving academic integrity by refusing to solve homework outright.
* **Structured Audit Logging**: Serializes security checks to a structured JSON audit log in the terminal, detailing redactions, blocks, and severities (`INFO`, `WARNING`, `CRITICAL`).

---

## MCP Server Design

The MCP server in [mcp_server.py](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/app/mcp_server.py) provides three helper tools for the planner and summarizer:
1. `search_learning_resources`: Returns curated, topic-specific books, tutorials, and video playlists to supplement study material.
2. `create_study_block`: Mocks scheduling study sessions directly on a digital calendar.
3. `calculate_study_pace`: Automatically computes recommended daily study hours and total hours needed based on exam date and subject difficulty.

---

## Human-in-the-Loop (HITL) Flow

Creating a study plan is a collaborative effort. The workflow uses a human-in-the-loop pattern inside `review_node`:
1. When the orchestrator produces a study plan, the system routes to `review_node` and halts execution.
2. It yields a `RequestInput` containing the generated plan and asks: *"Type 'approve' to finalize this plan, or describe changes you want."*
3. The playground UI suspends execution, waiting for user response.
4. If approved, the workflow ends. If the user provides feedback (e.g. *"make week 2 lighter"*), the feedback is passed back to `orchestrator_agent` to regenerate the plan.

---

## Demo Walkthrough

The demo covers three key test cases (documented in the [README.md](file:///c:/Users/CHANDAN/Documents/AI-Agents/adk-workflow/study-guide/README.md#L45-L84)):
1. **Interactive Plan Design**: Requesting a plan, seeing the MCP server compute the pace, seeing the graph pause for review, and typing `approve` in the playground to complete.
2. **Material Summarization**: Providing raw notes and obtaining a structured summary immediately without intermediate human review steps.
3. **Security Check**: Requesting direct exam answers and seeing the agent scrub private information and reject the cheating query instantly.

---

## Impact & Value Statement

The `StudyGuide` agent empowers students by creating structured, customized preparation plans. It saves hours of manual planning, guides them to vetted study materials, and helps them manage their time effectively. For educational institutions and platforms, it provides a safe assistant that protects student privacy and upholds academic honesty policies.
