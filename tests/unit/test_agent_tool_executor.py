
from uuid import uuid4

import pytest

from maintenanceops.agent import tool_executor
from maintenanceops.agent.tool_executor import execute_agent_tool


def test_executor_injects_trusted_context(monkeypatch):
    captured = {}

    def fake_tool(**kwargs):
        captured.update(kwargs)
        return "success"

    monkeypatch.setattr(
        tool_executor,
        "get_agent_tool",
        lambda name: fake_tool,
    )

    request_id = uuid4()
    actor_id = uuid4()
    db = object()

    result = execute_agent_tool(
        tool_name="get_unit_details",
        arguments={},
        db=db,
        request_id=request_id,
        actor_id=actor_id,
    )

    assert result == "success"
    assert captured["db"] is db
    assert captured["request_id"] == request_id
    assert captured["actor_id"] == actor_id


def test_executor_rejects_backend_controlled_arguments(monkeypatch):
    tool_called = False

    def fake_tool(**kwargs):
        nonlocal tool_called
        tool_called = True

    monkeypatch.setattr(
        tool_executor,
        "get_agent_tool",
        lambda name: fake_tool,
    )

    with pytest.raises(ValueError, match="Unexpected arguments"):
        execute_agent_tool(
            tool_name="get_unit_details",
            arguments={"actor_id": str(uuid4())},
            db=object(),
            request_id=uuid4(),
            actor_id=uuid4(),
        )

    assert tool_called is False


def test_executor_converts_team_id_to_uuid(monkeypatch):
    captured = {}

    def fake_tool(**kwargs):
        captured.update(kwargs)
        return "success"

    monkeypatch.setattr(
        tool_executor,
        "get_agent_tool",
        lambda name: fake_tool,
    )

    team_id = uuid4()

    execute_agent_tool(
        tool_name="get_team_details",
        arguments={"team_id": str(team_id)},
        db=object(),
        request_id=uuid4(),
        actor_id=uuid4(),
    )

    assert captured["team_id"] == team_id
    assert isinstance(captured["team_id"], type(team_id))


def test_executor_rejects_invalid_team_uuid(monkeypatch):
    def fake_tool(**kwargs):
        return "success"

    monkeypatch.setattr(
        tool_executor,
        "get_agent_tool",
        lambda name: fake_tool,
    )

    with pytest.raises(ValueError, match="Invalid UUID"):
        execute_agent_tool(
            tool_name="get_team_details",
            arguments={"team_id": "not-a-valid-uuid"},
            db=object(),
            request_id=uuid4(),
            actor_id=uuid4(),
        )


def test_work_order_requires_backend_reviewer(monkeypatch):
    tool_called = False

    def fake_tool(**kwargs):
        nonlocal tool_called
        tool_called = True

    monkeypatch.setattr(
        tool_executor,
        "get_agent_tool",
        lambda name: fake_tool,
    )

    with pytest.raises(ValueError, match="manager reviewer is required"):
        execute_agent_tool(
            tool_name="create_work_order",
            arguments={"team_id": str(uuid4())},
            db=object(),
            request_id=uuid4(),
            actor_id=uuid4(),
            idempotency_key="test-key",
        )

    assert tool_called is False
