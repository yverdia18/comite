"""
core/migracion.py
Importación desde bases SQLite externas (formato cont_pcc) y exportación CSV.

El análisis es siempre de solo lectura. La importación crea un respaldo de la
base actual antes de escribir y se ejecuta dentro de una única transacción.
"""
import csv
import difflib
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from core import database as db
from core.utils import (
    MESES,
    a_json,
    ahora_str,
    nuevo_uuid,
    timestamp_archivo,
)


# Núcleos que ya existen en la app con un nombre distinto al de la BD externa.
MAPEO_NUCLEOS = {
    "nucleo_i_23": "I-23 (Dirección General)",
}

# Valores que la BD externa usa en la columna CI para indicar un estado.
# Se comparan sin espacios, porque la CI se normaliza antes de clasificarla.
CI_ESTADO = {
    "desactivacion", "desactivado", "fallecido", "fallecida",
    "moverali7", "moverali23", "moveranucleozonal",
    "baja", "inactivo", "inactiva",
}

MESES_NORMALIZADOS = {
    "enero": "Enero", "febrero": "Febrero", "marzo": "Marzo",
    "abril": "Abril", "mayo": "Mayo", "junio": "Junio",
    "julio": "Julio", "agosto": "Agosto", "septiembre": "Septiembre",
    "setiembre": "Septiembre", "octubre": "Octubre",
    "noviembre": "Noviembre", "diciembre": "Diciembre",
    "january": "Enero", "february": "Febrero", "march": "Marzo",
    "april": "Abril", "may": "Mayo", "june": "Junio", "july": "Julio",
    "august": "Agosto", "september": "Septiembre", "october": "Octubre",
    "november": "Noviembre", "december": "Diciembre",
}


# ============================================================
# NORMALIZACIÓN
# ============================================================

def _normalizar_texto(valor) -> str:
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return texto.strip().lower()


def _normalizar_nombre(valor) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _normalizar_texto(valor)).strip()


def _limpiar_nombre(valor) -> str:
    return re.sub(r"\s+", " ", str(valor or "")).strip()


def _normalizar_ci(valor) -> str:
    return re.sub(r"\s+", "", str(valor or "")).strip().upper()


def _tokens_nombre(valor) -> frozenset:
    vacias = {"de", "del", "la", "las", "los", "y", "da", "das", "do", "dos"}
    return frozenset(
        t for t in _normalizar_nombre(valor).split() if t not in vacias
    )


def _mes_normalizado(valor) -> str | None:
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto:
        return None
    return MESES_NORMALIZADOS.get(_normalizar_nombre(texto), texto)


def _normalizar_pagado(valor) -> str:
    texto = _normalizar_nombre(valor)
    if texto in ("si", "s", "1", "true", "pagado"):
        return "SI"
    return "NO"


def _normalizar_forma_pago(valor) -> str | None:
    texto = _normalizar_nombre(valor)
    if texto in ("efectivo", "cash"):
        return "EFECTIVO"
    if texto in ("transferencia", "transfer", "banco", "tarjeta"):
        return "TRANSFERENCIA"
    return None


def _a_float(valor) -> float:
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


def mapear_nucleo(nombre: str) -> str:
    """Convierte 'Núcleo_I_15' en 'I-15' y mantiene el núcleo I-23 local."""
    texto = _limpiar_nombre(nombre)
    normal = _normalizar_texto(texto)
    if normal in MAPEO_NUCLEOS:
        return MAPEO_NUCLEOS[normal]

    coincidencia = re.search(r"nucleo[_\s-]*i[_\s-]*(\d+)", normal)
    if coincidencia:
        numero = str(int(coincidencia.group(1)))
        clave = f"nucleo_i_{numero}"
        return MAPEO_NUCLEOS.get(clave, f"I-{numero}")
    return texto


def resolver_nucleo(nombre: str, nucleos_existentes) -> str:
    """
    Ajusta 'I-15' al nombre que ya usa la app, por ejemplo
    'I-15 (Servicios Generales)'. Solo cambia si hay una coincidencia única
    por código, para no mezclar 'I-2' con 'I-23'.
    """
    nombre = _limpiar_nombre(nombre)
    if not nombre:
        return nombre

    existentes = sorted(
        {_limpiar_nombre(n) for n in (nucleos_existentes or []) if n}
    )
    if nombre in existentes:
        return nombre

    base = _normalizar_texto(nombre)
    candidatos = [
        n for n in existentes
        if _normalizar_texto(n) == base
        or _normalizar_texto(n).startswith(base + " ")
        or _normalizar_texto(n).startswith(base + "(")
    ]
    if len(candidatos) == 1:
        return candidatos[0]
    return nombre


