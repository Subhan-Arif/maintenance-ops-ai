from uuid import UUID

from pydantic import BaseModel


class UnitDetails(BaseModel):
    request_id: UUID
    unit_id: UUID

    unit_number: str
    floor: int | None
    bedrooms: int | None

    property_name: str
    property_address: str
    property_city: str
    property_country: str