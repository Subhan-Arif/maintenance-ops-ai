from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from maintenanceops.models.associations import manager_property_assignments
from maintenanceops.models.maintenance_request import MaintenanceRequest
from maintenanceops.models.unit import Unit
from maintenanceops.models.user import User, UserRole
from maintenanceops.models.work_order import WorkOrder
from maintenanceops.schemas.maintenance_tools import UnitDetails


class MaintenanceRequestNotAccessibleError(Exception):
    """Raised when a request does not exist or the actor cannot access it."""


def get_unit_details(
    db: Session,
    request_id: UUID,
    actor_id: UUID,
) -> UnitDetails:
    """
    Retrieve unit and property details for an accessible maintenance request.

    The actor_id must come from trusted backend authentication context.
    It must never be selected or supplied by the LLM.
    """

    # Load the actor and determine their role from the database.
    actor = db.scalar(
        select(User).where(User.id == actor_id)
    )

    if actor is None:
        raise MaintenanceRequestNotAccessibleError(
            "Maintenance request not found or access denied."
        )

    # Load the request together with its unit and property.
    maintenance_request = db.scalar(
        select(MaintenanceRequest)
        .options(
            joinedload(MaintenanceRequest.unit)
            .joinedload(Unit.property)
        )
        .where(MaintenanceRequest.id == request_id)
    )

    if maintenance_request is None:
        raise MaintenanceRequestNotAccessibleError(
            "Maintenance request not found or access denied."
        )

    has_access = False

    # Tenants can access only requests they submitted.
    if actor.role == UserRole.TENANT:
        has_access = maintenance_request.submitted_by == actor.id

    # Managers can access requests belonging to their assigned properties.
    elif actor.role == UserRole.MANAGER:
        assignment = db.scalar(
            select(manager_property_assignments.c.manager_id)
            .join(
                Unit,
                manager_property_assignments.c.property_id
                == Unit.property_id,
            )
            .where(
                manager_property_assignments.c.manager_id == actor.id,
                Unit.id == maintenance_request.unit_id,
            )
            .limit(1)
        )

        has_access = assignment is not None

    # Technicians can access requests assigned to them through a work order.
    elif actor.role == UserRole.TECHNICIAN:
        assigned_work_order = db.scalar(
            select(WorkOrder.id)
            .where(
                WorkOrder.request_id == maintenance_request.id,
                WorkOrder.technician_id == actor.id,
            )
            .limit(1)
        )

        has_access = assigned_work_order is not None

    if not has_access:
        raise MaintenanceRequestNotAccessibleError(
            "Maintenance request not found or access denied."
        )

    unit = maintenance_request.unit
    property_details = unit.property

    return UnitDetails(
        request_id=maintenance_request.id,
        unit_id=unit.id,
        unit_number=unit.unit_number,
        floor=unit.floor,
        bedrooms=unit.bedrooms,
        property_name=property_details.name,
        property_address=property_details.address,
        property_city=property_details.city,
        property_country=property_details.country,
    )