def _es_ci_estado(valor) -> bool:
    """True cuando la CI es un estado y no un documento identificativo."""
    normal = _normalizar_nombre(valor)
    if not normal:
        return True
    if normal in CI_ESTADO:
        return True
    return not any(c.isdigit() for c in normal)


def _ident(nombre: str) -> str:
    return '"' + str(nombre).replace('"', '""') + '"'


# ============================================================
# LECTURA DE LA BASE EXTERNA
# ============================================================

def _conectar_externa(ruta: Path) -> sqlite3.Connection:
    uri = f"file:{quote(ruta.as_posix(), safe='/:')}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only = ON")
    return con


def _columnas(con, tabla: str) -> list[dict]:
    filas = con.execute(
        "SELECT * FROM pragma_table_info(?) ORDER BY cid", (tabla,)
    ).fetchall()
    return [dict(f) for f in filas]


def _nombre_columna(columnas: list[dict], candidatos) -> str | None:
    normalizadas = {_normalizar_texto(c["name"]): c["name"] for c in columnas}
    for candidato in candidatos:
        if _normalizar_texto(candidato) in normalizadas:
            return normalizadas[_normalizar_texto(candidato)]
    return None


def _posible_tabla_pagos(columnas: list[dict]) -> bool:
    nombres = {_normalizar_texto(c["name"]) for c in columnas}
    tiene_ci = bool(nombres & {"ci", "carnet", "identidad"})
    tiene_periodo = bool(nombres & {"mes", "month"}) and bool(
        nombres & {"ano", "anio", "year"}
    )
    tiene_pago = bool(
        nombres & {"pagado", "cuota", "salario_1ra", "sal_1ra", "metodo_pago"}
    )
    return tiene_ci and (tiene_periodo or tiene_pago)


def _leer_militantes(con) -> list[dict]:
    columnas = _columnas(con, "militantes")
    col_id = _nombre_columna(columnas, ["id"])
    col_nucleo = _nombre_columna(columnas, ["nucleo", "clave_nucleo"])
    col_ci = _nombre_columna(columnas, ["ci", "carnet", "identidad"])
    col_nombre = _nombre_columna(
        columnas, ["nombre", "militante", "nombre_completo"]
    )
    if not col_ci or not col_nombre:
        raise ValueError(
            "La tabla 'militantes' no tiene columnas de CI y nombre."
        )

    campos = [c["name"] for c in columnas]
    filas = con.execute(
        "SELECT " + ", ".join(_ident(c) for c in campos) + " FROM militantes"
    ).fetchall()

    personas = []
    for indice, fila in enumerate(filas, start=1):
        datos = dict(fila)
        origen_id = datos.get(col_id) if col_id else indice
        try:
            origen_id = int(origen_id)
        except (TypeError, ValueError):
            origen_id = indice

        ci = _normalizar_ci(datos.get(col_ci))
        nombre = _limpiar_nombre(datos.get(col_nombre))
        nucleo_origen = _limpiar_nombre(
            datos.get(col_nucleo) if col_nucleo else ""
        ) or "Sin núcleo"
        inactivo = _es_ci_estado(ci)
        ci_destino = f"EXT-{origen_id}" if inactivo else ci

        personas.append({
            "origen_id": origen_id,
            "ci_origen": ci,
            "ci_destino": ci_destino,
            "nombre": nombre,
            "nucleo_origen": nucleo_origen,
            "nucleo_app": mapear_nucleo(nucleo_origen),
            "activo": 0 if inactivo else 1,
            "inactivo": inactivo,
            "_ci": _normalizar_ci(ci_destino),
            "_nombre": _normalizar_nombre(nombre),
            "_tokens": _tokens_nombre(nombre),
        })
    return personas


