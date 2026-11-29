"""
Cálculo de las 6 variables que usa el modelo de Orange.

Las fórmulas se dedujeron comparando "Nombre del medicamento" y "Texto OCR"
contra los valores de la hoja Datos_Orange (451 filas):

  sim_nombre_ocr        100.0 % de coincidencia
  nombre_en_ocr         100.0 %
  largo_ocr             100.0 %
  ocr_con_simbolos      100.0 %
  ocr_confusion_digito  100.0 %
  tiene_concentracion    99.8 % (450 de 451)

Además incluye la lectura de la fecha de vencimiento, que es una verificación
aparte (no forma parte del modelo).
"""
import calendar
import re
from datetime import date
from difflib import SequenceMatcher

NOMBRES_VARIABLES = [
    "sim_nombre_ocr",
    "nombre_en_ocr",
    "largo_ocr",
    "tiene_concentracion",
    "ocr_con_simbolos",
    "ocr_confusion_digito",
]

_UNIDADES = r"(?:mg|mcg|µg|ug|g|kg|ml|mL|l|L|ui|UI|u|U|%|meq|mEq|mmol|mol)"
_RE_CONCENTRACION = re.compile(r"\d+(?:[.,]\d+)?\s*" + _UNIDADES + r"(?![A-Za-z!|])")
_RE_CONFUSION = re.compile(r"\b[iIlL]g\b|[SO]\d[OS]")


def _tiene_concentracion(texto: str) -> int:
    """1 si hay un número seguido de una unidad (ej. 500mg, 25%, 10 mL)."""
    return int(bool(_RE_CONCENTRACION.search(texto)))


def calcular_variables(nombre: str, texto_ocr: str) -> dict:
    """Devuelve las 6 variables como diccionario {nombre_variable: valor}."""
    nombre = (nombre or "").strip()
    texto_ocr = (texto_ocr or "").strip()

    tiene_conc = _tiene_concentracion(texto_ocr)

    return {
        # parecido entre el nombre esperado y todo el texto leído (0 a 1)
        "sim_nombre_ocr": round(
            SequenceMatcher(None, nombre.lower(), texto_ocr.lower()).ratio(), 3
        ),
        # 1 si el nombre aparece tal cual dentro del texto leído
        "nombre_en_ocr": int(nombre.lower() in texto_ocr.lower()),
        # cantidad de caracteres del texto leído
        "largo_ocr": len(texto_ocr),
        "tiene_concentracion": tiene_conc,
        # cantidad de barras "|" (basura típica del OCR)
        "ocr_con_simbolos": texto_ocr.count("|"),
        # letras que parecen dígitos (S5O, ig, lg), solo si no se leyó concentración
        "ocr_confusion_digito": int(
            (not tiene_conc) and bool(_RE_CONFUSION.search(texto_ocr))
        ),
    }


# ------------------------------------------------- fecha de vencimiento
_MESES = {
    "ENE": 1, "FEB": 2, "MAR": 3, "ABR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AGO": 8, "SET": 9, "SEP": 9, "OCT": 10, "NOV": 11, "DIC": 12,
    "JAN": 1, "APR": 4, "AUG": 8, "DEC": 12,
}

# Etiquetas que preceden a la fecha de vencimiento (al final de la ventana previa)
_RE_ETQ_VENC = re.compile(
    r"(?:EXPIRY|EXP\.?\s*DATE|EXP|VENCIMIENTO|VENC|VTO|F\.?\s*VENC|FV|CADUCIDAD|CAD|USE\s*BY|BEST\s*BEFORE|BB|(?<![A-Za-z])E)"
    r"\.?\s*(?:DATE|FECHA)?\s*[:\-]?\s*$",
    re.I,
)
# Etiquetas que preceden a la fecha de fabricación (esas se descartan)
_RE_ETQ_FAB = re.compile(
    r"(?:FABRICACION|FABRICACIÓN|FABRIC|FAB|MFG|MFD|ELABORACION|ELABORACIÓN|ELAB|PROD|(?<![A-Za-z])M|(?<![A-Za-z])F)"
    r"\.?\s*(?:DATE|FECHA)?\s*[:\-]?\s*$",
    re.I,
)

_ANIO_MIN, _ANIO_MAX = 2015, 2045

_MES = r"(0{0,2}[1-9]|1[0-2])"
_SEP = r"[/\-.]"

# Cada patrón devuelve (dia, mes, año) a través de grupos con nombre
_PATRONES = [
    # 15/06/2026
    re.compile(r"(?<![\d/.\-])(?P<d>\d{1,2})" + _SEP + r"(?P<m>" + _MES[1:-1] + r")" + _SEP + r"(?P<a>\d{4})(?![\d])"),
    # 2026-06  /  2026/06
    re.compile(r"(?<![\d/.\-])(?P<a>20\d{2})" + _SEP + r"(?P<m>" + _MES[1:-1] + r")(?![\d/])"),
    # 06/2026  /  06-2026  /  06.2026
    re.compile(r"(?<![\d/.\-])(?P<m>" + _MES[1:-1] + r")" + _SEP + r"(?P<a>\d{4})(?![\d])"),
    # 06/26  /  06-26
    re.compile(r"(?<![\d/.\-])(?P<m>" + _MES[1:-1] + r")" + _SEP + r"(?P<a>\d{2})(?![\d/])"),
    # 05 2025  (separado por espacios, típico de impresión por inyección)
    re.compile(r"(?<![\d/.\-])(?P<m>" + _MES[1:-1] + r")\s+(?P<a>20\d{2})(?![\d])"),
    # DIC 2026  /  DIC-26  /  DICIEMBRE 2026
    re.compile(r"(?<![A-Za-z])(?P<t>[A-Za-z]{3})[A-Za-z]*[\s/.\-]*(?P<a>\d{4}|\d{2})(?![\d])"),
]


