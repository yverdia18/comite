"""
inspeccionar_db_externa.py
Inspecciona una base de datos SQLite externa en modo solo lectura y muestra
su estructura, datos de militantes/núcleos/pagos y un resumen para migración.

Uso:
    python Scripts/inspeccionar_db_externa.py "C:\\ruta\\base.db"
    python Scripts/inspeccionar_db_externa.py "C:\\ruta\\base.db" --muestras 5
    python Scripts/inspeccionar_db_externa.py "C:\\ruta\\base.db" --salida reporte.txt

Si no se indica la ruta, el script la pide por consola.
No modifica la base de datos: la abre con mode=ro y query_only=ON.
"""
import argparse
import difflib
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


TABLAS_APP = {
    "usuarios": [
        "id", "username", "nombre_completo", "password_hash", "rol",
        "activo", "email_corporativo", "creado_en", "ultimo_login",
        "nucleo_dirige",
    ],
    "militantes": ["id", "ci", "nombre", "clave_nucleo", "activo", "creado_en"],
    "pagos": [
        "id", "uuid", "militante_id", "salario_1ra", "desc_1ra",
        "salario_2da", "desc_2da", "pagado", "forma_pago", "codigo_pago",
        "mes", "anio", "fecha_registro", "fecha_modificacion",
        "registrado_por", "modificado_por", "requiere_revision",
        "sincronizado",
    ],
    "auditoria": [
        "id", "usuario_id", "username", "accion", "tabla_afectada",
        "registro_id", "registro_uuid", "datos_anteriores", "datos_nuevos",
        "ip_cliente", "fecha_hora",
    ],
    "configuracion": ["clave", "valor"],
}

CAMPOS_SECRETOS = {
    "password", "password_hash", "pwd", "hash", "contrasena", "contraseña",
}


# ============================================================
# UTILIDADES
# ============================================================

def _ident(nombre: str) -> str:
    """Escapa un identificador SQLite entre comillas dobles."""
    return '"' + str(nombre).replace('"', '""') + '"'


def _normalizar(nombre: str) -> str:
    texto = str(nombre or "").strip().lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"),
                 ("ú", "u"), ("ñ", "n"), ("ü", "u")):
        texto = texto.replace(a, b)
    return texto


def _normalizar_nombre(nombre: str) -> str:
    """Normaliza un nombre para comparaciones tolerantes a tildes y signos."""
    texto = _normalizar(nombre)
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def _tokens_nombre(nombre: str) -> frozenset:
    vacias = {"de", "del", "la", "las", "los", "y", "da", "das", "do", "dos"}
    return frozenset(
        t for t in _normalizar_nombre(nombre).split() if t not in vacias
    )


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


def _mes_normalizado(valor) -> str | None:
    if valor is None:
        return None
    return MESES_NORMALIZADOS.get(_normalizar_nombre(valor), str(valor).strip())


def _ci_normalizada(valor) -> str:
    return re.sub(r"\s+", "", str(valor or "")).strip().upper()


def _es_secreto(columna: str) -> bool:
    normal = _normalizar(columna)
    if normal in CAMPOS_SECRETOS:
        return True
    return "password" in normal or "passwd" in normal or normal.endswith("_hash")


def _texto_corto(valor, limite: int = 90) -> str:
    if valor is None:
        return "NULL"
    if isinstance(valor, bytes):
        return f"<BLOB {len(valor)} bytes>"
    texto = str(valor).replace("\r", " ").replace("\n", " ").strip()
    if len(texto) > limite:
        texto = texto[:limite - 3] + "..."
    return texto


def _conectar(ruta: Path) -> sqlite3.Connection:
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
    """Busca una columna por nombre normalizado."""
    normalizadas = {_normalizar(c["name"]): c["name"] for c in columnas}
    for candidato in candidatos:
        if _normalizar(candidato) in normalizadas:
            return normalizadas[_normalizar(candidato)]
    return None


def _tabla_existe(con, nombre: str) -> bool:
    fila = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (nombre,)
    ).fetchone()
    return fila is not None


# ============================================================
# REPORTE
# ============================================================

class Reporte:
    def __init__(self, guardar_en: str | None = None):
        self.lineas = []
        self.guardar_en = guardar_en

    def out(self, texto: str = ""):
        print(texto)
        self.lineas.append(str(texto))

    def guardar(self):
        if self.guardar_en:
            ruta = Path(self.guardar_en)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text("\n".join(self.lineas) + "\n", encoding="utf-8")
            print(f"\nReporte guardado en: {ruta.resolve()}")


