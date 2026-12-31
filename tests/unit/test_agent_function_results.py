import json
from uuid import uuid4

from pydantic import BaseModel

from maintenanceops.agent.decision import serialize_function_result


class SampleToolResult(BaseModel):
    unit_number: str
    property_name: str


def test_serialize_pydantic_tool_result():
    result = SampleToolResult(
        unit_number="A-101",
        property_name="Green Residency",
    )

    call_id = "call-123"

    serialized = serialize_function_result(
        call_id,
        "get_unit_details",
        result,
    )

    assert serialized["type"] == "function_result"
    assert serialized["call_id"] == call_id
    assert serialized["name"] == "get_unit_details"
    assert serialized["is_error"] is False

    parsed_result = json.loads(serialized["result"])

    assert parsed_result["unit_number"] == "A-101"
    assert parsed_result["property_name"] == "Green Residency"


def test_serialize_dictionary_result():
    result = {"status": "success", "count": 3}

    serialized = serialize_function_result(
        "call-456",
        "get_maintenance_history",
        result,
    )

    assert json.loads(serialized["result"]) == result


def test_serialize_result_containing_uuid():
    result = {"request_id": uuid4()}

    serialized = serialize_function_result(
        "call-789",
        "get_unit_details",
        result,
    )

    parsed_result = json.loads(serialized["result"])

    assert isinstance(parsed_result["request_id"], str)