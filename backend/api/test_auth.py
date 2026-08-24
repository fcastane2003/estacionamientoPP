import requests
import json

def test_login():
    url = "http://127.0.0.1:8000/api/auth/login"
    data = {
        "username": "admin",
        "password": "admin123"
    }
    
    try:
        response = requests.post(url, json=data)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Login exitoso")
            print(f"Token: {result['access_token'][:50]}...")
            print(f"Usuario: {result['user']['username']}")
            print(f"Rol: {result['user']['rol']}")
            return result['access_token']
        else:
            print(f"❌ Error: {response.text}")
            return None
    except Exception as e:
        print(f"❌ Error de conexión: {e}")
        return None

def test_me(token):
    url = "http://127.0.0.1:8000/api/auth/me"
    headers = {"Authorization": f"Bearer {token}"}
    
    try:
        response = requests.get(url, headers=headers)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Usuario autenticado")
            print(f"Usuario: {result['username']}")
            print(f"Nombre: {result['nombre_completo']}")
            print(f"Rol: {result['rol']}")
        else:
            print(f"❌ Error: {response.text}")
    except Exception as e:
        print(f"❌ Error de conexión: {e}")

if __name__ == "__main__":
    print("=== TEST DE AUTENTICACION ===\n")
    token = test_login()
    
    if token:
        print("\n=== VERIFICANDO TOKEN ===\n")
        test_me(token)