def _encabezado(rep: Reporte, ruta: Path, con):
    rep.out("=" * 78)
    rep.out(" INSPECCION DE BASE DE DATOS SQLITE EXTERNA")
    rep.out("=" * 78)
    rep.out(f"Archivo:    {ruta}")
    rep.out(f"Tamano:     {ruta.stat().st_size:,} bytes")
    rep.out(f"Modificado: {datetime.fromtimestamp(ruta.stat().st_mtime):%Y-%m-%d %H:%M:%S}")

    try:
        rep.out(f"Encoding:   {con.execute('PRAGMA encoding').fetchone()[0]}")
    except Exception:
        pass
    try:
        integridad = con.execute("PRAGMA integrity_check").fetchone()[0]
        rep.out(f"Integridad: {integridad}")
    except Exception as e:
        rep.out(f"Integridad: no se pudo verificar ({e})")

    try:
        problemas_fk = con.execute("PRAGMA foreign_key_check").fetchall()
        rep.out(f"Claves foraneas: {len(problemas_fk)} problema(s)")
    except Exception:
        rep.out("Claves foraneas: no verificables")

    tablas = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    vistas = con.execute(
        "SELECT name FROM sqlite_master WHERE type='view' ORDER BY name"
    ).fetchall()
    rep.out(f"Tablas: {len(tablas)} | Vistas: {len(vistas)}")
    rep.out()

    return [t["name"] for t in tablas], [v["name"] for v in vistas]


def _detalle_tabla(rep: Reporte, con, tabla: str, muestras: int):
    rep.out("-" * 78)
    try:
        total = con.execute(f"SELECT COUNT(*) FROM {_ident(tabla)}").fetchone()[0]
    except Exception as e:
        rep.out(f"TABLA: {tabla}  (no se pudo contar: {e})")
        return

    columnas = _columnas(con, tabla)
    rep.out(f"TABLA: {tabla}  ({total:,} fila(s), {len(columnas)} columna(s))")

    rep.out("  Columnas:")
    for c in columnas:
        partes = [c["type"] or "SIN TIPO"]
        if c["pk"]:
            partes.append("PK")
        if c["notnull"]:
            partes.append("NOT NULL")
        if c["dflt_value"] is not None:
            partes.append(f"DEFAULT {c['dflt_value']}")
        rep.out(f"    - {c['name']}: {' '.join(partes)}")

    try:
        indices = con.execute(
            "SELECT name, \"unique\", origin FROM pragma_index_list(?)",
            (tabla,),
        ).fetchall()
        if indices:
            rep.out("  Indices:")
            for idx in indices:
                cols = con.execute(
                    "SELECT name FROM pragma_index_info(?) ORDER BY seqno",
                    (idx["name"],),
                ).fetchall()
                nombres = ", ".join(c["name"] for c in cols)
                unico = " UNIQUE" if idx["unique"] else ""
                rep.out(f"    - {idx['name']}{unico}: ({nombres})")
    except Exception:
        pass

    try:
        fks = con.execute(
            "SELECT * FROM pragma_foreign_key_list(?)", (tabla,)
        ).fetchall()
        if fks:
            rep.out("  Claves foraneas:")
            for fk in fks:
                rep.out(
                    f"    - {fk['from']} -> {fk['table']}.{fk['to']} "
                    f"(ON DELETE {fk['on_delete']})"
                )
    except Exception:
        pass

    if muestras <= 0 or total == 0:
        rep.out()
        return

    rep.out(f"  Muestra ({min(muestras, total)} fila(s)):")
    try:
        filas = con.execute(
            f"SELECT * FROM {_ident(tabla)} LIMIT ?", (muestras,)
        ).fetchall()
        for fila in filas:
            pares = []
            for col in columnas:
                nombre = col["name"]
                valor = fila[nombre] if nombre in fila.keys() else None
                if _es_secreto(nombre):
                    valor = "***"
                else:
                    valor = _texto_corto(valor)
                pares.append(f"{nombre}={valor}")
            rep.out("    " + " | ".join(pares))
    except Exception as e:
        rep.out(f"    (error leyendo muestra: {e})")
    rep.out()


