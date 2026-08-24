import numpy as np
import cv2
import os
from fastapi import FastAPI, HTTPException, UploadFile, File, status, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer
import pytesseract

# AUTH - Importaciones
from auth import verificar_password, crear_token_acceso, ACCESS_TOKEN_EXPIRE_MINUTES
from auth_db import init_auth_db, obtener_usuario_por_username, crear_usuario, listar_usuarios
from dependencies import get_current_active_user, require_roles
from auth_models import UsuarioLogin, UsuarioCreate

from db import (
    init_db, insertar_colaborador, insertar_vehiculo, buscar_por_placa,
    obtener_colaborador_por_id, get_db_connection, listar_placas_registradas
)
from models import Colaborador, Vehiculo, ColaboradorResponse
from ocr import reconocer_placa

# Obtener la ruta base del proyecto
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(title="Sistema de Reconocimiento de Placas", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inicializar bases de datos
init_db()
init_auth_db()

# Servir archivos estaticos
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
async def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

@app.get("/manifest.json")
async def serve_manifest():
    return FileResponse(os.path.join(STATIC_DIR, "manifest.json"))

# ===== ENDPOINTS DE AUTENTICACION =====

@app.post("/api/auth/login")
def login(login_data: UsuarioLogin):
    usuario = obtener_usuario_por_username(login_data.username)
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos"
        )

    if not verificar_password(login_data.password, usuario["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o contraseña incorrectos"
        )

    if not usuario["activo"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario desactivado"
        )

    token_data = {
        "sub": usuario["username"],
        "rol": usuario["rol"],
        "nombre": usuario["nombre_completo"]
    }
    token = crear_token_acceso(token_data)

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": {
            "id": usuario["id"],
            "username": usuario["username"],
            "nombre_completo": usuario["nombre_completo"],
            "rol": usuario["rol"]
        }
    }

@app.post("/api/auth/register")
def register_usuario(usuario: UsuarioCreate, current_user: dict = Depends(require_roles(["admin"]))):
    user_id = crear_usuario(
        usuario.username,
        usuario.email,
        usuario.password,
        usuario.nombre_completo,
        usuario.rol
    )
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El usuario o email ya existe"
        )
    return {"mensaje": "Usuario creado correctamente", "id": user_id}

@app.get("/api/auth/usuarios")
def listar_usuarios_endpoint(current_user: dict = Depends(require_roles(["admin"]))):
    usuarios = listar_usuarios()
    return {"usuarios": usuarios}

@app.get("/api/auth/me")
def get_me(current_user: dict = Depends(get_current_active_user)):
    return {
        "id": current_user["id"],
        "username": current_user["username"],
        "nombre_completo": current_user["nombre_completo"],
        "rol": current_user["rol"]
    }

# ===== ENDPOINTS DEL SISTEMA =====

@app.get("/diagnostico_ocr")
def diagnostico_ocr():
    try:
        version = str(pytesseract.get_tesseract_version())
        return {
            "tesseract_encontrado": True,
            "version": version,
            "ruta_usada": pytesseract.pytesseract.tesseract_cmd,
        }
    except Exception as e:
        return {
            "tesseract_encontrado": False,
            "error": str(e),
            "sugerencia": "Instala Tesseract-OCR desde https://github.com/UB-Mannheim/tesseract/wiki"
        }

@app.post("/registrar_colaborador")
def registrar_colaborador(colaborador: Colaborador, current_user: dict = Depends(require_roles(["admin", "operador"]))):
    datos = (
        colaborador.nombre_completo,
        colaborador.no_empleado,
        colaborador.telefono_institucional,
        colaborador.extension,
        colaborador.telefono_movil,
        colaborador.correo_institucional,
        colaborador.direccion_corporativa,
        colaborador.area,
        colaborador.ubicacion_edificio
    )
    id_colaborador = insertar_colaborador(datos)

    colaborador_response = ColaboradorResponse(
        id_colaborador=id_colaborador,
        nombre_completo=colaborador.nombre_completo,
        no_empleado=colaborador.no_empleado,
        telefono_institucional=colaborador.telefono_institucional,
        extension=colaborador.extension,
        telefono_movil=colaborador.telefono_movil,
        correo_institucional=colaborador.correo_institucional,
        direccion_corporativa=colaborador.direccion_corporativa,
        area=colaborador.area,
        ubicacion_edificio=colaborador.ubicacion_edificio
    )

    return {
        "mensaje": "Colaborador registrado correctamente",
        "colaborador": colaborador_response.dict(),
        "id_colaborador": id_colaborador
    }

