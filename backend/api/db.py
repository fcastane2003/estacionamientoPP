import sqlite3
import os

# Ruta absoluta basada en la ubicacion de este archivo, no en el directorio
# desde donde se ejecute el proceso (con la ruta relativa anterior,
# "../../database/empleados.db", conectar desde una carpeta distinta
# silenciosamente creaba/leia una base de datos vacia en otro lugar).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "..", "..", "database", "empleados.db")
DB_PATH = os.path.normpath(DB_PATH)


def get_db_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.text_factory = str
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS colaboradores (
            id_colaborador INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_completo TEXT NOT NULL,
            no_empleado TEXT UNIQUE NOT NULL,
            telefono_institucional TEXT,
            extension TEXT,
            telefono_movil TEXT,
            correo_institucional TEXT,
            direccion_corporativa TEXT,
            area TEXT,
            ubicacion_edificio TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vehiculos (
            id_vehiculo INTEGER PRIMARY KEY AUTOINCREMENT,
            id_colaborador INTEGER,
            tipo_vehiculo TEXT,
            marca TEXT,
            modelo TEXT,
            no_placa TEXT UNIQUE NOT NULL,
            color TEXT,
            FOREIGN KEY (id_colaborador) REFERENCES colaboradores(id_colaborador)
        )
    """)

    conn.commit()
    conn.close()


def insertar_colaborador(datos):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO colaboradores 
        (nombre_completo, no_empleado, telefono_institucional, extension, 
         telefono_movil, correo_institucional, direccion_corporativa, area, 
         ubicacion_edificio)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, datos)
    conn.commit()
    id_colaborador = cursor.lastrowid
    conn.close()
    return id_colaborador


def insertar_vehiculo(id_colaborador, tipo, marca, modelo, placa, color):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO vehiculos 
        (id_colaborador, tipo_vehiculo, marca, modelo, no_placa, color)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (id_colaborador, tipo, marca, modelo, placa, color))
    conn.commit()
    id_vehiculo = cursor.lastrowid
    conn.close()
    return id_vehiculo


def buscar_por_placa(placa: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.id_colaborador, c.nombre_completo, c.no_empleado, 
               c.telefono_institucional, c.extension, c.telefono_movil,
               c.correo_institucional, c.direccion_corporativa, c.area, 
               c.ubicacion_edificio,
               v.tipo_vehiculo, v.marca, v.modelo, v.no_placa, v.color
        FROM vehiculos v
        JOIN colaboradores c ON v.id_colaborador = c.id_colaborador
        WHERE v.no_placa = ?
    """, (placa,))
    result = cursor.fetchone()
    conn.close()
    return result


def obtener_colaborador_por_id(id_colaborador):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id_colaborador, nombre_completo, no_empleado, 
               telefono_institucional, extension, telefono_movil,
               correo_institucional, direccion_corporativa, area, 
               ubicacion_edificio
        FROM colaboradores
        WHERE id_colaborador = ?
    """, (id_colaborador,))
    result = cursor.fetchone()
    conn.close()
    return result


def listar_placas_registradas():
    """
    Devuelve todas las placas ya registradas en la base de datos. Se usa
    para la correccion por fuzzy-matching del modulo OCR: en vez de
    memorizar errores de OCR especificos, se compara el texto reconocido
    contra el universo real de placas existentes.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT no_placa FROM vehiculos")
    resultado = [row[0] for row in cursor.fetchall()]
    conn.close()
    return resultado