def _analisis_militantes(rep: Reporte, con, tablas: list[str]):
    if "militantes" not in tablas:
        rep.out("No se encontro una tabla llamada 'militantes'.")
        rep.out("Se intentara detectar militantes dentro de otras tablas.")
        rep.out()
        return

    rep.out("=" * 78)
    rep.out(" ANALISIS DE MILITANTES")
    rep.out("=" * 78)

    columnas = _columnas(con, "militantes")
    col_ci = _nombre_columna(columnas, ["ci", "carnet", "identidad"])
    col_nombre = _nombre_columna(columnas, ["nombre", "militante", "nombre_completo"])
    col_nucleo = _nombre_columna(
        columnas, ["nucleo", "clave_nucleo", "nucleo_dirige"]
    )
    col_activo = _nombre_columna(columnas, ["activo", "estado"])

    rep.out(f"Columnas detectadas: CI={col_ci}, Nombre={col_nombre}, "
            f"Nucleo={col_nucleo}, Activo={col_activo}")
    rep.out(f"Columnas presentes: {', '.join(c['name'] for c in columnas)}")
    rep.out()

    total = con.execute("SELECT COUNT(*) FROM militantes").fetchone()[0]
    rep.out(f"Total de filas: {total:,}")

    if col_nucleo:
        rep.out("Militantes por nucleo:")
        filas = con.execute(
            f"SELECT {_ident(col_nucleo)} AS nucleo, COUNT(*) AS n "
            f"FROM militantes GROUP BY {_ident(col_nucleo)} "
            f"ORDER BY {_ident(col_nucleo)}"
        ).fetchall()
        for f in filas:
            rep.out(f"  - {f['nucleo']!r}: {f['n']:,}")
        rep.out(f"  Nucleos distintos: {len(filas)}")
        rep.out()

    if col_ci:
        vacios = con.execute(
            f"SELECT COUNT(*) FROM militantes "
            f"WHERE {_ident(col_ci)} IS NULL OR TRIM({_ident(col_ci)}) = ''"
        ).fetchone()[0]
        rep.out(f"CI vacias o nulas: {vacios:,}")

        duplicadas = con.execute(
            f"SELECT {_ident(col_ci)} AS ci, COUNT(*) AS n "
            f"FROM militantes GROUP BY {_ident(col_ci)} "
            f"HAVING COUNT(*) > 1 ORDER BY n DESC LIMIT 20"
        ).fetchall()
        rep.out(f"CI duplicadas: {len(duplicadas)} grupo(s)")
        for d in duplicadas:
            rep.out(f"  - {d['ci']!r}: {d['n']} fila(s)")

        campos = [col_ci]
        if col_nombre:
            campos.append(col_nombre)
        if col_nucleo:
            campos.append(col_nucleo)
        filas = con.execute(
            "SELECT " + ", ".join(_ident(c) for c in campos) + " FROM militantes"
        ).fetchall()

        no_numericas = []
        cortas = []
        for fila in filas:
            ci = str(fila[col_ci] or "").strip()
            if not ci.isdigit():
                no_numericas.append(fila)
            elif len(ci) <= 3:
                cortas.append(fila)

        rep.out(f"CI no numericas (posibles estados): {len(no_numericas):,}")
        agrupadas = Counter(str(f[col_ci] or "").strip() for f in no_numericas)
        for valor, n in agrupadas.most_common(15):
            rep.out(f"  - {valor!r}: {n} fila(s)")
        if no_numericas:
            rep.out("    Detalle:")
            for f in no_numericas[:20]:
                nombre = f[col_nombre] if col_nombre else ""
                nucleo = f[col_nucleo] if col_nucleo else ""
                rep.out(f"      {f[col_ci]!r} | {nombre!r} | {nucleo!r}")

        rep.out(f"CI numericas de 3 digitos o menos (posibles codigos): "
                f"{len(cortas):,}")
        rep.out(
            "  El destino exige CI UNIQUE y no vacia: las CI de estado deben "
            "importarse como inactivas con una CI sintetica unica."
        )
        rep.out()

        if col_nombre:
            por_nombre = defaultdict(list)
            for f in filas:
                por_nombre[_normalizar_nombre(f[col_nombre])].append(f)
            repetidos = {
                nombre: fs for nombre, fs in por_nombre.items()
                if len(fs) > 1
            }
            rep.out(f"Nombres repetidos (normalizados): {len(repetidos)} grupo(s)")
            for nombre, fs in repetidos.items():
                detalle = ", ".join(
                    f"{f[col_ci]!r}/{f[col_nucleo]!r}" if col_nucleo
                    else f"{f[col_ci]!r}"
                    for f in fs
                )
                rep.out(f"  - {nombre!r}: {detalle}")
            rep.out()

    if col_activo:
        rep.out("Valores de activo/estado:")
        for f in con.execute(
            f"SELECT {_ident(col_activo)} AS valor, COUNT(*) AS n "
            f"FROM militantes GROUP BY {_ident(col_activo)}"
        ):
            rep.out(f"  - {f['valor']!r}: {f['n']:,}")
        rep.out()
    else:
        rep.out("La tabla no tiene columna 'activo': al importar se asumira activo=1.")
        rep.out()


