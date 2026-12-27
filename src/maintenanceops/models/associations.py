from sqlalchemy import Column, ForeignKey, Table, Uuid

from maintenanceops.models.base import Base


manager_property_assignments = Table(
    "manager_property_assignments",
    Base.metadata,

    Column(
        "manager_id",
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),

    Column(
        "property_id",
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)