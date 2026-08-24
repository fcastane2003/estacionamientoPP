import os
import uvicorn
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

if __name__ == "__main__":
    # Determinar si estamos en modo desarrollo o produccion
    env = os.getenv("ENV", "development")
    
    if env == "production":
        # Modo produccion con HTTPS
        uvicorn.run(
            "main:app",
            host="0.0.0.0",
            port=8000,
            ssl_keyfile="localhost-key.pem",
            ssl_certfile="localhost.pem",
            workers=4,
            log_level="info"
        )
    else:
        # Modo desarrollo
        uvicorn.run(
            "main:app",
            host="127.0.0.1",
            port=8000,
            reload=True,
            log_level="debug"
        )