def _posible_tabla_pagos(columnas: list[dict]) -> bool:
    nombres = {_normalizar(c["name"]) for c in columnas}
    tiene_ci = bool(nombres & {"ci", "carnet", "identidad"})
    tiene_periodo = bool(nombres & {"mes", "ano", "anio", "year"}) and bool(
        nombres & {"ano", "anio", "year"}
    )
    tiene_pago = bool(nombres & {"pagado", "cuota", "salario_1ra", "sal_1ra",
                                 "metodo_pago"})
    return tiene_ci and (tiene_periodo or tiene_pago)


def _analisis_pagos(rep: Reporte, con, tablas: list[str],
                    col_ci_militantes: str | None):
    candidatas = []
    for tabla in tablas:
        columnas = _columnas(con, tabla)
        if _posible_tabla_pagos(columnas):
            candidatas.append((tabla, columnas))

    rep.out("=" * 78)
    rep.out(" ANALISIS DE TABLAS DE PAGOS / COTIZACIONES")
    rep.out("=" * 78)
    if not candidatas:
        rep.out("No se detectaron tablas con estructura de pagos.")
        rep.out()
        return

    rep.out(f"Tablas candidatas detectadas: {len(candidatas)}")
    for tabla, _ in candidatas:
        rep.out(f"  - {tabla}")
    rep.out()

    total_general = 0
    for tabla, columnas in candidatas:
        rep.out("-" * 78)
        total = con.execute(f"SELECT COUNT(*) FROM {_ident(tabla)}").fetchone()[0]
        total_general += total
        rep.out(f"TABLA: {tabla}  ({total:,} fila(s))")

        col_ci = _nombre_columna(columnas, ["ci", "carnet", "identidad"])
        col_mes = _nombre_columna(columnas, ["mes", "month"])
        col_anio = _nombre_columna(columnas, ["año", "ano", "anio", "year"])
        col_pagado = _nombre_columna(columnas, ["pagado", "estado"])
        col_metodo = _nombre_columna(columnas, ["metodo_pago", "forma_pago", "metodo"])
        col_codigo = _nombre_columna(
            columnas, ["cod_transferencia", "codigo_pago", "codigo"]
        )

        mapeo = []
        for origen, destino in (
            (col_ci, "CI (join con militantes)"),
            (col_mes, "pagos.mes"),
            (col_anio, "pagos.anio"),
            (_nombre_columna(columnas, ["sal_1ra", "salario_1ra"]), "pagos.salario_1ra"),
            (_nombre_columna(columnas, ["desc_1ra"]), "pagos.desc_1ra"),
            (_nombre_columna(columnas, ["sal_2da", "salario_2da"]), "pagos.salario_2da"),
            (_nombre_columna(columnas, ["desc_2da"]), "pagos.desc_2da"),
            (col_pagado, "pagos.pagado"),
            (col_metodo, "pagos.forma_pago"),
            (col_codigo, "pagos.codigo_pago"),
        ):
            if origen:
                mapeo.append(f"{origen} -> {destino}")
        if mapeo:
            rep.out("  Mapeo sugerido:")
            for linea in mapeo:
                rep.out(f"    - {linea}")

        if col_mes:
            rep.out("  Valores de mes:")
            filas = con.execute(
                f"SELECT {_ident(col_mes)} AS valor, COUNT(*) AS n "
                f"FROM {_ident(tabla)} GROUP BY {_ident(col_mes)} "
                f"ORDER BY n DESC LIMIT 15"
            ).fetchall()
            for f in filas:
                rep.out(f"    - {f['valor']!r}: {f['n']:,}")
            vacios_mes = con.execute(
                f"SELECT COUNT(*) FROM {_ident(tabla)} "
                f"WHERE {_ident(col_mes)} IS NULL OR TRIM({_ident(col_mes)}) = ''"
            ).fetchone()[0]
            rep.out(f"    Mes vacio/NULL: {vacios_mes:,}")

        if col_anio:
            rep.out("  Valores de año:")
            filas = con.execute(
                f"SELECT {_ident(col_anio)} AS valor, COUNT(*) AS n "
                f"FROM {_ident(tabla)} GROUP BY {_ident(col_anio)} "
                f"ORDER BY {_ident(col_anio)}"
            ).fetchall()
            for f in filas:
                rep.out(f"    - {f['valor']!r}: {f['n']:,}")
            vacios_anio = con.execute(
                f"SELECT COUNT(*) FROM {_ident(tabla)} "
                f"WHERE {_ident(col_anio)} IS NULL OR {_ident(col_anio)} = 0"
            ).fetchone()[0]
            rep.out(f"    Año vacio/NULL/0: {vacios_anio:,}")

        if col_pagado:
            rep.out("  Valores de pagado:")
            for f in con.execute(
                f"SELECT {_ident(col_pagado)} AS valor, COUNT(*) AS n "
                f"FROM {_ident(tabla)} GROUP BY {_ident(col_pagado)} "
                f"ORDER BY n DESC"
            ):
                rep.out(f"    - {f['valor']!r}: {f['n']:,}")

        if col_metodo:
            rep.out("  Valores de metodo/forma de pago:")
            for f in con.execute(
                f"SELECT {_ident(col_metodo)} AS valor, COUNT(*) AS n "
                f"FROM {_ident(tabla)} GROUP BY {_ident(col_metodo)} "
                f"ORDER BY n DESC"
            ):
                rep.out(f"    - {f['valor']!r}: {f['n']:,}")

        if col_ci and col_mes and col_anio:
            duplicadas = con.execute(
                f"SELECT {_ident(col_ci)} AS ci, {_ident(col_mes)} AS mes, "
                f"{_ident(col_anio)} AS anio, COUNT(*) AS n "
                f"FROM {_ident(tabla)} "
                f"GROUP BY {_ident(col_ci)}, {_ident(col_mes)}, {_ident(col_anio)} "
                f"HAVING COUNT(*) > 1 ORDER BY n DESC LIMIT 15"
            ).fetchall()
            rep.out(f"  Claves repetidas (CI+mes+año): {len(duplicadas)} grupo(s)")
            for d in duplicadas:
                rep.out(f"    - {d['ci']!r} / {d['mes']!r} / {d['anio']!r}: "
                        f"{d['n']} fila(s)")

        if col_ci and col_ci_militantes and "militantes" in tablas:
            sin_match = con.execute(
                f"SELECT COUNT(DISTINCT p.{_ident(col_ci)}) "
                f"FROM {_ident(tabla)} p "
                f"LEFT JOIN militantes m ON TRIM(p.{_ident(col_ci)}) = TRIM(m.{_ident(col_ci_militantes)}) "
                f"WHERE m.{_ident(col_ci_militantes)} IS NULL"
            ).fetchone()[0]
            rep.out(f"  CI de pagos sin coincidencia en militantes: {sin_match:,}")
            if sin_match:
                ejemplos = con.execute(
                    f"SELECT DISTINCT p.{_ident(col_ci)} AS ci "
                    f"FROM {_ident(tabla)} p "
                    f"LEFT JOIN militantes m ON TRIM(p.{_ident(col_ci)}) = TRIM(m.{_ident(col_ci_militantes)}) "
                    f"WHERE m.{_ident(col_ci_militantes)} IS NULL LIMIT 12"
                ).fetchall()
                rep.out("    Ejemplos: " + ", ".join(repr(e["ci"]) for e in ejemplos))
        rep.out()

    rep.out(f"Total de filas en tablas candidatas: {total_general:,}")
    rep.out()


