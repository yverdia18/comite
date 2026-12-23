"""
reports/cotizacion.py
Capa de datos de los reportes de cotización.

Modelo No. 1: Registro de Cotización por Núcleo (seis meses o año completo
en dos bloques de enero a junio y de julio a diciembre).
Modelo No. 2: Resumen Mensual y Liquidación (un mes concreto).
"""
from datetime import datetime

from config.cuotas import RANGOS_CUOTA
from config.settings import settings
from core.business_logic import calcular_cuota_redondeada
from core.database import fetch_all
from core.utils import MESES

MODELO_REGISTRO = "Modelo No. 1"
MODELO_RESUMEN = "Modelo No. 2"

TITULO_REGISTRO = "Registro de Cotización por Núcleo"
TITULO_RESUMEN = "Resumen Mensual y Liquidación"

MESES_POR_REGISTRO = 6
MESES_POR_ANIO = 12

NOTA_REGISTRO = (
    "INGRESOS: ingreso neto declarado. CUOTA: agrupa la cuota del mes "
    "(MES) y los atrasos (ATR.). MES: cuota efectivamente cobrada en el "
    "mes. ATR.: importe de cuotas atrasadas registrado en el pago. Las "
    "filas EFECTIVO y TRANSFERENCIA muestran el cobro real por forma de "
    "pago."
)

_INDICE_MES = {nombre: indice for indice, nombre in enumerate(MESES)}


# ============================================================
# UTILIDADES
# ============================================================