def _leer_pagos(con, tablas: list[str]) -> list[dict]:
    pagos = []
    for tabla in tablas:
        columnas = _columnas(con, tabla)
        if not _posible_tabla_pagos(columnas):
            continue

        col_id = _nombre_columna(columnas, ["id"])
        col_ci = _nombre_columna(columnas, ["ci", "carnet", "identidad"])
        col_nombre = _nombre_columna(
            columnas, ["militante", "nombre", "nombre_completo"]
        )
        col_mes = _nombre_columna(columnas, ["mes", "month"])
        col_anio = _nombre_columna(columnas, ["año", "ano", "anio", "year"])
        col_pagado = _nombre_columna(columnas, ["pagado", "estado"])
        col_metodo = _nombre_columna(
            columnas, ["metodo_pago", "forma_pago", "metodo"]
        )
        col_codigo = _nombre_columna(
            columnas, ["cod_transferencia", "codigo_pago", "codigo"]
        )
        col_sal1 = _nombre_columna(columnas, ["sal_1ra", "salario_1ra"])
        col_desc1 = _nombre_columna(columnas, ["desc_1ra"])
        col_sal2 = _nombre_columna(columnas, ["sal_2da", "salario_2da"])
        col_desc2 = _nombre_columna(columnas, ["desc_2da"])
        col_cuota = _nombre_columna(columnas, ["cuota"])

        if not (col_ci and col_nombre and col_mes and col_anio):
            continue

        campos = [c["name"] for c in columnas]
        filas = con.execute(
            "SELECT " + ", ".join(_ident(c) for c in campos) +
            f" FROM {_ident(tabla)}"
        ).fetchall()

        for fila in filas:
            datos = dict(fila)
            origen_id = datos.get(col_id) if col_id else None
            try:
                origen_id = int(origen_id)
            except (TypeError, ValueError):
                origen_id = None

            mes = _mes_normalizado(datos.get(col_mes))
            anio = datos.get(col_anio)
            try:
                anio = int(anio) if anio is not None else None
            except (TypeError, ValueError):
                anio = None

            salario_1ra = _a_float(datos.get(col_sal1)) if col_sal1 else 0.0
            desc_1ra = _a_float(datos.get(col_desc1)) if col_desc1 else 0.0
            salario_2da = _a_float(datos.get(col_sal2)) if col_sal2 else 0.0
            desc_2da = _a_float(datos.get(col_desc2)) if col_desc2 else 0.0
            cuota = _a_float(datos.get(col_cuota)) if col_cuota else 0.0

            pagos.append({
                "tabla": tabla,
                "id_origen": origen_id,
                "ci": _normalizar_ci(datos.get(col_ci)),
                "nombre": _limpiar_nombre(datos.get(col_nombre)),
                "nucleo_origen": tabla,
                "mes_original": datos.get(col_mes),
                "mes": mes,
                "anio": anio,
                "salario_1ra": salario_1ra,
                "desc_1ra": desc_1ra,
                "salario_2da": salario_2da,
                "desc_2da": desc_2da,
                "cuota": cuota,
                "pagado": _normalizar_pagado(
                    datos.get(col_pagado) if col_pagado else "NO"
                ),
                "forma_pago": _normalizar_forma_pago(
                    datos.get(col_metodo) if col_metodo else None
                ),
                "codigo_pago": str(
                    datos.get(col_codigo) or ""
                ).strip() if col_codigo else "",
            })
    return pagos