def _cargar_militantes(con, tablas: list[str]) -> list[dict]:
    if "militantes" not in tablas:
        return []
    columnas = _columnas(con, "militantes")
    col_ci = _nombre_columna(columnas, ["ci", "carnet", "identidad"])
    col_nombre = _nombre_columna(
        columnas, ["nombre", "militante", "nombre_completo"]
    )
    col_nucleo = _nombre_columna(
        columnas, ["nucleo", "clave_nucleo", "nucleo_dirige"]
    )
    if not col_ci or not col_nombre:
        return []

    campos = [col_ci, col_nombre]
    if col_nucleo:
        campos.append(col_nucleo)
    filas = con.execute(
        "SELECT " + ", ".join(_ident(c) for c in campos) + " FROM militantes"
    ).fetchall()

    resultado = []
    for i, fila in enumerate(filas, start=1):
        nombre = fila[col_nombre]
        resultado.append({
            "id": i,
            "ci": fila[col_ci],
            "nombre": nombre,
            "nucleo": fila[col_nucleo] if col_nucleo else None,
            "_ci": _ci_normalizada(fila[col_ci]),
            "_nombre": _normalizar_nombre(nombre),
            "_tokens": _tokens_nombre(nombre),
        })
    return resultado


def _vincular_pago(ci, nombre, tabla, militantes, mapas):
    """Vincula una fila de pago con un militante por CI, nombre o alias."""
    ci_n = _ci_normalizada(ci)
    candidatos = mapas["ci"].get(ci_n, []) if ci_n else []
    if len(candidatos) == 1:
        return candidatos[0], "CI"

    nombre_n = _normalizar_nombre(nombre)
    candidatos = mapas["nombre"].get(nombre_n, []) if nombre_n else []
    if len(candidatos) == 1:
        return candidatos[0], "NOMBRE"
    mismo_nucleo = [m for m in candidatos if m["nucleo"] == tabla]
    if len(mismo_nucleo) == 1:
        return mismo_nucleo[0], "NOMBRE_NUCLEO"

    tokens = _tokens_nombre(nombre)
    if tokens:
        candidatos = [
            m for m in militantes
            if tokens <= m["_tokens"] or m["_tokens"] <= tokens
        ]
        mismo_nucleo = [m for m in candidatos if m["nucleo"] == tabla]
        if len(mismo_nucleo) == 1:
            return mismo_nucleo[0], "ALIAS_NUCLEO"
        if len(candidatos) == 1:
            return candidatos[0], "ALIAS"

    mejores = []
    for m in militantes:
        ratio = difflib.SequenceMatcher(
            None, nombre_n, m["_nombre"]
        ).ratio()
        if ratio >= 0.88:
            mejores.append((ratio, m))
    mejores.sort(key=lambda par: -par[0])
    if mejores:
        if len(mejores) == 1 or mejores[0][0] - mejores[1][0] >= 0.05:
            return mejores[0][1], f"SIMILAR_{mejores[0][0]:.2f}"

    return None, "SIN_MATCH"


