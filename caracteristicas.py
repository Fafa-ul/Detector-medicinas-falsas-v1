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

# Palabras que suelen preceder a la fecha de vencimiento
_ETIQUETA = (
    r"(?:EXPIRY|EXP\.?\s*DATE|EXP|VENCIMIENTO|VENC|VTO|F\.?\s*VENC|FV|CADUCIDAD|CAD)"
    r"\.?\s*[:\-]?\s*"
)

_RE_NUMERICA = re.compile(
    _ETIQUETA + r"(?:(\d{1,2})[/\-.\s])?(\d{1,2})[/\-.\s](\d{2,4})", re.I
)
_RE_TEXTUAL = re.compile(
    _ETIQUETA + r"(?:(\d{1,2})[/\-.\s])?([A-Za-z]{3})[A-Za-z]*[/\-.\s]?(\d{2,4})", re.I
)


def _anio(a: str) -> int:
    n = int(a)
    return n + 2000 if n < 100 else n


def _fin_de_mes(anio: int, mes: int) -> date:
    """Las fechas de vencimiento valen hasta el último día del mes."""
    return date(anio, mes, calendar.monthrange(anio, mes)[1])


def extraer_vencimiento(texto: str):
    """Devuelve la fecha de vencimiento encontrada (date) o None."""
    try:
        m = _RE_TEXTUAL.search(texto)
        if m:
            mes = _MESES.get(m.group(2).upper())
            if mes:
                return _fin_de_mes(_anio(m.group(3)), mes)

        m = _RE_NUMERICA.search(texto)
        if m:
            _, mes, anio = m.groups()
            mes_n = int(mes)
            if 1 <= mes_n <= 12:
                return _fin_de_mes(_anio(anio), mes_n)
    except ValueError:
        # año fuera de rango, etc.
        return None
    return None


def estado_vencimiento(texto: str):
    """Devuelve (fecha, estado) con estado en {'vigente', 'vencido', 'no_detectado'}."""
    f = extraer_vencimiento(texto)
    if f is None:
        return None, "no_detectado"
    return f, ("vencido" if f < date.today() else "vigente")
