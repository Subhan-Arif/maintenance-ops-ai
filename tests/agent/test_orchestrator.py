from unittest.mock import patch
from uuid import uuid4

import pytest

from maintenanceops.agent import orchestrator

def test_orchestrator_executes_multiple_tools(db_session, maintenance_data):
    data = maintenance_data

    first_decision = {
        "status": "requires_action",
        "interaction_id": "interaction-1",
        "function_calls": [
            {
                "id": "call-1",
                "name": "get_unit_details",
                "arguments": {},
            },
            {
                "id": "call-2",
                "name": "get_maintenance_history",
                "arguments": {"limit": 5},
            },
        ],
    }

    final_decision = {
        "status": "completed",
        "interaction_id": "interaction-2",
        "function_calls": [],
        "final_response": "The unit details and maintenance history were reviewed.",
    }

    with (
        patch.object(
            orchestrator,
            "request_agent_decision",
            side_effect=[first_decision, final_decision],
        ) as mock_decision,
        patch.object(
            orchestrator,
            "execute_agent_tool",
            side_effect=[
                {"unit_number": "A-101"},
                {"records": []},
            ],
        ) as mock_executor,
    ):
        result = orchestrator.run_read_only_investigation(
            "A leaking tap needs investigation.",
            db=db_session,
            request_id=data["request_one"].id,
            actor_id=data["tenant_one"].id,
        )

    assert result["status"] == "completed"
    assert result["final_response"]
    assert mock_executor.call_count == 2
    assert mock_decision.call_count == 2

    second_request = mock_decision.call_args_list[1]

    assert second_request.kwargs["previous_interaction_id"] == "interaction-1"
    assert len(second_request.kwargs["function_results"]) == 2

def test_orchestrator_stops_after_maximum_rounds(db_session, maintenance_data):
    data = maintenance_data

    repeated_decision = {
        "status": "requires_action",
        "interaction_id": "interaction-1",
        "function_calls": [
            {
                "id": "call-1",
                "name": "get_unit_details",
                "arguments": {},
            }
        ],
    }

    with (
        patch.object(
            orchestrator,
            "request_agent_decision",
            return_value=repeated_decision,
        ),
        patch.object(
            orchestrator,
            "execute_agent_tool",
            return_value={"unit_number": "A-101"},
        ) as mock_executor,
    ):
        with pytest.raises(RuntimeError, match="maximum tool rounds"):
            orchestrator.run_read_only_investigation(
                "Investigate a leaking tap.",
                db=db_session,
                request_id=data["request_one"].id,
                actor_id=data["tenant_one"].id,
            )

    assert mock_executor.call_count == orchestrator.MAX_TOOL_ROUNDS
    
def test_orchestrator_returns_tool_error_to_gemini(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    first_decision = {
        "status": "requires_action",
        "interaction_id": "interaction-1",
        "function_calls": [
            {
                "id": "call-1",
                "name": "get_unit_details",
                "arguments": {},
            }
        ],
    }

    final_decision = {
        "status": "completed",
        "interaction_id": "interaction-2",
        "function_calls": [],
        "final_response": "I could not retrieve the unit details.",
    }

    with (
        patch.object(
            orchestrator,
            "request_agent_decision",
            side_effect=[first_decision, final_decision],
        ),
        patch.object(
            orchestrator,
            "execute_agent_tool",
            side_effect=ValueError("Internal database error"),
        ),
        patch.object(
            orchestrator,
            "serialize_function_result",
            wraps=orchestrator.serialize_function_result,
        ) as mock_serializer,
    ):
        result = orchestrator.run_read_only_investigation(
            "Investigate a leaking tap.",
            db=db_session,
            request_id=data["request_one"].id,
            actor_id=data["tenant_one"].id,
        )

    assert result["status"] == "completed"

    error_result = mock_serializer.call_args.kwargs

    assert error_result["is_error"] is True
    assert error_result["result"] == {
        "error": "Tool execution failed."
    }