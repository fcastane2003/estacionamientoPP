import sqlite3

DB_PATH = "../../database/empleados.db"

empleados = [
    ("ABC123", "Juan Pérez", "Finanzas", "555-1234"),
    ("XYZ789", "María López", "Recursos Humanos", "555-5678"),
    ("LMN456", "Carlos García", "IT", "555-9012")
]

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.executemany("INSERT OR REPLACE INTO empleados VALUES (?, ?, ?, ?)", empleados)
conn.commit()
conn.close()

print("Datos insertados correctamente.")