def _analisis_vinculacion(rep: Reporte, con, tablas: list[str]) -> dict:
    """Simula la vinculacion de pagos con militantes y detecta duplicados."""
    rep.out("=" * 78)
    rep.out(" SIMULACION DE VINCULACION PARA LA MIGRACION")
    rep.out("=" * 78)

    militantes = _cargar_militantes(con, tablas)
    if not militantes:
        rep.out("No hay datos suficientes para simular la vinculacion.")
        rep.out()
        return {}

    mapas = {"ci": defaultdict(list), "nombre": defaultdict(list)}
    for m in militantes:
        if m["_ci"]:
            mapas["ci"][m["_ci"]].append(m)
        if m["_nombre"]:
            mapas["nombre"][m["_nombre"]].append(m)

    metodos = Counter()
    meses = Counter()
    sin_periodo = []
    sin_match = []
    claves = defaultdict(list)
    total = 0
    con_periodo = 0

    for tabla in tablas:
        columnas = _columnas(con, tabla)
        if not _posible_tabla_pagos(columnas):
            continue
        col_ci = _nombre_columna(columnas, ["ci", "carnet", "identidad"])
        col_nombre = _nombre_columna(
            columnas, ["militante", "nombre", "nombre_completo"]
        )
        col_mes = _nombre_columna(columnas, ["mes", "month"])
        col_anio = _nombre_columna(columnas, ["año", "ano", "anio", "year"])
        if not col_mes or not col_anio or not col_nombre:
            continue

        campos = [c["name"] for c in columnas]
        sql = "SELECT " + ", ".join(_ident(c) for c in campos) + \
              f" FROM {_ident(tabla)}"
        filas = con.execute(sql).fetchall()

        for fila in filas:
            total += 1
            datos = dict(fila)
            mes = datos.get(col_mes)
            anio = datos.get(col_anio)
            if mes is None or anio is None:
                sin_periodo.append({
                    "tabla": tabla,
                    "id": datos.get("id"),
                    "ci": datos.get(col_ci) if col_ci else None,
                    "nombre": datos.get(col_nombre),
                    "mes": mes,
                    "anio": anio,
                })
                continue

            con_periodo += 1
            mes_n = _mes_normalizado(mes)
            meses[(mes, mes_n)] += 1
            militante, metodo = _vincular_pago(
                datos.get(col_ci) if col_ci else None,
                datos.get(col_nombre),
                tabla,
                militantes,
                mapas,
            )
            if not militante:
                sin_match.append({
                    "tabla": tabla,
                    "id": datos.get("id"),
                    "ci": datos.get(col_ci) if col_ci else None,
                    "nombre": datos.get(col_nombre),
                    "mes": mes_n,
                    "anio": anio,
                    "metodo": metodo,
                })
                metodos["SIN_MATCH"] += 1
                continue

            metodos[metodo] += 1
            claves[(militante["id"], mes_n, int(anio))].append({
                "tabla": tabla,
                "id": datos.get("id"),
                "datos": datos,
            })

    duplicados = {k: v for k, v in claves.items() if len(v) > 1}
    duplicados_identicos = 0
    duplicados_distintos = []
    for clave, grupo in duplicados.items():
        base = grupo[0]["datos"]
        distinto = False
        for item in grupo[1:]:
            for campo, valor in item["datos"].items():
                if campo in ("id", "CI", "Militante", "Mes", "Año",
                             "mes", "anio", "nombre"):
                    continue
                if base.get(campo) != valor:
                    distinto = True
                    break
            if distinto:
                break
        if distinto:
            duplicados_distintos.append((clave, grupo))
        else:
            duplicados_identicos += 1

    rep.out(f"Militantes analizados: {len(militantes):,}")
    rep.out(f"Filas de pago analizadas: {total:,}")
    rep.out(f"Filas con periodo: {con_periodo:,}")
    rep.out(f"Filas sin periodo (no importables): {len(sin_periodo):,}")
    rep.out()
    rep.out("Vinculacion de filas con periodo:")
    for metodo, n in metodos.most_common():
        rep.out(f"  - {metodo}: {n:,}")
    rep.out()

    rep.out("Normalizacion de meses:")
    for (original, normalizado), n in meses.most_common():
        if original != normalizado:
            rep.out(f"  - {original!r} -> {normalizado!r}: {n:,} fila(s)")
        else:
            rep.out(f"  - {original!r}: {n:,} fila(s)")
    rep.out()

    rep.out(f"Duplicados despues de normalizar el periodo: {len(duplicados):,}")
    rep.out(f"  - Identicos (se conserva uno): {duplicados_identicos:,}")
    rep.out(f"  - Con diferencias (requieren revision): "
            f"{len(duplicados_distintos):,}")
    for clave, grupo in duplicados_distintos[:15]:
        rep.out(f"    - militante={clave[0]} {clave[1]} {clave[2]}: "
                f"{[(g['tabla'], g['id']) for g in grupo]}")
    rep.out()

    if sin_match:
        rep.out(f"Filas con periodo sin militante identificado: {len(sin_match):,}")
        for f in sin_match[:20]:
            rep.out(f"  - {f['tabla']} id={f['id']} CI={f['ci']!r} "
                    f"nombre={f['nombre']!r} {f['mes']!r}/{f['anio']!r}")
    else:
        rep.out("Todas las filas con periodo se pudieron vincular.")
    rep.out()

    if sin_periodo:
        rep.out(f"Filas sin mes/año (se omiten en la importacion): "
                f"{len(sin_periodo):,}")
        for f in sin_periodo[:20]:
            rep.out(f"  - {f['tabla']} id={f['id']} CI={f['ci']!r} "
                    f"nombre={f['nombre']!r}")
        if len(sin_periodo) > 20:
            rep.out(f"  - ... y {len(sin_periodo) - 20} mas")
        rep.out()

    return {
        "total": total,
        "con_periodo": con_periodo,
        "vinculadas": sum(
            n for metodo, n in metodos.items() if metodo != "SIN_MATCH"
        ),
        "sin_match": sin_match,
        "sin_periodo": sin_periodo,
        "duplicados": duplicados,
        "duplicados_identicos": duplicados_identicos,
        "duplicados_distintos": duplicados_distintos,
    }


