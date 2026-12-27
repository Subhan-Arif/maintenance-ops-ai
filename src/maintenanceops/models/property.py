from sqlalchemy import String, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from maintenanceops.models.associations import manager_property_assignments

from maintenanceops.models.base import Base, UUIDMixin, TimestampMixin


class Property(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "properties"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    address: Mapped[str] = mapped_column(String(300), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    units: Mapped[list["Unit"]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
    )

    maintenance_teams: Mapped[list["MaintenanceTeam"]] = relationship(
        back_populates="property",
    )
    managers: Mapped[list["User"]] = relationship(
        secondary=manager_property_assignments,
        back_populates="managed_properties",
    )
