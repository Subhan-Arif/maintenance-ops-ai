
from enum import Enum

from pydantic import BaseModel, Field

from maintenanceops.models.maintenance_request import RequestUrgency


class MaintenanceCategory(str, Enum):
    PLUMBING = "plumbing"
    ELECTRICAL = "electrical"
    HVAC = "hvac"
    APPLIANCE = "appliance"
    STRUCTURAL = "structural"
    PEST_CONTROL = "pest_control"
    CLEANING = "cleaning"
    SECURITY = "security"
    GENERAL = "general"
    OTHER = "other"


class MaintenanceRequestUnderstanding(BaseModel):
    category: MaintenanceCategory = Field(
        description="The category that best describes the maintenance issue."
    )

    urgency: RequestUrgency = Field(
        description="The proposed urgency: low, normal, high, or emergency."
    )

    summary: str = Field(
        min_length=5,
        max_length=200,
        description="A concise summary of the tenant's maintenance complaint."
    )

    description: str = Field(
        min_length=10,
        max_length=2000,
        description="A clear and factual interpretation of the complaint."
    )

    requires_immediate_attention: bool = Field(
        description="Whether the complaint appears to require immediate attention."
    )

    missing_information: list[str] = Field(
        default_factory=list,
        description="Important information that is missing and may need clarification."
    )