def _leer_externa(ruta) -> dict:
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el archivo: {ruta}")
    if not ruta.is_file():
        raise ValueError(f"La ruta no es un archivo: {ruta}")
    if ruta.read_bytes()[:16] != b"SQLite format 3\x00":
        raise ValueError("El archivo no tiene cabecera de base SQLite.")

    con = _conectar_externa(ruta)
    try:
        tablas = [
            r["name"] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        if "militantes" not in tablas:
            raise ValueError(
                "La base externa no contiene una tabla 'militantes'."
            )
        personas = _leer_militantes(con)
        pagos = _leer_pagos(con, tablas)
    finally:
        con.close()

    return {
        "ruta": str(ruta),
        "personas": personas,
        "pagos": pagos,
    }


# ============================================================
# VINCULACIÓN Y DEDUPLICACIÓN
# ============================================================

def _vincular_persona(ci, nombre, tabla, personas, mapas):
    ci_n = _normalizar_ci(ci)
    candidatos = mapas["ci"].get(ci_n, []) if ci_n else []
    if len(candidatos) == 1:
        return candidatos[0], "CI"

    nombre_n = _normalizar_nombre(nombre)
    candidatos = mapas["nombre"].get(nombre_n, []) if nombre_n else []
    if len(candidatos) == 1:
        return candidatos[0], "NOMBRE"
    mismo_nucleo = [p for p in candidatos if p["nucleo_origen"] == tabla]
    if len(mismo_nucleo) == 1:
        return mismo_nucleo[0], "NOMBRE_NUCLEO"

    tokens = _tokens_nombre(nombre)
    if tokens:
        candidatos = [
            p for p in personas
            if tokens <= p["_tokens"] or p["_tokens"] <= tokens
        ]
        mismo_nucleo = [p for p in candidatos if p["nucleo_origen"] == tabla]
        if len(mismo_nucleo) == 1:
            return mismo_nucleo[0], "ALIAS_NUCLEO"
        if len(candidatos) == 1:
            return candidatos[0], "ALIAS"

    mejores = []
    for persona in personas:
        ratio = difflib.SequenceMatcher(
            None, nombre_n, persona["_nombre"]
        ).ratio()
        if ratio >= 0.88:
            mejores.append((ratio, persona))
    mejores.sort(key=lambda par: -par[0])
    if mejores:
        if len(mejores) == 1 or mejores[0][0] - mejores[1][0] >= 0.05:
            return mejores[0][1], f"SIMILAR_{mejores[0][0]:.2f}"
    return None, "SIN_MATCH"


def _puntaje_pago(pago: dict) -> tuple:
    """Prefiere la fila con pago real y datos completos al deduplicar."""
    return (
        1 if pago["pagado"] == "SI" else 0,
        1 if pago["cuota"] else 0,
        1 if (pago["salario_1ra"] or pago["salario_2da"]) else 0,
        1 if pago["forma_pago"] else 0,
        1 if pago["codigo_pago"] else 0,
        sum(
            1 for campo in (
                "salario_1ra", "desc_1ra", "salario_2da", "desc_2da"
            )
            if pago[campo]
        ),
    )


def _deduplicar(pagos: list[dict]) -> tuple[list[dict], dict]:
    grupos = defaultdict(list)
    for pago in pagos:
        clave_persona = pago.get("persona_clave") or pago["persona_origen_id"]
        grupos[(clave_persona, pago["mes"], pago["anio"])].append(pago)

    unicos = []
    duplicados = 0
    identicos = 0
    diferentes = 0
    revisar = []
    campos = (
        "salario_1ra", "desc_1ra", "salario_2da", "desc_2da",
        "pagado", "forma_pago", "codigo_pago",
    )
    for clave, filas in grupos.items():
        if len(filas) == 1:
            unicos.append(filas[0])
            continue
        duplicados += 1
        ordenadas = sorted(filas, key=_puntaje_pago, reverse=True)
        elegido = dict(ordenadas[0])
        distinto = any(
            any(fila[campo] != elegido[campo] for campo in campos)
            for fila in ordenadas[1:]
        )
        if distinto:
            diferentes += 1
            elegido["revisar"] = True
            revisar.append(clave)
        else:
            identicos += 1
        elegido["duplicado"] = True
        unicos.append(elegido)

    return unicos, {
        "grupos": duplicados,
        "identicos": identicos,
        "diferentes": diferentes,
        "revisar": revisar,
    }


def _clave_pago(militante_id, mes, anio) -> tuple:
    return (int(militante_id), str(mes), int(anio))


# ============================================================
# ANÁLISIS
# ============================================================

def analizar_migracion(ruta) -> dict:
    """
    Lee la base externa y prepara un plan de migración sin escribir nada.

    Devuelve un dict con ``ok``, listas de militantes/pagos y un ``resumen``
    listo para mostrar en la vista previa.
    """
    try:
        externa = _leer_externa(ruta)
    except Exception as e:
        return {"ok": False, "error": str(e)}

    personas = externa["personas"]
    pagos = externa["pagos"]

    try:
        locales = [
            dict(r) for r in db.fetch_all(
                "SELECT id, ci, nombre, clave_nucleo, activo FROM militantes"
            )
        ]
        pagos_locales = [
            dict(r) for r in db.fetch_all(
                "SELECT id, militante_id, mes, anio FROM pagos"
            )
        ]
    except Exception as e:
        return {"ok": False, "error": f"No se pudo leer la base destino: {e}"}

    local_por_ci = {_normalizar_ci(m["ci"]): m for m in locales}
    local_por_nombre = defaultdict(list)
    for m in locales:
        local_por_nombre[_normalizar_nombre(m["nombre"])].append(m)
    locales_pagos = {
        _clave_pago(p["militante_id"], p["mes"], p["anio"]) for p in pagos_locales
    }
    nucleos_locales = {m["clave_nucleo"] for m in locales}

    usadas = {_normalizar_ci(m["ci"]) for m in locales}
    advertencias = []
    personas_plan = []
    for persona in personas:
        persona = dict(persona)
        persona["nucleo_app"] = resolver_nucleo(
            persona["nucleo_app"], nucleos_locales
        )
        ci_destino = persona["ci_destino"]
        existente = local_por_ci.get(_normalizar_ci(ci_destino))

        if existente:
            persona["destino_id"] = existente["id"]
            persona["accion"] = "existente"
            if existente["clave_nucleo"] != persona["nucleo_app"]:
                advertencias.append(
                    f"{persona['nombre']}: en la app está en "
                    f"{existente['clave_nucleo']!r}, no en "
                    f"{persona['nucleo_app']!r}."
                )
        else:
            base = ci_destino
            sufijo = 2
            while _normalizar_ci(ci_destino) in usadas:
                ci_destino = f"{base}-{sufijo}"
                sufijo += 1
            persona["ci_destino"] = ci_destino
            usadas.add(_normalizar_ci(ci_destino))
            persona["destino_id"] = None
            persona["accion"] = "nuevo"

            coincidencias_nombre = local_por_nombre.get(
                _normalizar_nombre(persona["nombre"]), []
            )
            if coincidencias_nombre:
                advertencias.append(
                    f"{persona['nombre']}: ya existe un militante local con "
                    f"ese nombre pero otra CI."
                )

        personas_plan.append(persona)

    mapas = {"ci": defaultdict(list), "nombre": defaultdict(list)}
    for persona in personas_plan:
        if persona["_ci"]:
            mapas["ci"][persona["_ci"]].append(persona)
        if persona["_nombre"]:
            mapas["nombre"][persona["_nombre"]].append(persona)

    pagos_plan = []
    sin_periodo = []
    sin_match = []
    for pago in pagos:
        if not pago["mes"] or pago["anio"] is None:
            sin_periodo.append(pago)
            continue

        persona, metodo = _vincular_persona(
            pago["ci"], pago["nombre"], pago["nucleo_origen"],
            personas_plan, mapas,
        )
        if not persona:
            sin_match.append(pago)
            continue

        pago = dict(pago)
        pago["persona_origen_id"] = persona["origen_id"]
        pago["persona_clave"] = (
            persona["destino_id"] if persona["destino_id"] is not None
            else f"origen:{persona['origen_id']}"
        )
        pago["militante_nombre"] = persona["nombre"]
        pago["militante_ci"] = persona["ci_destino"]
        pago["nucleo_app"] = persona["nucleo_app"]
        pago["metodo_vinculacion"] = metodo
        pago["militante_destino_id"] = persona["destino_id"]
        pago["accion"] = (
            "existente"
            if persona["destino_id"] is not None
            and _clave_pago(
                persona["destino_id"], pago["mes"], pago["anio"]
            ) in locales_pagos
            else "nuevo"
        )
        pagos_plan.append(pago)

    pagos_plan, duplicados = _deduplicar(pagos_plan)

    # Recalcular la acción tras deduplicar (el elegido puede cambiar).
    for pago in pagos_plan:
        if pago["militante_destino_id"] is not None:
            pago["accion"] = (
                "existente"
                if _clave_pago(
                    pago["militante_destino_id"], pago["mes"], pago["anio"]
                ) in locales_pagos
                else "nuevo"
            )
        else:
            pago["accion"] = "nuevo"

    nucleos = sorted({p["nucleo_app"] for p in personas_plan})
    nucleos_nuevos = [n for n in nucleos if n not in nucleos_locales]
    nuevos = [p for p in personas_plan if p["accion"] == "nuevo"]
    existentes = [p for p in personas_plan if p["accion"] == "existente"]
    inactivos = [p for p in personas_plan if p["inactivo"]]
    pagos_nuevos = [p for p in pagos_plan if p["accion"] == "nuevo"]
    pagos_existentes = [p for p in pagos_plan if p["accion"] == "existente"]
    pagos_revisar = [p for p in pagos_plan if p.get("revisar")]

    resumen = {
        "militantes_total": len(personas_plan),
        "militantes_nuevos": len(nuevos),
        "militantes_existentes": len(existentes),
        "militantes_inactivos": len(inactivos),
        "nucleos": nucleos,
        "nucleos_nuevos": nucleos_nuevos,
        "pagos_total": len(pagos_plan),
        "pagos_nuevos": len(pagos_nuevos),
        "pagos_existentes": len(pagos_existentes),
        "pagos_sin_periodo": len(sin_periodo),
        "pagos_sin_match": len(sin_match),
        "pagos_duplicados": duplicados["grupos"],
        "duplicados_identicos": duplicados["identicos"],
        "duplicados_diferentes": duplicados["diferentes"],
        "pagos_revisar": len(pagos_revisar),
        "cuota_total": sum(p["cuota"] for p in pagos_plan),
        "advertencias": advertencias,
        "ruta_externa": externa["ruta"],
    }

    return {
        "ok": True,
        "resumen": resumen,
        "militantes": personas_plan,
        "pagos": pagos_plan,
        "sin_periodo": sin_periodo,
        "sin_match": sin_match,
        "duplicados": duplicados,
    }


# ============================================================
# RESPALDO E IMPORTACIÓN
# ============================================================

def crear_respaldo() -> Path:
    """Copia consistente de la base actual en la carpeta ``backups``."""
    origen = Path(db.DB_PATH)
    if not origen.exists():
        raise FileNotFoundError(f"No existe la base de datos: {origen}")

    carpeta = origen.parent / "backups"
    carpeta.mkdir(parents=True, exist_ok=True)
    marca = timestamp_archivo()
    destino = carpeta / f"{origen.stem}_{marca}.db"
    contador = 2
    while destino.exists():
        destino = carpeta / f"{origen.stem}_{marca}_{contador}.db"
        contador += 1

    con_origen = sqlite3.connect(str(origen))
    con_destino = sqlite3.connect(str(destino))
    try:
        con_origen.backup(con_destino)
    finally:
        con_destino.close()
        con_origen.close()
    return destino


def aplicar_migracion(plan: dict, usuario: dict = None,
                      actualizar_existentes: bool = False,
                      ip_cliente: str = None) -> dict:
    """
    Aplica un plan de :func:`analizar_migracion` en una sola transacción.

    Crea un respaldo antes de escribir. Por defecto omite los pagos que ya
    existen; con ``actualizar_existentes`` los actualiza.
    """
    if not plan or not plan.get("ok"):
        return {"ok": False, "error": "No hay un plan de migración válido."}

    try:
        respaldo = crear_respaldo()
    except Exception as e:
        return {"ok": False, "error": f"No se pudo crear el respaldo: {e}"}

    usuario_id = usuario.get("id") if usuario else None
    username = usuario.get("username") if usuario else None
    resultado = {
        "ok": True,
        "militantes_creados": 0,
        "militantes_existentes": 0,
        "pagos_creados": 0,
        "pagos_actualizados": 0,
        "pagos_omitidos": 0,
        "respaldo": str(respaldo),
        "errores": [],
    }

    try:
        with db.get_connection() as conn:
            mapa_ids = {}
            for persona in plan.get("militantes", []):
                origen_id = persona["origen_id"]
                if persona["accion"] == "existente":
                    mapa_ids[origen_id] = persona["destino_id"]
                    resultado["militantes_existentes"] += 1
                    continue

                cur = conn.execute(
                    """INSERT INTO militantes
                       (ci, nombre, clave_nucleo, activo, estado_id)
                       VALUES (?, ?, ?, ?,
                               (SELECT id FROM estados_militantes
                                 WHERE nombre = ?))""",
                    (
                        persona["ci_destino"],
                        persona["nombre"],
                        persona["nucleo_app"],
                        persona["activo"],
                        "Activo" if persona["activo"] else "Desactivado",
                    ),
                )
                mapa_ids[origen_id] = cur.lastrowid
                resultado["militantes_creados"] += 1

            for pago in plan.get("pagos", []):
                militante_id = mapa_ids.get(pago["persona_origen_id"])
                if militante_id is None:
                    resultado["errores"].append(
                        (pago.get("militante_nombre"),
                         "No se pudo resolver el militante.")
                    )
                    continue

                if pago["accion"] == "existente" and not actualizar_existentes:
                    resultado["pagos_omitidos"] += 1
                    continue

                requiere_revision = 1 if pago.get("revisar") else 0
                if pago["pagado"] == "SI" and not pago["forma_pago"]:
                    requiere_revision = 1

                valores = (
                    militante_id,
                    pago["salario_1ra"],
                    pago["desc_1ra"],
                    pago["salario_2da"],
                    pago["desc_2da"],
                    pago["pagado"],
                    pago["forma_pago"],
                    pago["codigo_pago"] or None,
                    pago["mes"],
                    pago["anio"],
                )

                if pago["accion"] == "existente":
                    existente = conn.execute(
                        """SELECT id FROM pagos
                           WHERE militante_id = ? AND mes = ? AND anio = ?""",
                        (militante_id, pago["mes"], pago["anio"]),
                    ).fetchone()
                    if existente:
                        conn.execute(
                            """UPDATE pagos
                               SET salario_1ra = ?, desc_1ra = ?,
                                   salario_2da = ?, desc_2da = ?,
                                   pagado = ?, forma_pago = ?, codigo_pago = ?,
                                   fecha_modificacion = ?, modificado_por = ?,
                                   requiere_revision = ?
                               WHERE id = ?""",
                            (
                                pago["salario_1ra"], pago["desc_1ra"],
                                pago["salario_2da"], pago["desc_2da"],
                                pago["pagado"], pago["forma_pago"],
                                pago["codigo_pago"] or None,
                                ahora_str(), usuario_id, requiere_revision,
                                existente["id"],
                            ),
                        )
                        resultado["pagos_actualizados"] += 1
                    else:
                        resultado["errores"].append(
                            (pago.get("militante_nombre"),
                             "El pago existente ya no está disponible.")
                        )
                    continue

                conn.execute(
                    """INSERT INTO pagos
                       (uuid, militante_id, salario_1ra, desc_1ra,
                        salario_2da, desc_2da, pagado, forma_pago,
                        codigo_pago, mes, anio, registrado_por,
                        requiere_revision, sincronizado)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                    (
                        nuevo_uuid(), *valores,
                        usuario_id, requiere_revision,
                    ),
                )
                resultado["pagos_creados"] += 1

            conn.execute(
                """INSERT INTO auditoria
                   (usuario_id, username, accion, tabla_afectada,
                    datos_nuevos, ip_cliente)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    usuario_id, username, "IMPORT", "migracion",
                    a_json({
                        "ruta_externa": plan.get("ruta_externa"),
                        "resumen": plan.get("resumen"),
                        "resultado": resultado,
                    }),
                    ip_cliente,
                ),
            )
    except Exception as e:
        return {
            "ok": False,
            "error": f"Error al importar: {e}",
            "respaldo": str(respaldo),
        }

    return resultado


