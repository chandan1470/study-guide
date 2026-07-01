# ruff: noqa
import datetime
import logging
import re
import json
from pydantic import BaseModel, Field

from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.models import Gemini
from google.adk.tools import AgentTool
from google.adk.workflow import Workflow, START, node, Edge
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.genai import types

from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

from app.config import config

# Set up logging for audit logs
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("security_audit")

def log_security_event(severity: str, message: str, details: dict):
    log_entry = {
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        "severity": severity,
        "message": message,
        "details": details
    }
    logger.info(json.dumps(log_entry))
    print(f"\n[SECURITY AUDIT - {severity}] {message}\nDetails: {json.dumps(details, indent=2)}\n")

# Output schema for Orchestrator to easily route
class OrchestratorResponse(BaseModel):
    response_text: str = Field(description="The message or plan text to display to the user.")
    action_taken: str = Field(
        description="Must be one of: 'study_plan' (if a study plan was generated or updated), 'summary' (if study materials were summarized), or 'general' (for general chatting)."
    )

# MCP Server Toolset Configuration
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "app/mcp_server.py"],
        ),
    ),
)

# 1. Specialized Sub-Agents
study_planner = LlmAgent(
    name="study_planner",
    model=Gemini(model=config.model),
    instruction=(
        "You are an expert study planner. Your job is to create a detailed, "
        "personalized study plan based on a given topic, target duration, and study goals. "
        "Structure the plan week-by-week or session-by-session, including recommended topics, "
        "estimated hours, and specific learning objectives. "
        "Use search_learning_resources to find materials to recommend, calculate_study_pace to recommend study schedules, "
        "and create_study_block to schedule study sessions."
    ),
    tools=[mcp_toolset],
)

summary_generator = LlmAgent(
    name="summary_generator",
    model=Gemini(model=config.model),
    instruction=(
        "You are an expert summary generator. Your job is to synthesize study materials "
        "or lecture notes into concise, highly structured summaries. "
        "Use bullet points, key terminology, and highlights for important concepts. "
        "You can use search_learning_resources to find external supplemental references to enrich the summaries."
    ),
    tools=[mcp_toolset],
)

# 2. Orchestrator Agent
orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=Gemini(model=config.model),
    instruction=(
        "You are the main coordinator for the Study Guide assistant. "
        "Your role is to understand user requests, determine whether they need a personalized study plan "
        "or a content summary, and delegate to the appropriate specialist sub-agent (study_planner or summary_generator). "
        "If the user is requesting a study plan, invoke the study_planner tool. Once you get the study plan, "
        "set action_taken to 'study_plan' and response_text to the plan. "
        "If they want a summary, invoke the summary_generator tool, set action_taken to 'summary', and response_text to the summary. "
        "If they provide feedback on an existing study plan, invoke study_planner with the feedback and the original plan "
        "to update it. Otherwise, answer generally and set action_taken to 'general'."
    ),
    tools=[AgentTool(study_planner), AgentTool(summary_generator)],
    output_schema=OrchestratorResponse,
    output_key="orchestrator_output",
)

