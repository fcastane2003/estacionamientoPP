"""
Modulo de reconocimiento de placas mexicanas.

Arquitectura del pipeline (imagen -> texto de placa):
    1. detectar_y_enderezar_placa()  -> localiza el rectangulo de la placa
       en la foto y corrige la perspectiva/inclinacion.
    2. aislar_linea_caracteres()     -> dentro de la placa ya enderezada,
       aisla solo la fila de caracteres grandes (ignora logos, codigos de
       barras, QR y texto pequeno de la entidad federativa).
    3. ocr_con_consenso()            -> corre Tesseract con varias
       configuraciones (psm) sobre esa franja y se queda con el resultado
       que mas veces produce una placa con formato valido.
    4. extraer_placa_avanzado()      -> valida/normaliza el texto crudo
       contra los formatos reales de placas mexicanas.

Nunca se hardcodean placas especificas: todo el reconocimiento se basa en
geometria (forma/tamano de los caracteres) y en los formatos reales de placa,
no en memorizar resultados de OCR previos.
"""

import re
import os
import sys
import cv2
import numpy as np
import pytesseract

# En Windows, el instalador de Tesseract no siempre queda en el PATH del
# sistema, y pytesseract (que solo es el wrapper de Python) no trae el
# motor OCR en si -- necesita encontrar tesseract.exe. Probamos las rutas
# de instalacion mas comunes; si no aparece en ninguna, dejamos que
# pytesseract use lo que haya en el PATH (y si tampoco esta ahi, tronara
# con un mensaje claro en vez de fallar silenciosamente).
if sys.platform.startswith("win"):
    _rutas_candidatas = [
        r"C:\Users\francisco.castaneda\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ]
    for _ruta in _rutas_candidatas:
        if os.path.isfile(_ruta):
            pytesseract.pytesseract.tesseract_cmd = _ruta
            break

# Formatos reales de placas mexicanas de automovil particular que soportamos,
# del mas especifico (7 caracteres) al mas corto, para no truncar coincidencias
PATRONES_PLACA = [
    r'[A-Z]{3}\d{3}[A-Z]',   # 3L3N1L  - PRF870C, NSD440C (formato actual, 7 car.)
    r'[A-Z]\d{2}[A-Z]{3}',   # 1L2N3L  - A22ALF, L88ALP  (formato actual, 6 car.)
    r'\d{3}[A-Z]{3}',        # 3N3L    - 407YLF, 974YSE  (formato DF anterior a 2019)
]


def extraer_placa_avanzado(texto):
    """
    Valida/normaliza un texto crudo de OCR contra los formatos reales de
    placas mexicanas. No usa ningun diccionario de casos memorizados: solo
    geometria de patrones. Devuelve la placa en mayusculas sin separadores,
    o None si no encuentra nada que calce.
    """
    if not texto:
        return None

    texto = texto.upper().strip()
    texto_limpio = re.sub(r'[^A-Z0-9]', '', texto)

    candidatos = []
    for patron in PATRONES_PLACA:
        for m in re.finditer(patron, texto_limpio):
            candidatos.append(m.group())

    if candidatos:
        candidatos.sort(key=len, reverse=True)  # preferir el match mas largo/especifico
        return candidatos[0]

    # Fallback laxo: secuencia alfanumerica de 5-8 caracteres con mezcla de letras/numeros
    for seq in re.findall(r'[A-Z0-9]{5,8}', texto_limpio):
        letras = sum(1 for c in seq if c.isalpha())
        numeros = sum(1 for c in seq if c.isdigit())
        if letras >= 2 and numeros >= 2:
            return seq

    return None


def detectar_y_enderezar_placa(imagen_bgr):
    """
    Busca el rectangulo de la placa (region clara, proporcion ~2:1) en la
    foto completa y corrige su perspectiva para dejarla de frente.
    Si no encuentra un candidato razonable, devuelve la imagen original.
    """
    h, w = imagen_bgr.shape[:2]
    gray = cv2.cvtColor(imagen_bgr, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, mask = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    mejor_rect, mejor_area = None, 0
    for m in (mask, cv2.bitwise_not(mask)):
        contornos, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in contornos:
            area = cv2.contourArea(c)
            if area < (w * h * 0.15):
                continue
            rect = cv2.minAreaRect(c)
            rw, rh = rect[1]
            if rw == 0 or rh == 0:
                continue
            aspecto = max(rw, rh) / min(rw, rh)
            if 1.6 < aspecto < 3.2 and area > mejor_area:
                mejor_rect, mejor_area = rect, area

    if mejor_rect is None:
        return imagen_bgr

    box = cv2.boxPoints(mejor_rect).astype("float32")
    s = box.sum(axis=1)
    diff = np.diff(box, axis=1)
    tl, br = box[np.argmin(s)], box[np.argmax(s)]
    tr, bl = box[np.argmin(diff)], box[np.argmax(diff)]
    src = np.array([tl, tr, br, bl], dtype="float32")

    ancho_dst = 600
    alto_dst = int(ancho_dst / 2.0)
    dst = np.array([[0, 0], [ancho_dst, 0], [ancho_dst, alto_dst], [0, alto_dst]], dtype="float32")

    M = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(imagen_bgr, M, (ancho_dst, alto_dst))


def aislar_linea_caracteres(placa_img):
    """
    Dentro de la placa ya enderezada, aisla la franja horizontal que
    contiene solo los caracteres grandes de la placa (no el logo del
    estado, ni el codigo QR/barras, ni el texto pequeno inferior).

    Estrategia: los caracteres de la placa son los elementos de texto mas
    altos y con proporcion ancho/alto tipica de una letra o numero. Se
    descartan tanto el texto pequeno decorativo como los artefactos de
    sombra/borde (delgados y anormalmente altos) que deja el enderezado
    por perspectiva.
    """
    gray = cv2.cvtColor(placa_img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Limpiar el marco que deja el warp de perspectiva
    m, mn = int(h * 0.04), int(w * 0.02)
    thresh[:m, :] = 0
    thresh[-m:, :] = 0
    thresh[:, :mn] = 0
    thresh[:, -mn:] = 0

    contornos, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cajas = [cv2.boundingRect(c) for c in contornos]
    cajas = [c for c in cajas if c[2] >= 3 and c[3] >= 3]
    if not cajas:
        return placa_img

    cajas = [c for c in cajas if c[2] < w * 0.30 and c[3] < h * 0.85]

    candidatos = [c for c in cajas if c[3] >= h * 0.25 and (c[2] / c[3]) >= 0.28]
    cajas = candidatos if candidatos else cajas
    if not cajas:
        return placa_img

    # Agrupar por alineacion vertical (misma fila) y quedarnos con el
    # grupo con mas caracteres alineados
    tolerancia = h * 0.12
    centros = sorted(((y + ch / 2, (x, y, cw, ch)) for x, y, cw, ch in cajas), key=lambda t: t[0])
    grupos, grupo = [], [centros[0]]
    for cy, caja in centros[1:]:
        if abs(cy - grupo[-1][0]) <= tolerancia:
            grupo.append((cy, caja))
        else:
            grupos.append(grupo)
            grupo = [(cy, caja)]
    grupos.append(grupo)

    mejor_grupo = max(grupos, key=lambda g: (len(g), sum(c[3] for _, c in g) / len(g)))
    grandes = [c for _, c in mejor_grupo]

    x0 = min(c[0] for c in grandes)
    y0 = min(c[1] for c in grandes)
    x1 = max(c[0] + c[2] for c in grandes)
    y1 = max(c[1] + c[3] for c in grandes)

    pad_y = int((y1 - y0) * 0.18)
    pad_x = int((x1 - x0) * 0.06) + 15
    y0, y1 = max(0, y0 - pad_y), min(h, y1 + pad_y)
    x0, x1 = max(0, x0 - pad_x), min(w, x1 + pad_x)

    return placa_img[y0:y1, x0:x1]


def preparar_para_tesseract(franja):
    gray = cv2.cvtColor(franja, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    escala = 4
    gray = cv2.resize(gray, (w * escala, h * escala), interpolation=cv2.INTER_CUBIC)
    gray = cv2.bilateralFilter(gray, 9, 20, 20)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return thresh


def ocr_con_consenso(imagen_ocr):
    """
    Corre Tesseract con varias configuraciones (psm) sobre la franja de
    caracteres y devuelve (placa, confianza, detalle) donde:
      - placa: la mejor placa candidata segun consenso entre configuraciones
                (o None si ninguna produjo un match valido)
      - confianza: fraccion de configuraciones que coincidieron en esa placa
      - detalle: dict con el conteo de votos por candidato, para logging/debug
    """
    votos = {}
    total_intentos = 0
    for psm in (6, 7, 8, 11, 13):
        config = f'--psm {psm} -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-'
        texto = pytesseract.image_to_string(imagen_ocr, config=config).strip()
        total_intentos += 1
        placa = extraer_placa_avanzado(texto)
        if placa:
            votos[placa] = votos.get(placa, 0) + 1

    if not votos:
        return None, 0.0, {}

    mejor_placa = max(votos, key=votos.get)
    confianza = votos[mejor_placa] / total_intentos
    return mejor_placa, confianza, votos


def _distancia_edicion(a, b):
    """Distancia de Levenshtein simple, sin dependencias externas."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = curr
    return prev[-1]


def corregir_contra_placas_registradas(candidato, placas_registradas, distancia_maxima=2):
    """
    Reemplazo principiado del viejo diccionario de 'correcciones' hardcodeadas.

    En vez de memorizar que un string exacto de OCR corresponde a una placa
    exacta (lo cual solo sirve para errores identicos en el futuro), esto
    compara el candidato contra el universo real de placas ya registradas
    en la base de datos (que es finito: solo existen las que registraste) y
    se queda con la mas parecida, siempre que la diferencia sea pequena y
    claramente la mejor opcion (no un empate ambiguo).

    Esto SI generaliza: corrige errores de OCR nuevos (letras confundidas,
    caracteres faltantes) siempre que el resultado siga siendo reconocible,
    sin necesidad de haber visto ese error especifico antes.
    """
    if not candidato or not placas_registradas:
        return candidato, None

    distancias = sorted(
        ((p, _distancia_edicion(candidato, p)) for p in placas_registradas),
        key=lambda t: t[1]
    )
    mejor_placa, mejor_dist = distancias[0]

    if mejor_dist > distancia_maxima:
        return candidato, None  # ninguna placa registrada se parece lo suficiente

    if len(distancias) > 1 and distancias[1][1] == mejor_dist:
        return candidato, None  # empate: ambiguo, no adivinar

    return mejor_placa, mejor_dist


def reconocer_placa(imagen_bgr, placas_registradas=None):
    """
    Punto de entrada principal: recibe una imagen (array BGR de OpenCV, p.ej.
    ya leida con cv2.imread o decodificada de un upload) y devuelve:
        {
            "placa": str | None,
            "confianza": float,     # 0.0 - 1.0
            "votos": dict,          # candidatos vs. numero de configuraciones que los produjeron
        }
    Una confianza baja (p.ej. < 0.4, o un solo voto) es una senal de que el
    resultado deberia confirmarse manualmente antes de usarse, no de que el
    sistema "no funciona": el OCR sobre fotos reales de placas nunca es
    100% confiable, por eso este pipeline reporta que tan seguro esta en
    vez de devolver un texto sin mas.
    """
    enderezada = detectar_y_enderezar_placa(imagen_bgr)
    franja = aislar_linea_caracteres(enderezada)
    ocr_img = preparar_para_tesseract(franja)
    placa, confianza, votos = ocr_con_consenso(ocr_img)

    placa_corregida, distancia = placa, None
    if placas_registradas:
        placa_corregida, distancia = corregir_contra_placas_registradas(placa, placas_registradas)

    return {
        "placa": placa,                    # lo que dijo el OCR, sin corregir
        "placa_corregida": placa_corregida,  # tras comparar con la base de datos (si se paso)
        "distancia_correccion": distancia,   # None si no hubo correccion / no aplico
        "confianza": round(confianza, 2),
        "votos": votos,
    }


if __name__ == "__main__":
    import glob
    # En un caso real, esta lista vendria de una consulta a la base de
    # datos (SELECT no_placa FROM vehiculos), no hardcodeada asi
    placas_registradas_demo = ["ANA1234", "L88ALP", "PRF870C", "407YLF", "974YSE", "NSD440C", "A22ALF"]

    for path in sorted(glob.glob("/home/claude/test_images/*.jpeg")):
        img = cv2.imread(path)
        resultado = reconocer_placa(img, placas_registradas=placas_registradas_demo)
        print(f"{path.split('/')[-1]:20s} -> {resultado}")