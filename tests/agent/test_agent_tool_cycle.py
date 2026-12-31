from maintenanceops.agent.tool_executor import execute_agent_tool
from maintenanceops.agent.decision import serialize_function_result

from maintenanceops.agent.orchestrator import run_read_only_investigation
from maintenanceops.agent.decision import request_agent_decision

def test_read_only_tool_execution_and_serialization(
    db_session,
    maintenance_data,
):
    data = maintenance_data

    # Simulated function call returned by Gemini.
    function_call = {
        "id": "call-test-123",
        "name": "get_unit_details",
        "arguments": {},
    }

    # Backend supplies trusted context.
    tool_result = execute_agent_tool(
        tool_name=function_call["name"],
        arguments=function_call["arguments"],
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    # Convert the tool result into Gemini's expected format.
    function_result = serialize_function_result(
        call_id=function_call["id"],
        tool_name=function_call["name"],
        result=tool_result,
    )

    assert function_result["type"] == "function_result"
    assert function_result["call_id"] == "call-test-123"
    assert function_result["name"] == "get_unit_details"
    assert function_result["is_error"] is False

    import json

    result_data = json.loads(function_result["result"])

    assert result_data["unit_number"] == "A-101"
    assert result_data["property_name"] == "Sunrise Apartments"


def test_live_gemini_read_only_tool_cycle(db_session, maintenance_data):
    data = maintenance_data

    complaint = """
    A tenant reports a leaking tap in their apartment.
    Investigate the complaint using the get_unit_details tool.
    Use the tool to retrieve the actual unit and property information.
    Do not guess or invent any details.
    """

    # 1. Ask Gemini to investigate the complaint.
    decision = request_agent_decision(complaint)

    assert decision["status"] == "requires_action"
    assert decision["interaction_id"]
    assert len(decision["function_calls"]) >= 1

    requested_tool_names = {
        call["name"]
        for call in decision["function_calls"]
    }

    assert "get_unit_details" in requested_tool_names

    function_call = decision["function_calls"][0]

    assert function_call["name"] == "get_unit_details"

    # 2. Execute Gemini's requested tool using backend-controlled context.
    tool_result = execute_agent_tool(
        tool_name=function_call["name"],
        arguments=function_call["arguments"],
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    # 3. Convert the backend result into Gemini's function-result format.
    function_result = serialize_function_result(
        call_id=function_call["id"],
        tool_name=function_call["name"],
        result=tool_result,
    )

    # 4. Send the result back to Gemini.
    final_decision = request_agent_decision(
        complaint,
        previous_interaction_id=decision["interaction_id"],
        function_results=[function_result],
    )

    # 5. Verify Gemini produces its final response.
    assert final_decision["status"] == "completed"
    assert final_decision["final_response"]

    print("\nGemini final response:")
    print(final_decision["final_response"])

def test_live_gemini_read_only_tool_cycle(db_session, maintenance_data):
    data = maintenance_data

    complaint = """
    A tenant reports a leaking tap in their apartment.
    Investigate the complaint using the get_unit_details tool.
    Use the tool to retrieve the actual unit and property information.
    Do not guess or invent any details.
    """

    # 1. Ask Gemini to investigate the complaint.
    decision = request_agent_decision(complaint)

    assert decision["status"] == "requires_action"
    assert decision["interaction_id"]
    assert len(decision["function_calls"]) >= 1

    requested_tool_names = {
        call["name"]
        for call in decision["function_calls"]
    }

    assert "get_unit_details" in requested_tool_names

    function_call = decision["function_calls"][0]

    assert function_call["name"] == "get_unit_details"

    # 2. Execute Gemini's requested tool using backend-controlled context.
    tool_result = execute_agent_tool(
        tool_name=function_call["name"],
        arguments=function_call["arguments"],
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    # 3. Convert the backend result into Gemini's function-result format.
    function_result = serialize_function_result(
        call_id=function_call["id"],
        tool_name=function_call["name"],
        result=tool_result,
    )

    # 4. Send the result back to Gemini.
    final_decision = request_agent_decision(
        complaint,
        previous_interaction_id=decision["interaction_id"],
        function_results=[function_result],
    )

    # 5. Verify Gemini produces its final response.
    assert final_decision["status"] == "completed"
    assert final_decision["final_response"]

    print("\nGemini final response:")
    print(final_decision["final_response"])


def test_live_gemini_multi_tool_investigation(db_session, maintenance_data):
    data = maintenance_data

    complaint = """
    A tenant reports a leaking tap in apartment A-101.

    Investigate this maintenance complaint thoroughly.
    Retrieve the unit details, previous maintenance history,
    and available maintenance teams where relevant.

    Use the actual information returned by the tools.
    Do not invent property details, maintenance records,
    team availability, or technician assignments.
    """

    result = run_read_only_investigation(
        complaint,
        db=db_session,
        request_id=data["request_one"].id,
        actor_id=data["tenant_one"].id,
    )

    assert result["status"] == "completed"
    assert result["final_response"]

    print("\nGemini investigation summary:")
    print(result["final_response"])

