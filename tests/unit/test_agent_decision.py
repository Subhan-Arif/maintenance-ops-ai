
from types import SimpleNamespace

import pytest

from maintenanceops.agent.decision import (
    parse_interaction_response,
)


def test_parser_extracts_function_call():
    function_call = SimpleNamespace(
        id="call-123",
        name="get_unit_details",
        arguments={},
    )

    response = SimpleNamespace(
        steps=[function_call],
        id="interaction-123",
        status="requires_action",
        output_text=None,
    )

    # The parser currently checks the actual SDK FunctionCallStep type.
    from google.genai import interactions

    response.steps = [
        interactions.FunctionCallStep(
            id="call-123",
            name="get_unit_details",
            arguments={},
        )
    ]

    result = parse_interaction_response(response)

    assert result["status"] == "requires_action"
    assert result["interaction_id"] == "interaction-123"
    assert len(result["function_calls"]) == 1
    assert result["function_calls"][0]["name"] == "get_unit_details"
    assert result["function_calls"][0]["id"] == "call-123"


def test_parser_extracts_final_text():
    response = SimpleNamespace(
        steps=[],
        id="interaction-456",
        status="completed",
        output_text="The issue appears to be a plumbing problem.",
    )

    result = parse_interaction_response(response)

    assert result["status"] == "completed"
    assert result["final_response"] == (
        "The issue appears to be a plumbing problem."
    )
    assert result["function_calls"] == []


def test_parser_rejects_unsuccessful_interaction():
    response = SimpleNamespace(
        steps=[],
        id="interaction-789",
        status="failed",
        output_text="",
    )

    with pytest.raises(RuntimeError):
        parse_interaction_response(response)


def test_parser_rejects_empty_final_response():
    response = SimpleNamespace(
        steps=[],
        id="interaction-999",
        status="completed",
        output_text="   ",
    )

    with pytest.raises(RuntimeError):
        parse_interaction_response(response)
def test_parser_rejects_write_tool_call():
    from google.genai import interactions

    response = SimpleNamespace(
        steps=[
            interactions.FunctionCallStep(
                id="call-999",
                name="create_work_order",
                arguments={"team_id": "some-id"},
            )
        ],
        id="interaction-999",
        status="requires_action",
        output_text=None,
    )

    with pytest.raises(ValueError, match="Unauthorized tool"):
        parse_interaction_response(response)
        
def test_request_agent_decision_sends_function_results(
    monkeypatch,
):
    from types import SimpleNamespace

    import maintenanceops.agent.decision as decision

    captured = {}

    class FakeInteractions:
        def create(self, **kwargs):
            captured.update(kwargs)

            return SimpleNamespace(
                steps=[],
                id="interaction-continued",
                status="completed",
                output_text="The unit is A-101.",
            )

    class FakeClient:
        interactions = FakeInteractions()

    monkeypatch.setattr(
        decision,
        "create_gemini_client",
        lambda: FakeClient(),
    )

    function_results = [
        {
            "type": "function_result",
            "call_id": "call-123",
            "name": "get_unit_details",
            "is_error": False,
            "result": '{"unit_number": "A-101"}',
        }
    ]

    result = decision.request_agent_decision(
        "The tenant reported a leaking tap.",
        previous_interaction_id="interaction-original",
        function_results=function_results,
    )

    assert captured["previous_interaction_id"] == (
        "interaction-original"
    )
    assert captured["input"] == function_results
    assert captured["store"] is True

    assert result["status"] == "completed"
    assert result["final_response"] == "The unit is A-101."