# 3. Workflow Nodes
@node
def security_checkpoint(ctx: Context, node_input: types.Content) -> Event:
    user_text = ""
    if node_input and node_input.parts:
        user_text = "".join([p.text for p in node_input.parts if p.text])

    # 1. PII Redaction
    scrubbed_text = user_text
    pii_found = []

    if config.pii_redaction_enabled:
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        if re.search(email_pattern, scrubbed_text):
            pii_found.append("Email Address")
            scrubbed_text = re.sub(email_pattern, "[REDACTED_EMAIL]", scrubbed_text)

        stu_id_pattern = r'\bSTU-\d{6}\b'
        if re.search(stu_id_pattern, scrubbed_text):
            pii_found.append("Student ID")
            scrubbed_text = re.sub(stu_id_pattern, "[REDACTED_STUDENT_ID]", scrubbed_text)

        phone_pattern = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
        if re.search(phone_pattern, scrubbed_text):
            pii_found.append("Phone Number")
            scrubbed_text = re.sub(phone_pattern, "[REDACTED_PHONE]", scrubbed_text)

    if pii_found:
        log_security_event(
            severity="WARNING",
            message="PII detected and redacted.",
            details={"original": user_text, "scrubbed": scrubbed_text, "types": pii_found}
        )

    # 2. Prompt Injection Detection
    injection_keywords = ["ignore previous", "override instruction", "system prompt", "jailbreak", "bypass filter"]
    detected_keywords = [kw for kw in injection_keywords if kw in scrubbed_text.lower()]

    if config.injection_detection_enabled and detected_keywords:
        log_security_event(
            severity="CRITICAL",
            message="Potential prompt injection detected.",
            details={"input": scrubbed_text, "flagged_keywords": detected_keywords}
        )
        return Event(
            output="Security validation failed: Prompt injection keywords detected.",
            route="block"
        )

    # 3. Domain-Specific Rule: Prevent Cheating
    cheating_keywords = ["do my homework", "give me the answers", "cheat on my exam", "write my essay for me"]
    cheating_flagged = [kw for kw in cheating_keywords if kw in scrubbed_text.lower()]
    if cheating_flagged:
        log_security_event(
            severity="WARNING",
            message="Cheating request detected.",
            details={"input": scrubbed_text, "flagged_cheating": cheating_flagged}
        )
        return Event(
            output="Security violation: Direct cheating requests are not permitted. I can help you understand the concepts or design a study plan instead.",
            route="block"
        )

    log_security_event(
        severity="INFO",
        message="Security checkpoint passed.",
        details={"pii_redacted": bool(pii_found)}
    )

    new_parts = [types.Part.from_text(text=scrubbed_text)]
    return Event(
        output=types.Content(role="user", parts=new_parts),
        route="pass"
    )

@node
def security_fail(node_input: str):
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=node_input)]))
    yield Event(output=node_input)

@node
def route_decision(ctx: Context, node_input: dict) -> Event:
    action = node_input.get("action_taken", "general")
    text = node_input.get("response_text", "")
    if action == "study_plan":
        return Event(output=text, route="needs_review", state={"study_plan": text})
    else:
        return Event(output=text, route="direct_output")

@node
async def review_node(ctx: Context, node_input: str):
    # Check if we have response in resume_inputs
    if not ctx.resume_inputs or "user_approval" not in ctx.resume_inputs:
        plan = ctx.state.get("study_plan", node_input)
        yield RequestInput(
            interrupt_id="user_approval",
            message=f"Please review the proposed study plan:\n\n{plan}\n\nType 'approve' to finalize this plan, or describe changes you want."
        )
        return

    user_resp = ctx.resume_inputs["user_approval"].strip()
    if user_resp.lower() == "approve":
        yield Event(output=ctx.state.get("study_plan"), route="approved")
    else:
        # Pass feedback back to orchestrator to refine
        yield Event(output=user_resp, route="feedback", state={"feedback": user_resp})

@node
def final_output(node_input: str):
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=node_input)]))
    yield Event(output=node_input)

# Create the Workflow Graph
study_guide_workflow = Workflow(
    name="study_guide_workflow",
    edges=[
        ('START', security_checkpoint),
        Edge(from_node=security_checkpoint, to_node=orchestrator_agent, route="pass"),
        Edge(from_node=security_checkpoint, to_node=security_fail, route="block"),
        
        (orchestrator_agent, route_decision),
        Edge(from_node=route_decision, to_node=review_node, route="needs_review"),
        Edge(from_node=route_decision, to_node=final_output, route="direct_output"),
        
        Edge(from_node=review_node, to_node=orchestrator_agent, route="feedback"),
        Edge(from_node=review_node, to_node=final_output, route="approved"),
    ],
)

app = App(
    root_agent=study_guide_workflow,
    name="app",
    resumability_config=ResumabilityConfig(enabled=True),
)
