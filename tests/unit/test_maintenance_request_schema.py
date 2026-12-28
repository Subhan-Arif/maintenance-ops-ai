
import pytest
from pydantic import ValidationError

from maintenanceops.schemas.maintenance_request import (
    MaintenanceCategory,
    MaintenanceRequestUnderstanding,
)
from maintenanceops.models.maintenance_request import RequestUrgency


def test_valid_maintenance_request():
    data = {
        "category": "plumbing",
        "urgency": "emergency",
        "summary": "Water leaking near bathroom lights",
        "description": "Water is leaking from the bathroom ceiling near electrical lights.",
        "requires_immediate_attention": True,
        "missing_information": [
            "Is water currently contacting electrical fixtures?"
        ],
    }

    result = MaintenanceRequestUnderstanding.model_validate(data)

    assert result.category == MaintenanceCategory.PLUMBING
    assert result.urgency == RequestUrgency.EMERGENCY
    assert result.requires_immediate_attention is True


def test_missing_information_defaults_to_empty_list():
    data = {
        "category": "electrical",
        "urgency": "high",
        "summary": "Power socket is not working",
        "description": "The tenant reports that a power socket has stopped working.",
        "requires_immediate_attention": False,
    }

    result = MaintenanceRequestUnderstanding.model_validate(data)

    assert result.missing_information == []


def test_invalid_category_is_rejected():
    data = {
        "category": "internet",
        "urgency": "normal",
        "summary": "Internet connection issue",
        "description": "The tenant reports an internet connection problem.",
        "requires_immediate_attention": False,
    }

    with pytest.raises(ValidationError):
        MaintenanceRequestUnderstanding.model_validate(data)


def test_invalid_urgency_is_rejected():
    data = {
        "category": "plumbing",
        "urgency": "critical",
        "summary": "Water pipe leaking",
        "description": "A water pipe is leaking inside the kitchen.",
        "requires_immediate_attention": True,
    }

    with pytest.raises(ValidationError):
        MaintenanceRequestUnderstanding.model_validate(data)


def test_short_summary_is_rejected():
    data = {
        "category": "plumbing",
        "urgency": "normal",
        "summary": "Leak",
        "description": "A water pipe is leaking inside the kitchen.",
        "requires_immediate_attention": False,
    }

    with pytest.raises(ValidationError):
        MaintenanceRequestUnderstanding.model_validate(data)
