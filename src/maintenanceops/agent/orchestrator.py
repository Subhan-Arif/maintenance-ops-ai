
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from maintenanceops.agent.decision import (
    request_agent_decision,
    serialize_function_result,
)
from maintenanceops.agent.tool_executor import execute_agent_tool


logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 5


def run_read_only_investigation(
    complaint: str,
    *,
    db: Session,
    request_id: UUID,
    actor_id: UUID,
) -> dict[str, Any]:
    """
    Run a multi-tool maintenance investigation.

    Gemini decides which read-only tools are needed.
    The backend executes the tools and returns their results.
    """

    decision = request_agent_decision(complaint)

    if decision["status"] == "completed":
        return decision

    for round_number in range(1, MAX_TOOL_ROUNDS + 1):

        function_calls = decision["function_calls"]

        if not function_calls:
            raise ValueError("Gemini requested action without function calls")

        function_results = []

        for function_call in function_calls:

            tool_name = function_call["name"]
            arguments = function_call["arguments"]

            logger.info(
                "Executing agent tool: %s (round %s)",
                tool_name,
                round_number,
            )

            try:
                tool_result = execute_agent_tool(
                    tool_name=tool_name,
                    arguments=arguments,
                    db=db,
                    request_id=request_id,
                    actor_id=actor_id,
                )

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

        decision = request_agent_decision(
            complaint,
            previous_interaction_id=decision["interaction_id"],
            function_results=function_results,
        )

        if decision["status"] == "completed":
            return decision

    raise RuntimeError(
        f"Agent exceeded maximum tool rounds ({MAX_TOOL_ROUNDS})."
    )
