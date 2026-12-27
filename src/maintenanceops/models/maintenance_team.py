import uuid

from sqlalchemy import String, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class MaintenanceTeam(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "maintenance_teams"

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    specialty: Mapped[str] = mapped_column(String(100), nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    property: Mapped["Property"] = relationship(
        back_populates="maintenance_teams",
    )

    users: Mapped[list["User"]] = relationship(
        back_populates="team",
    )
    work_orders: Mapped[list["WorkOrder"]] = relationship(
        back_populates="team",
    )