"""
core/utils.py
Funciones auxiliares: formateo, fechas, JSON, UUID.
"""
import json
import math
import uuid as _uuid
from datetime import datetime
from typing import Any


def formatear_moneda(valor: Any) -> str:
    try:
        valor = float(valor or 0)
        return f"$ {valor:,.2f}"
    except (ValueError, TypeError):
        return "$ 0.00"


def formatear_numero(valor: Any, decimales: int = 2) -> str:
    """Formatea un número sin símbolo de moneda y con separador de miles."""
    try:
        return f"{float(valor):,.{decimales}f}"
    except (ValueError, TypeError):
        return f"{0:.{decimales}f}"


def parsear_numero(texto: Any) -> float:
    """
    Convierte texto escrito por el usuario en un float mayor o igual que cero.

    Acepta formatos como ``1600``, ``1,600.00``, ``1600.50``,
    ``1.600,50`` y ``$ 1,600.00``. Lanza ``ValueError`` si no es válido.
    """
    if isinstance(texto, (int, float)):
        valor = float(texto)
    else:
        limpio = str(texto or "").strip()
        limpio = limpio.replace("$", "").replace(" ", "").replace("\u00a0", "")
        if not limpio:
            return 0.0

        if "," in limpio and "." in limpio:
            # El último separador escrito es el decimal.
            if limpio.rfind(",") > limpio.rfind("."):
                limpio = limpio.replace(".", "").replace(",", ".")
            else:
                limpio = limpio.replace(",", "")
        elif "," in limpio:
            partes = limpio.split(",")
            if len(partes) == 2 and 1 <= len(partes[1]) <= 2:
                limpio = partes[0] + "." + partes[1]
            elif len(partes) > 1 and all(len(p) == 3 for p in partes[1:]):
                limpio = "".join(partes)
            else:
                limpio = limpio.replace(",", ".")
        elif "." in limpio:
            partes = limpio.split(".")
            if len(partes) > 2 and all(len(p) == 3 for p in partes[1:]):
                limpio = "".join(partes)
            elif (len(partes) == 2 and len(partes[1]) == 3
                  and len(partes[0]) <= 3 and partes[0].isdigit()):
                # Caso español: 1.600 se interpreta como mil seiscientos.
                limpio = "".join(partes)

        if not limpio or limpio in ("-", "+", ".", ","):
            raise ValueError("Número inválido")

        try:
            valor = float(limpio)
        except (TypeError, ValueError):
            raise ValueError("Número inválido") from None

    if not math.isfinite(valor):
        raise ValueError("Número no finito")
    if valor < 0:
        raise ValueError("Número negativo")
    return valor


def redondear_cuota(valor: float) -> int:
    try:
        return int(round(float(valor or 0)))
    except (ValueError, TypeError):
        return 0


def ahora_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def hora_str() -> str:
    return datetime.now().strftime("%H:%M:%S")


def timestamp_archivo() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def nuevo_uuid() -> str:
    return str(_uuid.uuid4())


def a_json(obj: Any) -> str | None:
    if obj is None:
        return None
    try:
        if isinstance(obj, dict):
            return json.dumps(obj, ensure_ascii=False, default=str)
        if hasattr(obj, "keys"):  # sqlite3.Row
            data = dict(obj)
            return json.dumps(data, ensure_ascii=False, default=str)
        return json.dumps(obj, ensure_ascii=False, default=str)
    except Exception:
        return None


MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]