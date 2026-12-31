

import logging
from typing import Any

from maintenanceops.agent.state import MaintenanceAgentState
from maintenanceops.services.maintenance_request_understanding import (
    understand_maintenance_request,
)

from langgraph.runtime import Runtime

from maintenanceops.agent.decision import (
    request_agent_decision,
    serialize_function_result,
)
from maintenanceops.agent.state import (
    MaintenanceAgentContext,
    MaintenanceAgentState,
)
from maintenanceops.agent.tool_executor import execute_agent_tool

logger = logging.getLogger(__name__)


def understand_complaint(
    state: MaintenanceAgentState,
) -> dict[str, Any]:
    """Understand and classify the tenant's maintenance complaint."""

    logger.info(
        "Understanding maintenance complaint for request %s",
        state["request_id"],
    )

    understanding = understand_maintenance_request(
        state["complaint"]
    )

    logger.info(
        "Complaint understood: category=%s, urgency=%s",
        understanding.category.value,
        understanding.urgency.value,
    )

    return {
        "understanding": understanding,
        "workflow_status": "complaint_understood",
    }






def make_agent_decision(
    state: MaintenanceAgentState,
) -> dict[str, Any]:
    """Ask Gemini to select tools or provide a final response."""

    logger.info(
        "Requesting Gemini decision for request %s",
        state["request_id"],
    )

    decision = request_agent_decision(
        state["complaint"],
        previous_interaction_id=state.get("interaction_id"),
        function_results=state.get("function_results"),
    )

    if decision["status"] == "requires_action":
        return {
            "interaction_id": decision["interaction_id"],
            "function_calls": decision["function_calls"],
            "function_results": [],
            "decision_status": "requires_action",
            "workflow_status": "tools_requested",
        }

    return {
        "interaction_id": decision["interaction_id"],
        "function_calls": [],
        "function_results": [],
        "decision_status": "completed",
        "final_response": decision["final_response"],
        "workflow_status": "investigation_completed",
    }


def execute_requested_tools(
    state: MaintenanceAgentState,
    runtime: Runtime[MaintenanceAgentContext],
) -> dict[str, Any]:
    """Execute Gemini's requested read-only tools."""

    db = runtime.context["db"]
    function_results = []
    state_updates = {}

    for function_call in state.get("function_calls", []):
        tool_name = function_call["name"]

        logger.info(
            "Executing agent tool: %s",
            tool_name,
        )
        try:
            tool_result = execute_agent_tool(
                tool_name=tool_name,
                arguments=function_call["arguments"],
                db=db,
                request_id=state["request_id"],
                actor_id=state["actor_id"],
            )

            # Preserve structured tool results in agent state
            if tool_name == "get_unit_details":
                state_updates["unit_details"] = tool_result

            elif tool_name == "get_maintenance_history":
                state_updates["maintenance_history"] = tool_result

            elif tool_name == "get_available_teams":
                state_updates["available_teams"] = tool_result

            elif tool_name == "get_team_details":
                state_updates["team_details"] = tool_result

            elif tool_name == "check_maintenance_policy":
                state_updates["policy_result"] = tool_result

            # Serialize result for Gemini (outside all if/elif conditions)
            function_result = serialize_function_result(
                call_id=function_call["id"],
                tool_name=tool_name,
                result=tool_result,
            )


        except Exception:
            logger.exception(
                "Agent tool execution failed: %s",
                tool_name,
            )

            function_result = serialize_function_result(
                call_id=function_call["id"],
                tool_name=tool_name,
                result={"error": "Tool execution failed."},
                is_error=True,
            )

        function_results.append(function_result)
    return {
        **state_updates,
        "function_results": function_results,
        "tool_call_count": (
            state.get("tool_call_count", 0)
            + len(function_results)
        ),
        "tool_round": state.get("tool_round", 0) + 1,
        "workflow_status": "tools_executed",
    }


def handle_tool_limit(
    state: MaintenanceAgentState,
) -> dict[str, Any]:
    """Stop the agent when it reaches the maximum tool rounds."""

    logger.warning(
        "Maximum tool rounds reached for request %s",
        state["request_id"],
    )

    return {
        "workflow_status": "limit_reached",
        "error": "The investigation reached its maximum tool-call limit.",
        "final_response": (
            "I could not complete the investigation within the "
            "allowed number of tool-call rounds."
        ),
    }