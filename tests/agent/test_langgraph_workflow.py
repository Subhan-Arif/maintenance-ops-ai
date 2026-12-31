from maintenanceops.schemas.maintenance_request import (
    MaintenanceRequestUnderstanding,
    MaintenanceCategory,
)
from maintenanceops.models.maintenance_request import RequestUrgency

from unittest.mock import patch

from maintenanceops.agent.graph import build_maintenance_agent


def test_langgraph_completes_investigation(db_session, maintenance_data):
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
        "final_response": "Unit A-101 is in Sunrise Apartments.",
    }

    with (
        patch(
            "maintenanceops.agent.nodes.understand_maintenance_request"
        ) as mock_understanding,
        patch(
            "maintenanceops.agent.nodes.request_agent_decision",
            side_effect=[first_decision, final_decision],
        ) as mock_decision,
    ):
        
        mock_understanding.return_value = MaintenanceRequestUnderstanding(
            category=MaintenanceCategory.PLUMBING,
            urgency=RequestUrgency.NORMAL,
            summary="Leaking tap in apartment A-101",
            description="The tenant reports a leaking tap in apartment A-101.",
            requires_immediate_attention=False,
            missing_information=[],
        )

        graph = build_maintenance_agent()

        initial_state = {
            "request_id": data["request_one"].id,
            "actor_id": data["tenant_one"].id,
            "complaint": "A leaking tap in apartment A-101.",
            "tool_call_count": 0,
            "tool_round": 0,
            "workflow_status": "started",
        }

        result = graph.invoke(
            initial_state,
            context={"db": db_session},
        )

    # Verify complaint understanding was called
    mock_understanding.assert_called_once_with(
        "A leaking tap in apartment A-101."
    )

    # Verify Gemini was called twice:
    # 1. Request tools
    # 2. Produce final response
    assert mock_decision.call_count == 2

    # Verify final workflow result
    assert result["decision_status"] == "completed"
    assert result["workflow_status"] == "investigation_completed"
    assert result["final_response"] == (
        "Unit A-101 is in Sunrise Apartments."
    )

    # Verify tool execution
    assert result["tool_call_count"] == 1
    assert result["tool_round"] == 1
    assert result["unit_details"].unit_number == "A-101"
