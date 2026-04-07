from sqlalchemy.orm import Session

from app.crud.base import get_all
from app.models.vehicle import Vehicle
from app.schemas.vehicle import VehicleCreate


def list_vehicles(db: Session):
    return get_all(db, Vehicle)


def create_vehicle(db: Session, vehicle_in: VehicleCreate):
    vehicle = Vehicle(**vehicle_in.dict())
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle
