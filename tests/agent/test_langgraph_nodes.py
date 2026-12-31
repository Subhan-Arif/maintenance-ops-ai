from types import SimpleNamespace
from uuid import uuid4
from maintenanceops.agent.graph import route_after_decision
from maintenanceops.agent.nodes import handle_tool_limit
from maintenanceops.agent.orchestrator import MAX_TOOL_ROUNDS

from maintenanceops.agent.nodes import execute_requested_tools

def test_execute_requested_tools(db_session, maintenance_data):
    data = maintenance_data

    state = {
        "request_id": data["request_one"].id,
        "actor_id": data["tenant_one"].id,
        "complaint": "A leaking tap in apartment A-101.",
        "function_calls": [
            {
                "id": "call-test-1",
                "name": "get_unit_details",
                "arguments": {},
            }
        ],
        "tool_call_count": 0,
        "tool_round": 0,
        "workflow_status": "tools_requested",
    }

    # Simulate LangGraph runtime context.
    runtime = SimpleNamespace(
        context={"db": db_session}
    )

    result = execute_requested_tools(state, runtime)

    assert len(result["function_results"]) == 1
    assert result["function_results"][0]["name"] == "get_unit_details"
    assert result["function_results"][0]["is_error"] is False

    assert result["tool_call_count"] == 1
    assert result["tool_round"] == 1
    assert result["workflow_status"] == "tools_executed"

def test_route_after_completed_decision():
    state = {
        "decision_status": "completed",
        "tool_round": 0,
    }

    assert route_after_decision(state) == "finish"

def test_route_to_tool_execution():
    state = {
        "decision_status": "requires_action",
        "tool_round": 2,
    }

    assert route_after_decision(state) == "execute_tools"
    
def test_route_to_limit_handler():
    state = {
        "request_id": uuid4(),
        "decision_status": "requires_action",
        "tool_round": MAX_TOOL_ROUNDS,
    }

    assert route_after_decision(state) == "limit_reached"

    result = handle_tool_limit(state)

    assert result["workflow_status"] == "limit_reached"
    assert "allowed number of tool-call rounds" in result["final_response"].lower()
