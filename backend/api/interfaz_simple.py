# interfaz_simple.py
import streamlit as st
import requests
from PIL import Image
import io

st.title("Sistema de Reconocimiento de Placas")

uploaded_file = st.file_uploader("Sube una foto de la placa", type=["jpg", "jpeg", "png"])

if uploaded_file is not None:
    if st.button("Reconocer"):
        files = {'archivo': uploaded_file}
        response = requests.post(
            "http://127.0.0.1:8000/reconocer_placa",
            files=files
        )
        
        if response.status_code == 200:
            data = response.json()
            if 'colaborador_y_vehiculo' in data:
                col = data['colaborador_y_vehiculo']
                st.success(f"Placa: {data['placa_usada_para_busqueda']}")
                st.write(f"Nombre: {col['nombre_completo']}")
                st.write(f"Empleado: {col['no_empleado']}")
                st.write(f"Area: {col['area']}")
            else:
                st.warning(data.get('mensaje', 'Placa no encontrada'))
        else:
            st.error("Error en el servidor")