def _redondear(valor) -> float:
    try:
        return round(float(valor or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def _entero(valor) -> int:
    try:
        return int(round(float(valor or 0)))
    except (TypeError, ValueError):
        return 0


def texto_tarifas_cuota() -> str:
    """Describe los rangos vigentes para calcular la cuota."""
    lineas = ["Tarifas de la cuota según el ingreso neto:"]
    for desde, hasta, tipo, valor in RANGOS_CUOTA:
        if hasta is None:
            rango = f"* A partir de $ {float(desde):,.2f}"
        elif float(desde) <= 1:
            rango = f"* hasta $ {float(hasta):,.2f}"
        else:
            rango = f"* De $ {float(desde):,.2f} a $ {float(hasta):,.2f}"
        tarifa = (
            f"{float(valor) * 100:g} %"
            if tipo == "porcentaje"
            else f"$ {float(valor):,.2f} fijo"
        )
        sufijo = "." if hasta is None else ""
        lineas.append(f"{rango}: {tarifa}{sufijo}")
    lineas.append(
        "La cuota y los atrasos se redondean al entero más cercano"
    )
    return "\n".join(lineas)


def _neto(pago: dict) -> float:
    return _redondear(
        (pago.get("salario_1ra") or 0)
        + (pago.get("salario_2da") or 0)
        - (pago.get("desc_1ra") or 0)
        - (pago.get("desc_2da") or 0)
    )


def _cuota(pago: dict) -> float:
    neto = _neto(pago)
    if neto <= 0:
        return 0.0
    return float(calcular_cuota_redondeada(neto))


def _pagado(pago: dict) -> bool:
    return str(pago.get("pagado") or "").upper() == "SI"


def _forma(pago: dict) -> str:
    return str(pago.get("forma_pago") or "").upper()


def construir_periodos(mes_inicio: str, anio_inicio: int,
                       cantidad: int = MESES_POR_REGISTRO) -> list[dict]:
    """Devuelve una lista de meses consecutivos a partir del mes indicado."""
    if mes_inicio not in _INDICE_MES:
        raise ValueError("Mes inicial inválido.")
    anio_inicio = int(anio_inicio)
    if not (2000 <= anio_inicio <= 2100):
        raise ValueError("Año inicial inválido.")

    indice = _INDICE_MES[mes_inicio]
    periodos = []
    for paso in range(cantidad):
        posicion = indice + paso
        mes = MESES[posicion % 12]
        anio = anio_inicio + (posicion // 12)
        periodos.append({
            "mes": mes,
            "anio": anio,
            "etiqueta": f"{mes} {anio}",
            "etiqueta_corta": f"{mes[:3]} {anio}",
        })
    return periodos


def bloques_periodos(datos: dict) -> list[tuple[int, int, list[dict]]]:
    """Divide los períodos del reporte en bloques de seis meses."""
    periodos = datos.get("periodos") or []
    if not periodos:
        return []
    tam = MESES_POR_REGISTRO if datos.get("anio_completo") else len(periodos)
    return [
        (inicio, min(inicio + tam, len(periodos)), periodos[inicio:inicio + tam])
        for inicio in range(0, len(periodos), tam)
    ]


def recortar_bloque(bloque: dict, inicio: int, fin: int) -> dict:
    """Devuelve un bloque de núcleo limitado al rango de períodos indicado."""
    return {
        **bloque,
        "filas": [
            {**fila, "periodos": fila["periodos"][inicio:fin]}
            for fila in bloque["filas"]
        ],
        "totales": bloque["totales"][inicio:fin],
        "efectivo": bloque["efectivo"][inicio:fin],
        "transferencia": bloque["transferencia"][inicio:fin],
    }


def _datos_empresa() -> dict:
    return {
        "entidad": settings.app_nombre,
        "subtitulo": settings.app_subtitulo,
        "generado": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }


def _nucleos_disponibles() -> list[str]:
    filas = fetch_all(
        """SELECT DISTINCT clave_nucleo
           FROM militantes
           WHERE clave_nucleo IS NOT NULL AND TRIM(clave_nucleo) <> ''
           ORDER BY clave_nucleo"""
    )
    return [f["clave_nucleo"] for f in filas]


def _militantes_de_nucleos(nucleos: list[str]) -> list[dict]:
    if not nucleos:
        return []
    marcas = ",".join("?" for _ in nucleos)
    filas = fetch_all(
        f"""SELECT id, ci, nombre, clave_nucleo, activo
            FROM militantes
            WHERE clave_nucleo IN ({marcas})
            ORDER BY clave_nucleo, nombre""",
        tuple(nucleos),
    )
    return [dict(f) for f in filas]


def _pagos_de_militantes(ids: list[int], anios: list[int]) -> list[dict]:
    if not ids or not anios:
        return []
    marcas_ids = ",".join("?" for _ in ids)
    marcas_anios = ",".join("?" for _ in anios)
    filas = fetch_all(
        f"""SELECT *
            FROM pagos
            WHERE militante_id IN ({marcas_ids})
              AND anio IN ({marcas_anios})""",
        tuple(ids) + tuple(anios),
    )
    return [dict(f) for f in filas]


# ============================================================
# MODELO NO. 1: REGISTRO DE COTIZACIÓN
# ============================================================

def obtener_registro_cotizacion(nucleo: str | None,
                                mes_inicio: str,
                                anio_inicio: int,
                                cantidad_meses: int = MESES_POR_REGISTRO,
                                anio_completo: bool = False) -> dict:
    """
    Construye los datos del Registro de Cotización por núcleo.

    Si ``nucleo`` es None o "Todos", se incluyen todos los núcleos.
    Cada fila de militante contiene, para cada mes, los valores:
    INGRESOS, CUOTA (MES y ATR.).

    Con ``anio_completo=True`` se construyen los doce meses del año
    (enero a diciembre), sin importar el mes inicial recibido.
    """
    if anio_completo:
        periodos = construir_periodos("Enero", anio_inicio, MESES_POR_ANIO)
    else:
        periodos = construir_periodos(mes_inicio, anio_inicio, cantidad_meses)
    claves_periodo = {(p["mes"], p["anio"]) for p in periodos}
    anios = sorted({p["anio"] for p in periodos})

    if nucleo in (None, "", "Todos"):
        nucleos = _nucleos_disponibles()
    else:
        nucleos = [str(nucleo)]

    militantes = _militantes_de_nucleos(nucleos)
    ids = [m["id"] for m in militantes]
    pagos = _pagos_de_militantes(ids, anios)

    pagos_por_clave = {}
    for pago in pagos:
        clave = (pago["mes"], pago["anio"])
        if clave in claves_periodo:
            pagos_por_clave[(pago["militante_id"], pago["mes"], pago["anio"])] = pago

    bloques = []
    totales_globales = [{"ingresos": 0.0, "cuota": 0.0,
                         "mes": 0.0, "atraso": 0.0} for _ in periodos]
    efectivo_global = [{"mes": 0.0, "atraso": 0.0} for _ in periodos]
    transferencia_global = [{"mes": 0.0, "atraso": 0.0} for _ in periodos]
    total_militantes = 0

    for nombre_nucleo in nucleos:
        del_nucleo = [m for m in militantes if m["clave_nucleo"] == nombre_nucleo]
        if not del_nucleo:
            continue

        ids_con_pagos = {
            p["militante_id"] for p in pagos
            if p["militante_id"] in {m["id"] for m in del_nucleo}
            and (p["mes"], p["anio"]) in claves_periodo
        }
        roster = [
            m for m in del_nucleo
            if m["activo"] or m["id"] in ids_con_pagos
        ]
        if not roster:
            continue

        filas = []
        totales = [{"ingresos": 0.0, "cuota": 0.0,
                    "mes": 0.0, "atraso": 0.0} for _ in periodos]
        efectivo = [{"mes": 0.0, "atraso": 0.0} for _ in periodos]
        transferencia = [{"mes": 0.0, "atraso": 0.0} for _ in periodos]

        for militante in roster:
            celdas = []
            for indice, periodo in enumerate(periodos):
                pago = pagos_por_clave.get(
                    (militante["id"], periodo["mes"], periodo["anio"])
                )
                if pago:
                    ingresos = _neto(pago)
                    cuota = _entero(_cuota(pago))
                    pagado = _pagado(pago)
                    atraso = _entero(pago.get("importe_atraso"))
                    mes_pagado = cuota if pagado else 0
                    forma = _forma(pago)
                    if pagado and forma == "EFECTIVO":
                        efectivo[indice]["mes"] += mes_pagado
                        efectivo[indice]["atraso"] += atraso
                    elif pagado and forma == "TRANSFERENCIA":
                        transferencia[indice]["mes"] += mes_pagado
                        transferencia[indice]["atraso"] += atraso
                else:
                    ingresos = cuota = mes_pagado = atraso = 0

                celdas.append({
                    "ingresos": _redondear(ingresos),
                    "cuota": cuota,
                    "mes": mes_pagado,
                    "atraso": atraso,
                })
                totales[indice]["ingresos"] += ingresos
                totales[indice]["cuota"] += cuota
                totales[indice]["mes"] += mes_pagado
                totales[indice]["atraso"] += atraso

            filas.append({
                "ci": militante["ci"],
                "nombre": militante["nombre"],
                "activo": bool(militante["activo"]),
                "periodos": celdas,
            })

        for indice in range(len(periodos)):
            totales[indice] = {k: _redondear(v) for k, v in totales[indice].items()}
            efectivo[indice] = {k: _redondear(v) for k, v in efectivo[indice].items()}
            transferencia[indice] = {
                k: _redondear(v) for k, v in transferencia[indice].items()
            }
            totales_globales[indice]["ingresos"] += totales[indice]["ingresos"]
            totales_globales[indice]["cuota"] += totales[indice]["cuota"]
            totales_globales[indice]["mes"] += totales[indice]["mes"]
            totales_globales[indice]["atraso"] += totales[indice]["atraso"]
            efectivo_global[indice]["mes"] += efectivo[indice]["mes"]
            efectivo_global[indice]["atraso"] += efectivo[indice]["atraso"]
            transferencia_global[indice]["mes"] += transferencia[indice]["mes"]
            transferencia_global[indice]["atraso"] += transferencia[indice]["atraso"]

        bloques.append({
            "nombre": nombre_nucleo,
            "filas": filas,
            "totales": totales,
            "efectivo": efectivo,
            "transferencia": transferencia,
        })
        total_militantes += len(filas)

    for lista in (totales_globales, efectivo_global, transferencia_global):
        for indice in range(len(periodos)):
            lista[indice] = {k: _redondear(v) for k, v in lista[indice].items()}

    datos = _datos_empresa()
    datos.update({
        "titulo": TITULO_REGISTRO,
        "modelo": MODELO_REGISTRO,
        "periodos": periodos,
        "periodo": {
            "etiqueta": f"{periodos[0]['etiqueta']} al {periodos[-1]['etiqueta']}",
        },
        "anio_completo": bool(anio_completo),
        "nucleos": bloques,
        "totales": totales_globales,
        "efectivo": efectivo_global,
        "transferencia": transferencia_global,
        "cantidad_nucleos": len(bloques),
        "cantidad_militantes": total_militantes,
        "nucleo_filtrado": None if nucleo in (None, "", "Todos") else nucleo,
    })
    return datos


# ============================================================
# MODELO NO. 2: RESUMEN MENSUAL Y LIQUIDACIÓN
# ============================================================

def _pagos_del_mes(nucleo: str | None, mes: str, anio: int) -> list[dict]:
    sql = """SELECT p.*, m.ci, m.nombre, m.clave_nucleo, m.activo
             FROM pagos p
             JOIN militantes m ON m.id = p.militante_id
             WHERE p.mes = ? AND p.anio = ?"""
    params = [mes, int(anio)]
    if nucleo not in (None, "", "Todos"):
        sql += " AND m.clave_nucleo = ?"
        params.append(nucleo)
    sql += " ORDER BY m.clave_nucleo, m.nombre"
    return [dict(f) for f in fetch_all(sql, tuple(params))]


def _fila_resumen(nombre: str, militantes: list[dict],
                  pagos: list[dict]) -> dict:
    activos = {m["id"] for m in militantes if m["activo"]}
    ids_registrados = {p["militante_id"] for p in pagos}
    roster = activos | ids_registrados

    pagados = [p for p in pagos if _pagado(p)]
    ids_pagados = {p["militante_id"] for p in pagados}

    cuota_mes = sum(_cuota(p) for p in pagados)
    atrasos = sum(_redondear(p.get("importe_atraso")) for p in pagos)
    diferencias = sum(_redondear(p.get("importe_diferencia")) for p in pagos)
    devoluciones = sum(_redondear(p.get("importe_devolucion")) for p in pagos)
    donaciones = sum(_redondear(p.get("importe_donacion")) for p in pagos)
    adelantos = sum(_redondear(p.get("importe_adelanto")) for p in pagos)

    subtotal = cuota_mes + atrasos + diferencias
    total = subtotal - devoluciones + donaciones + adelantos

    efectivo = 0.0
    transferencia = 0.0
    for pago in pagados:
        importe = (
            _cuota(pago)
            + _redondear(pago.get("importe_atraso"))
            + _redondear(pago.get("importe_diferencia"))
            - _redondear(pago.get("importe_devolucion"))
            + _redondear(pago.get("importe_donacion"))
            + _redondear(pago.get("importe_adelanto"))
        )
        if _forma(pago) == "EFECTIVO":
            efectivo += importe
        elif _forma(pago) == "TRANSFERENCIA":
            transferencia += importe

    total_militantes = len(roster)
    cotizaron = len(ids_pagados & roster)
    no_cotizaron = max(total_militantes - cotizaron, 0)
    porcentaje = (cotizaron / total_militantes * 100) if total_militantes else 0.0

    return {
        "nombre": nombre,
        "militantes": total_militantes,
        "cotizaron": cotizaron,
        "no_cotizaron": no_cotizaron,
        "porcentaje": porcentaje,
        "cuota_mes": _redondear(cuota_mes),
        "atrasos": _redondear(atrasos),
        "diferencias": _redondear(diferencias),
        "devoluciones": _redondear(devoluciones),
        "donaciones": _redondear(donaciones),
        "adelantos": _redondear(adelantos),
        "subtotal": _redondear(subtotal),
        "total": _redondear(total),
        "efectivo": _redondear(efectivo),
        "transferencia": _redondear(transferencia),
    }


def _anexos(nucleo: str | None, mes: str, anio: int,
            pagos: list[dict], militantes: list[dict]) -> dict:
    por_id = {m["id"]: m for m in militantes}
    pagados = [p for p in pagos if _pagado(p)]
    ids_pagados = {p["militante_id"] for p in pagados}
    activos = {m["id"] for m in militantes if m["activo"]}
    roster = activos | {p["militante_id"] for p in pagos}

    anexo_1 = []
    for pago in pagados:
        anexo_1.append({
            "ci": pago["ci"],
            "nombre": pago["nombre"],
            "nucleo": pago["clave_nucleo"],
            "cuota": _cuota(pago),
            "forma_pago": pago.get("forma_pago") or "",
            "codigo_pago": pago.get("codigo_pago") or "",
        })

    anexo_2 = []
    for militante_id in sorted(roster - ids_pagados):
        militante = por_id.get(militante_id)
        if not militante:
            continue
        pago = next(
            (p for p in pagos if p["militante_id"] == militante_id), None
        )
        anexo_2.append({
            "ci": militante["ci"],
            "nombre": militante["nombre"],
            "nucleo": militante["clave_nucleo"],
            "causa": (pago or {}).get("causa_no_cotiza") or "",
        })

    anexo_3 = []
    anexo_4 = []
    anexo_5 = []
    anexo_6 = []
    for pago in pagos:
        base = {
            "ci": pago["ci"],
            "nombre": pago["nombre"],
            "nucleo": pago["clave_nucleo"],
        }
        if _redondear(pago.get("importe_atraso")) or pago.get("meses_atrasados"):
            anexo_3.append({
                **base,
                "meses_atrasados": pago.get("meses_atrasados") or "",
                "importe": _redondear(pago.get("importe_atraso")),
            })
        if _redondear(pago.get("importe_diferencia")):
            anexo_4.append({
                **base,
                "importe": _redondear(pago.get("importe_diferencia")),
            })
        if (_redondear(pago.get("importe_devolucion"))
                or _redondear(pago.get("importe_donacion"))):
            anexo_5.append({
                **base,
                "devolucion": _redondear(pago.get("importe_devolucion")),
                "donacion": _redondear(pago.get("importe_donacion")),
            })
        if _redondear(pago.get("importe_adelanto")):
            anexo_6.append({
                **base,
                "importe": _redondear(pago.get("importe_adelanto")),
            })

    return {
        "1": {
            "titulo": "Anexo 1. Militantes que cotizaron",
            "filas": anexo_1,
            "total": _redondear(sum(f["cuota"] for f in anexo_1)),
        },
        "2": {
            "titulo": "Anexo 2. Militantes que no cotizaron",
            "filas": anexo_2,
            "total": float(len(anexo_2)),
        },
        "3": {
            "titulo": "Anexo 3. Cuotas atrasadas",
            "filas": anexo_3,
            "total": _redondear(sum(f["importe"] for f in anexo_3)),
        },
        "4": {
            "titulo": "Anexo 4. Diferencias salariales",
            "filas": anexo_4,
            "total": _redondear(sum(f["importe"] for f in anexo_4)),
        },
        "5": {
            "titulo": "Anexo 5. Devoluciones y donaciones",
            "filas": anexo_5,
            "total": _redondear(sum(
                f["donacion"] - f["devolucion"] for f in anexo_5
            )),
        },
        "6": {
            "titulo": "Anexo 6. Cuotas adelantadas",
            "filas": anexo_6,
            "total": _redondear(sum(f["importe"] for f in anexo_6)),
        },
    }


def obtener_resumen_mensual(nucleo: str | None,
                            mes: str,
                            anio: int) -> dict:
    """Construye los datos del Resumen Mensual y Liquidación."""
    if mes not in _INDICE_MES:
        raise ValueError("Mes inválido.")
    anio = int(anio)

    if nucleo in (None, "", "Todos"):
        nucleos = _nucleos_disponibles()
    else:
        nucleos = [str(nucleo)]

    militantes = _militantes_de_nucleos(nucleos)
    pagos = _pagos_del_mes(nucleo, mes, anio)
    pagos_por_nucleo: dict[str, list[dict]] = {}
    for pago in pagos:
        pagos_por_nucleo.setdefault(pago["clave_nucleo"], []).append(pago)
    militantes_por_nucleo: dict[str, list[dict]] = {}
    for militante in militantes:
        militantes_por_nucleo.setdefault(
            militante["clave_nucleo"], []
        ).append(militante)

    filas = []
    for nombre_nucleo in nucleos:
        m_nucleo = militantes_por_nucleo.get(nombre_nucleo, [])
        p_nucleo = pagos_por_nucleo.get(nombre_nucleo, [])
        if not m_nucleo and not p_nucleo:
            continue
        fila = _fila_resumen(nombre_nucleo, m_nucleo, p_nucleo)
        if fila["militantes"] == 0:
            continue
        filas.append(fila)

    totales = {
        "nombre": "TOTAL GENERAL",
        "militantes": sum(f["militantes"] for f in filas),
        "cotizaron": sum(f["cotizaron"] for f in filas),
        "no_cotizaron": sum(f["no_cotizaron"] for f in filas),
        "cuota_mes": _redondear(sum(f["cuota_mes"] for f in filas)),
        "atrasos": _redondear(sum(f["atrasos"] for f in filas)),
        "diferencias": _redondear(sum(f["diferencias"] for f in filas)),
        "devoluciones": _redondear(sum(f["devoluciones"] for f in filas)),
        "donaciones": _redondear(sum(f["donaciones"] for f in filas)),
        "adelantos": _redondear(sum(f["adelantos"] for f in filas)),
        "subtotal": _redondear(sum(f["subtotal"] for f in filas)),
        "total": _redondear(sum(f["total"] for f in filas)),
        "efectivo": _redondear(sum(f["efectivo"] for f in filas)),
        "transferencia": _redondear(sum(f["transferencia"] for f in filas)),
    }
    totales["porcentaje"] = (
        totales["cotizaron"] / totales["militantes"] * 100
        if totales["militantes"] else 0.0
    )

    datos = _datos_empresa()
    datos.update({
        "titulo": TITULO_RESUMEN,
        "modelo": MODELO_RESUMEN,
        "periodo": {
            "mes": mes,
            "anio": anio,
            "etiqueta": f"{mes} {anio}",
        },
        "nucleos": filas,
        "totales": totales,
        "resumen": {
            "total_nucleos": len(filas),
            "nucleos_cotizaron": sum(
                1 for f in filas if f["cotizaron"] > 0
            ),
            "militantes_total": totales["militantes"],
            "militantes_cotizaron": totales["cotizaron"],
            "porcentaje": totales["porcentaje"],
            "militantes_no_cotizaron": totales["no_cotizaron"],
        },
        "anexos": _anexos(nucleo, mes, anio, pagos, militantes),
        "nucleo_filtrado": None if nucleo in (None, "", "Todos") else nucleo,
    })
    return datos