@app.post("/registrar_vehiculo")
def registrar_vehiculo(vehiculo: Vehiculo, current_user: dict = Depends(require_roles(["admin", "operador"]))):
    colaborador = obtener_colaborador_por_id(vehiculo.id_colaborador)
    if not colaborador:
        raise HTTPException(status_code=404, detail="Colaborador no encontrado")

    id_vehiculo = insertar_vehiculo(
        vehiculo.id_colaborador,
        vehiculo.tipo_vehiculo,
        vehiculo.marca,
        vehiculo.modelo,
        vehiculo.no_placa,
        vehiculo.color
    )
    return {
        "mensaje": "Vehiculo registrado correctamente",
        "vehiculo": vehiculo.dict(),
        "id_vehiculo": id_vehiculo
    }

@app.get("/buscar_placa/{placa}")
def buscar_placa(placa: str, current_user: dict = Depends(get_current_active_user)):
    resultado = buscar_por_placa(placa.upper())
    if resultado:
        return {
            "id_colaborador": resultado[0],
            "nombre_completo": resultado[1],
            "no_empleado": resultado[2],
            "telefono_institucional": resultado[3],
            "extension": resultado[4],
            "telefono_movil": resultado[5],
            "correo_institucional": resultado[6],
            "direccion_corporativa": resultado[7],
            "area": resultado[8],
            "ubicacion_edificio": resultado[9],
            "tipo_vehiculo": resultado[10],
            "marca": resultado[11],
            "modelo": resultado[12],
            "no_placa": resultado[13],
            "color": resultado[14]
        }
    else:
        raise HTTPException(status_code=404, detail="Placa no encontrada")

@app.post("/reconocer_placa")
async def reconocer_placa_endpoint(
    archivo: UploadFile = File(...),
    current_user: dict = Depends(get_current_active_user)
):
    contenido = await archivo.read()
    arreglo = np.frombuffer(contenido, dtype=np.uint8)
    imagen = cv2.imdecode(arreglo, cv2.IMREAD_COLOR)

    if imagen is None:
        raise HTTPException(status_code=400, detail="No se pudo leer la imagen enviada")

    placas_registradas = listar_placas_registradas()
    try:
        resultado_ocr = reconocer_placa(imagen, placas_registradas=placas_registradas)
    except pytesseract.TesseractNotFoundError:
        raise HTTPException(
            status_code=500,
            detail="Tesseract-OCR no esta instalado"
        )

    placa_final = resultado_ocr["placa_corregida"] or resultado_ocr["placa"]

    respuesta = {
        "ocr": resultado_ocr,
        "placa_usada_para_busqueda": placa_final,
    }

    if not placa_final:
        respuesta["mensaje"] = "No se pudo reconocer ninguna placa en la imagen"
        return respuesta

    if resultado_ocr["confianza"] < 0.4:
        respuesta["advertencia"] = "Confianza baja en el reconocimiento"

    datos_vehiculo = buscar_por_placa(placa_final)
    if not datos_vehiculo:
        respuesta["mensaje"] = f"Placa '{placa_final}' no encontrada en la base de datos"
        return respuesta

    respuesta["colaborador_y_vehiculo"] = {
        "id_colaborador": datos_vehiculo[0],
        "nombre_completo": datos_vehiculo[1],
        "no_empleado": datos_vehiculo[2],
        "telefono_institucional": datos_vehiculo[3],
        "extension": datos_vehiculo[4],
        "telefono_movil": datos_vehiculo[5],
        "correo_institucional": datos_vehiculo[6],
        "direccion_corporativa": datos_vehiculo[7],
        "area": datos_vehiculo[8],
        "ubicacion_edificio": datos_vehiculo[9],
        "tipo_vehiculo": datos_vehiculo[10],
        "marca": datos_vehiculo[11],
        "modelo": datos_vehiculo[12],
        "no_placa": datos_vehiculo[13],
        "color": datos_vehiculo[14],
    }
    return respuesta

@app.get("/colaboradores")
def listar_colaboradores(current_user: dict = Depends(get_current_active_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id_colaborador, nombre_completo, no_empleado, area
        FROM colaboradores
        ORDER BY id_colaborador
    """)
    resultados = cursor.fetchall()
    conn.close()

    colaboradores = []
    for r in resultados:
        colaboradores.append({
            "id_colaborador": r[0],
            "nombre_completo": r[1],
            "no_empleado": r[2],
            "area": r[3]
        })
    return {"colaboradores": colaboradores}