
from langgraph.graph import END, START, StateGraph

from maintenanceops.agent.orchestrator import MAX_TOOL_ROUNDS
from maintenanceops.agent.nodes import (
    execute_requested_tools,
    handle_tool_limit,
    make_agent_decision,
    understand_complaint,
)
from maintenanceops.agent.state import (
    MaintenanceAgentContext,
    MaintenanceAgentState,
)


def route_after_decision(state: MaintenanceAgentState) -> str:
    """Choose the next step based on Gemini's decision and tool limit."""

    if state["decision_status"] == "completed":
        return "finish"

    if state.get("tool_round", 0) >= MAX_TOOL_ROUNDS:
        return "limit_reached"

    return "execute_tools"


def build_maintenance_agent():
    """Build and compile the MaintenanceOps AI LangGraph workflow."""

    builder = StateGraph(
        MaintenanceAgentState,
        context_schema=MaintenanceAgentContext,
    )

    builder.add_node("understand_complaint", understand_complaint)
    builder.add_node("make_agent_decision", make_agent_decision)
    builder.add_node("execute_tools", execute_requested_tools)
    builder.add_node("handle_tool_limit", handle_tool_limit)

    # Main workflow
    builder.add_edge(START, "understand_complaint")
    builder.add_edge("understand_complaint", "make_agent_decision")

    # Conditional routing after Gemini's decision
    builder.add_conditional_edges(
        "make_agent_decision",
        route_after_decision,
        {
            "execute_tools": "execute_tools",
            "finish": END,
            "limit_reached": "handle_tool_limit",
        },
    )

    # IMPORTANT: Return to Gemini after executing tools
    builder.add_edge("execute_tools", "make_agent_decision")

    # Stop when the tool-call limit is reached
    builder.add_edge("handle_tool_limit", END)

    return builder.compile()