def _resumen_migracion(rep: Reporte, con, tablas: list[str],
                       vinculacion: dict | None = None):
    rep.out("=" * 78)
    rep.out(" RESUMEN PARA MIGRACION")
    rep.out("=" * 78)

    for tabla_app, campos in TABLAS_APP.items():
        if tabla_app not in tablas:
            rep.out(f"[FALTA] {tabla_app}")
            continue
        columnas = {_normalizar(c["name"]) for c in _columnas(con, tabla_app)}
        faltantes = [c for c in campos if _normalizar(c) not in columnas]
        sobrantes = sorted(columnas - {_normalizar(c) for c in campos})
        if faltantes:
            rep.out(f"[PARCIAL] {tabla_app}: faltan columnas {faltantes}")
        else:
            rep.out(f"[OK] {tabla_app}: columnas compatibles")
        if sobrantes:
            rep.out(f"          columnas extra: {sobrantes}")

    rep.out()
    if "militantes" in tablas:
        columnas = _columnas(con, "militantes")
        col_ci = _nombre_columna(columnas, ["ci", "carnet", "identidad"])
        col_nucleo = _nombre_columna(
            columnas, ["nucleo", "clave_nucleo", "nucleo_dirige"]
        )
        total = con.execute("SELECT COUNT(*) FROM militantes").fetchone()[0]
        if col_nucleo:
            nucleos = con.execute(
                f"SELECT COUNT(DISTINCT {_ident(col_nucleo)}) "
                f"FROM militantes"
            ).fetchone()[0]
            rep.out(f"Militantes a importar: {total:,} en {nucleos:,} nucleo(s)")
        else:
            rep.out(f"Militantes a importar: {total:,} (sin columna de nucleo)")
        if col_ci:
            duplicadas = con.execute(
                f"SELECT COUNT(*) FROM ("
                f"SELECT {_ident(col_ci)} FROM militantes "
                f"GROUP BY {_ident(col_ci)} HAVING COUNT(*) > 1)"
            ).fetchone()[0]
            if duplicadas:
                rep.out(f"ATENCION: {duplicadas} CI duplicada(s); la tabla destino "
                        f"tiene CI UNIQUE y exigira una decision.")
            vacias = con.execute(
                f"SELECT COUNT(*) FROM militantes "
                f"WHERE {_ident(col_ci)} IS NULL OR TRIM({_ident(col_ci)}) = ''"
            ).fetchone()[0]
            if vacias:
                rep.out(f"ATENCION: {vacias} militante(s) sin CI; la tabla "
                        f"destino exige una CI unica y no vacia.")

    if vinculacion:
        sobrantes = sum(len(g) - 1 for g in vinculacion["duplicados"].values())
        unicos = vinculacion["vinculadas"] - sobrantes
        rep.out()
        rep.out(f"Pagos con periodo: {vinculacion['con_periodo']:,}")
        rep.out(f"  - Vinculados a un militante: {vinculacion['vinculadas']:,}")
        rep.out(f"  - Sin militante identificado: "
                f"{len(vinculacion['sin_match']):,}")
        rep.out(f"  - Duplicados a consolidar: {sobrantes:,}")
        rep.out(f"  - Registros unicos estimados: {unicos:,}")
        rep.out(f"Pagos sin periodo (se omiten): "
                f"{len(vinculacion['sin_periodo']):,}")
        if vinculacion["duplicados_distintos"]:
            rep.out(f"ATENCION: {len(vinculacion['duplicados_distintos'])} "
                    f"duplicado(s) tienen valores diferentes y requieren "
                    f"revision manual.")

    rep.out()
    rep.out("Notas:")
    rep.out("  - En el destino, 'pagos' tiene UNIQUE(militante_id, mes, anio).")
    rep.out("  - Los campos Sal_total, Desc_total, Sal_Real y Cuota se recalculan")
    rep.out("    en la app; no es necesario importarlos.")
    rep.out("  - 'Pagado' se normaliza a SI/NO y 'Metodo_Pago' a")
    rep.out("    EFECTIVO/TRANSFERENCIA.")
    rep.out("  - Las CI de pagos deben existir primero en 'militantes'.")


