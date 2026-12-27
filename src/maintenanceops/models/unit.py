import uuid

from sqlalchemy import String, Integer, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class Unit(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "units"

    __table_args__ = (
        UniqueConstraint(
            "property_id",
            "unit_number",
            name="uq_property_unit_number",
        ),
    )

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
    )

    unit_number: Mapped[str] = mapped_column(String(50), nullable=False)
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    property: Mapped["Property"] = relationship(
        back_populates="units",
    )

    users: Mapped[list["User"]] = relationship(
        back_populates="unit",
    )
    maintenance_requests: Mapped[list["MaintenanceRequest"]] = relationship(
        back_populates="unit",
    )
    maintenance_history: Mapped[list["MaintenanceHistory"]] = relationship(
        back_populates="unit",
    )