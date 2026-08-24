import requests
import json
import os

def probar(ruta):
    if not os.path.exists(ruta):
        print(f"❌ Archivo no existe: {ruta}")
        return
    
    print(f"📷 Probando: {ruta}")
    
    try:
        with open(ruta, 'rb') as f:
            files = {'archivo': (ruta, f, 'image/jpeg')}
            response = requests.post(
                "http://127.0.0.1:8000/reconocer_placa",
                files=files,
                timeout=30
            )
        
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print(f"Error: {response.text}")
    except requests.exceptions.ConnectionError:
        print("❌ Servidor no disponible. Asegurate de que uvicorn esta corriendo.")
    except Exception as e:
        print(f"❌ Error: {e}")
    print("-" * 60)

if __name__ == "__main__":
    imagenes = [
        "placacdmx.jpg",
        "Imagen 1.jpeg",
        "Imagen 2.jpeg",
        "Imagen 3.jpeg",
        "Imagen 4.jpeg",
        "Imagen 5.jpeg"
    ]
    for img in imagenes:
        probar(img)