# ============================================================
# MAIN
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="Inspecciona una base SQLite externa para migracion."
    )
    parser.add_argument("db", nargs="?", help="Ruta del archivo .db")
    parser.add_argument("--muestras", type=int, default=3,
                        help="Filas de muestra por tabla (default: 3)")
    parser.add_argument("--salida", default=None,
                        help="Guardar el reporte en un archivo de texto")
    args = parser.parse_args()

    ruta_texto = args.db
    if not ruta_texto:
        ruta_texto = input("Ruta de la base de datos .db: ")
    ruta_texto = str(ruta_texto).strip().strip('"').strip("'")
    ruta = Path(ruta_texto).expanduser().resolve()

    if not ruta.exists():
        raise SystemExit(f"No existe el archivo: {ruta}")
    if not ruta.is_file():
        raise SystemExit(f"La ruta no es un archivo: {ruta}")
    if ruta.read_bytes()[:16] != b"SQLite format 3\x00":
        raise SystemExit("El archivo no tiene cabecera de base SQLite.")

    try:
        con = _conectar(ruta)
    except sqlite3.Error as e:
        raise SystemExit(f"No se pudo abrir la base de datos: {e}")

    rep = Reporte(args.salida)
    try:
        tablas, vistas = _encabezado(rep, ruta, con)

        rep.out("=" * 78)
        rep.out(" TABLAS Y VISTAS")
        rep.out("=" * 78)
        for nombre in tablas:
            try:
                n = con.execute(f"SELECT COUNT(*) FROM {_ident(nombre)}").fetchone()[0]
            except Exception:
                n = "?"
            rep.out(f"  - {nombre}: {n} fila(s)")
        for nombre in vistas:
            rep.out(f"  - [VISTA] {nombre}")
        rep.out()

        prioridad = [t for t in TABLAS_APP if t in tablas]
        orden = prioridad + [t for t in tablas if t not in prioridad]
        for tabla in orden:
            _detalle_tabla(rep, con, tabla, args.muestras)

        col_ci_militantes = None
        if "militantes" in tablas:
            col_ci_militantes = _nombre_columna(
                _columnas(con, "militantes"), ["ci", "carnet", "identidad"]
            )

        _analisis_militantes(rep, con, tablas)
        _analisis_pagos(rep, con, tablas, col_ci_militantes)
        vinculacion = _analisis_vinculacion(rep, con, tablas)
        _resumen_migracion(rep, con, tablas, vinculacion)
    finally:
        con.close()

    rep.guardar()


if __name__ == "__main__":
    main()
