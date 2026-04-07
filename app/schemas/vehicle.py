from pydantic import BaseModel


class VehicleBase(BaseModel):
    vin: str
    make: str
    model: str


class VehicleCreate(VehicleBase):
    pass


class VehicleRead(VehicleBase):
    id: int

    class Config:
        orm_mode = True
