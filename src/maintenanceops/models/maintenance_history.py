import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class MaintenanceHistory(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "maintenance_history"

    unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("units.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    work_order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("work_orders.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    performed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    unit: Mapped["Unit"] = relationship(
        back_populates="maintenance_history",
    )

    work_order: Mapped["WorkOrder | None"] = relationship(
        back_populates="maintenance_history",
    )