def _anio(a: str) -> int:
    n = int(a)
    return n + 2000 if n < 100 else n


def _construir(g: dict):
    """Arma un date (último día del mes si no hay día) o None si no es válida."""
    try:
        if "t" in g and g["t"] is not None:
            mes = _MESES.get(g["t"].upper())
            if not mes:
                return None
        else:
            mes = int(g["m"])
        anio = _anio(g["a"])
        if not (_ANIO_MIN <= anio <= _ANIO_MAX):
            return None
        dia = g.get("d")
        if dia is not None and 1 <= int(dia) <= calendar.monthrange(anio, mes)[1]:
            return date(anio, mes, int(dia))
        return date(anio, mes, calendar.monthrange(anio, mes)[1])
    except (ValueError, KeyError):
        return None


def _normalizar(texto: str) -> str:
    """Corrige confusiones típicas del OCR: la letra O leída en lugar del 0."""
    texto = re.sub(r"(?<![A-Za-z])[Oo](?=\d)", "0", texto)
    texto = re.sub(r"(?<=\d)[Oo](?=\d)", "0", texto)
    return texto


def _candidatas(texto: str):
    """Lista de (posicion, fecha, tipo) con tipo en {'venc', 'fab', 'suelta'}."""
    texto = _normalizar(texto)
    vistas, salida = set(), []
    for patron in _PATRONES:
        for m in patron.finditer(texto):
            f = _construir(m.groupdict())
            if f is None:
                continue
            ini, fin = m.span()
            if any(ini < f2 and fin > i2 for i2, f2 in vistas):
                continue  # ya cubierta por un patrón más específico
            vistas.add((ini, fin))
            previo = texto[max(0, ini - 30):ini]
            if _RE_ETQ_FAB.search(previo):
                tipo = "fab"
            elif _RE_ETQ_VENC.search(previo):
                tipo = "venc"
            else:
                tipo = "suelta"
            salida.append((ini, f, tipo))
    return sorted(salida)


def extraer_vencimiento(texto: str):
    """
    Devuelve (fecha, origen).
      origen = 'etiqueta' si la fecha venía precedida por EXP/VENC/VTO...
      origen = 'inferida' si no había etiqueta y se eligió la fecha más tardía
               que no fuera de fabricación (el vencimiento siempre es posterior).
      (None, None) si no se encontró ninguna.
    """
    cands = _candidatas(texto or "")
    con_etiqueta = [f for _, f, t in cands if t == "venc"]
    if con_etiqueta:
        return max(con_etiqueta), "etiqueta"
    sueltas = [f for _, f, t in cands if t == "suelta"]
    if sueltas:
        return max(sueltas), "inferida"
    return None, None


def estado_vencimiento(texto: str):
    """
    Devuelve (fecha, estado, origen)
      estado in {'vigente', 'vencido', 'no_detectado'}
      origen in {'etiqueta', 'inferida', None}
    """
    f, origen = extraer_vencimiento(texto)
    if f is None:
        return None, "no_detectado", None
    return f, ("vencido" if f < date.today() else "vigente"), origen


# ------------------------------------------------- OCR enfocado en fechas
def leer_fechas_foto(imagen, ancho_objetivo: int = 1800) -> str:
    """
    OCR pensado para encontrar la fecha de vencimiento en una foto.

    La impresión de lote/fecha suele estar inclinada, en puntos y en letra pequeña,
    sobre un fondo con ruido. Por eso:
      1. se amplía la imagen,
      2. se deja solo lo que es claramente más oscuro que su entorno (la tinta),
      3. se prueban varias rotaciones y dos modos de lectura de Tesseract.
    Devuelve el texto de la mejor lectura (la que trae la fecha con etiqueta, o si no,
    alguna fecha). Si ninguna sirve, devuelve "".
    """
    import numpy as np
    import pytesseract
    from PIL import Image, ImageFilter, ImageOps

    img = Image.open(imagen).convert("RGB")
    gris = ImageOps.grayscale(img)
    gris = gris.resize((ancho_objetivo, max(1, int(gris.height * ancho_objetivo / gris.width))), Image.LANCZOS)

    a = np.asarray(gris).astype(float)
    fondo = np.asarray(gris.filter(ImageFilter.GaussianBlur(25))).astype(float)
    tinta = np.where(a < fondo - 30, 0, 255).astype("uint8")
    binaria = Image.fromarray(tinta)

    mejor_texto, mejor_rango = "", 0
    for ang in (0, -22, -18, -26, -12, 12, 18, 22, 26, -32, 32):
        rot = binaria if ang == 0 else binaria.rotate(ang, expand=True, fillcolor=255)
        for psm in (6, 11):
            try:
                t = pytesseract.image_to_string(rot, config=f"--psm {psm}")
            except pytesseract.TesseractError:
                continue
            _, origen = extraer_vencimiento(t)
            rango = 2 if origen == "etiqueta" else (1 if origen == "inferida" else 0)
            if rango > mejor_rango:
                mejor_texto, mejor_rango = t, rango
            if rango == 2:
                return mejor_texto
    return mejor_texto