# ============================================================
# EXPORTACIÓN CSV
# ============================================================

def _escribir_csv(ruta: Path, encabezados: list[str], filas: list[dict]):
    with ruta.open("w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.DictWriter(
            archivo, fieldnames=encabezados, extrasaction="ignore"
        )
        escritor.writeheader()
        escritor.writerows(filas)


def exportar_csv(carpeta_base, filtros: dict | None = None) -> dict:
    """
    Exporta núcleos, militantes y pagos a tres CSV compatibles con Excel.

    ``filtros`` admite ``nucleo`` y ``anio``; el valor ``"Todos"`` o vacío
    desactiva el filtro.
    """
    filtros = dict(filtros or {})
    nucleo = filtros.get("nucleo")
    anio = filtros.get("anio")
    if nucleo in (None, "", "Todos"):
        nucleo = None
    if anio in (None, "", "Todos"):
        anio = None

    carpeta = Path(carpeta_base) / f"exportacion_{timestamp_archivo()}"
    carpeta.mkdir(parents=True, exist_ok=True)

    where = []
    params = []
    if nucleo:
        where.append("m.clave_nucleo = ?")
        params.append(nucleo)
    if anio is not None:
        where.append("p.anio = ?")
        params.append(int(anio))
    filtro_sql = (" WHERE " + " AND ".join(where)) if where else ""

    consulta_militantes = (
        "SELECT m.ci, m.nombre, m.clave_nucleo, m.activo, "
        "COALESCE(e.nombre, CASE WHEN m.activo = 1 "
        "THEN 'Activo' ELSE 'Desactivado' END) AS estado_nombre "
        "FROM militantes m "
        "LEFT JOIN estados_militantes e ON e.id = m.estado_id"
        + (" WHERE m.clave_nucleo = ?" if nucleo else "")
        + " ORDER BY m.clave_nucleo, m.nombre"
    )
    militantes = [
        dict(r) for r in db.fetch_all(
            consulta_militantes, (nucleo,) if nucleo else ()
        )
    ]

    consulta_pagos = (
        "SELECT p.mes, p.anio, p.salario_1ra, p.desc_1ra, "
        "p.salario_2da, p.desc_2da, p.pagado, p.forma_pago, "
        "p.codigo_pago, p.causa_no_cotiza, p.meses_atrasados, "
        "p.importe_atraso, p.importe_diferencia, p.importe_devolucion, "
        "p.importe_donacion, p.importe_adelanto, "
        "m.ci, m.nombre, m.clave_nucleo "
        "FROM pagos p JOIN militantes m ON m.id = p.militante_id"
        + filtro_sql
        + " ORDER BY m.clave_nucleo, m.nombre, p.anio, p.mes"
    )
    pagos = [dict(r) for r in db.fetch_all(consulta_pagos, tuple(params))]
    pagos.sort(
        key=lambda p: (
            p["clave_nucleo"], p["nombre"], p["anio"],
            MESES.index(p["mes"]) if p["mes"] in MESES else 99,
        )
    )

    consulta_nucleos = (
        "SELECT m.clave_nucleo, "
        "COUNT(*) AS militantes, "
        "SUM(CASE WHEN m.activo = 1 THEN 1 ELSE 0 END) AS activos "
        "FROM militantes m"
        + (" WHERE m.clave_nucleo = ?" if nucleo else "")
        + " GROUP BY m.clave_nucleo ORDER BY m.clave_nucleo"
    )
    nucleos = [
        dict(r) for r in db.fetch_all(
            consulta_nucleos, (nucleo,) if nucleo else ()
        )
    ]

    conteo_pagos = Counter(p["clave_nucleo"] for p in pagos)
    for fila in nucleos:
        fila["pagos"] = conteo_pagos.get(fila["clave_nucleo"], 0)
        fila["activos"] = fila["activos"] or 0

    from core.business_logic import calcular_cuota_redondeada
    filas_pagos = []
    for p in pagos:
        neto = (
            (p["salario_1ra"] or 0) + (p["salario_2da"] or 0)
            - (p["desc_1ra"] or 0) - (p["desc_2da"] or 0)
        )
        filas_pagos.append({
            "Nucleo": p["clave_nucleo"],
            "CI": p["ci"],
            "Nombre": p["nombre"],
            "Mes": p["mes"],
            "Anio": p["anio"],
            "Salario_1ra": f"{p['salario_1ra'] or 0:.2f}",
            "Desc_1ra": f"{p['desc_1ra'] or 0:.2f}",
            "Salario_2da": f"{p['salario_2da'] or 0:.2f}",
            "Desc_2da": f"{p['desc_2da'] or 0:.2f}",
            "Neto": f"{neto:.2f}",
            "Cuota": f"{calcular_cuota_redondeada(max(neto, 0)):.2f}",
            "Pagado": "Sí" if p["pagado"] == "SI" else "No",
            "Forma_Pago": p["forma_pago"] or "",
            "Codigo_Pago": p["codigo_pago"] or "",
            "Causa_No_Cotiza": p["causa_no_cotiza"] or "",
            "Meses_Atrasados": p["meses_atrasados"] or "",
            "Atraso": f"{p['importe_atraso'] or 0:.2f}",
            "Diferencia": f"{p['importe_diferencia'] or 0:.2f}",
            "Devolucion": f"{p['importe_devolucion'] or 0:.2f}",
            "Donacion": f"{p['importe_donacion'] or 0:.2f}",
            "Adelanto": f"{p['importe_adelanto'] or 0:.2f}",
        })

    archivos = []
    ruta_nucleos = carpeta / "nucleos.csv"
    _escribir_csv(
        ruta_nucleos,
        ["Nucleo", "Militantes", "Activos", "Pagos"],
        [
            {
                "Nucleo": n["clave_nucleo"],
                "Militantes": n["militantes"],
                "Activos": n["activos"],
                "Pagos": n["pagos"],
            }
            for n in nucleos
        ],
    )
    archivos.append(ruta_nucleos)

    ruta_militantes = carpeta / "militantes.csv"
    _escribir_csv(
        ruta_militantes,
        ["CI", "Nombre", "Nucleo", "Estado", "Activo"],
        [
            {
                "CI": m["ci"],
                "Nombre": m["nombre"],
                "Nucleo": m["clave_nucleo"],
                "Estado": m["estado_nombre"],
                "Activo": "Sí" if m["activo"] else "No",
            }
            for m in militantes
        ],
    )
    archivos.append(ruta_militantes)

    ruta_pagos = carpeta / "pagos.csv"
    _escribir_csv(
        ruta_pagos,
        [
            "Nucleo", "CI", "Nombre", "Mes", "Anio",
            "Salario_1ra", "Desc_1ra", "Salario_2da", "Desc_2da",
            "Neto", "Cuota", "Pagado", "Forma_Pago", "Codigo_Pago",
            "Causa_No_Cotiza", "Meses_Atrasados", "Atraso", "Diferencia",
            "Devolucion", "Donacion", "Adelanto",
        ],
        filas_pagos,
    )
    archivos.append(ruta_pagos)

    return {
        "ok": True,
        "carpeta": str(carpeta),
        "archivos": [str(a) for a in archivos],
        "militantes": len(militantes),
        "pagos": len(filas_pagos),
        "nucleos": len(nucleos),
    }
