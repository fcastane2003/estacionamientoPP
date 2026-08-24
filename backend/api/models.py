from pydantic import BaseModel
from typing import Optional

class Colaborador(BaseModel):
    nombre_completo: str
    no_empleado: str
    telefono_institucional: Optional[str] = None
    extension: Optional[str] = None
    telefono_movil: Optional[str] = None
    correo_institucional: Optional[str] = None
    direccion_corporativa: Optional[str] = None
    area: Optional[str] = None
    ubicacion_edificio: Optional[str] = None

class Vehiculo(BaseModel):
    id_colaborador: int
    tipo_vehiculo: str
    marca: str
    modelo: str
    no_placa: str
    color: str

class ColaboradorResponse(BaseModel):
    id_colaborador: int
    nombre_completo: str
    no_empleado: str
    telefono_institucional: Optional[str] = None
    extension: Optional[str] = None
    telefono_movil: Optional[str] = None
    correo_institucional: Optional[str] = None
    direccion_corporativa: Optional[str] = None
    area: Optional[str] = None
    ubicacion_edificio: Optional[str] = None