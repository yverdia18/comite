"""
core/business_logic.py
Lógica de negocio con sqlite3 puro.
"""
import math
import re
from typing import Optional

from core.database import fetch_one, fetch_all, execute, get_connection
from core.roles import SECRETARIO_NUCLEO
from core.utils import MESES, a_json, redondear_cuota, nuevo_uuid, ahora_str
from config.cuotas import calcular_cuota as _calcular_cuota_base


FORMAS_PAGO = ("EFECTIVO", "TRANSFERENCIA")

# Conceptos adicionales que se guardan junto al pago del mes.
CAMPOS_IMPORTES_CONCEPTO = (
    "importe_atraso",
    "importe_diferencia",
    "importe_devolucion",
    "importe_donacion",
    "importe_adelanto",
)
CAMPOS_TEXTO_CONCEPTO = ("causa_no_cotiza", "meses_atrasados")

# Orden cronológico de los meses guardados como texto
_ORDEN_MES_SQL = "CASE p.mes " + " ".join(
    f"WHEN '{mes}' THEN {i}" for i, mes in enumerate(MESES, start=1)
) + " ELSE 13 END"


# ============================================================
# CUOTAS
# ============================================================

def calcular_cuota(salario_neto: float) -> float:
    return _calcular_cuota_base(salario_neto)


def calcular_cuota_redondeada(salario_neto: float) -> int:
    return redondear_cuota(_calcular_cuota_base(salario_neto))


# ============================================================
# AUDITORÍA PÚBLICA
# ============================================================

def registrar_auditoria(accion: str, usuario: Optional[dict] = None,
                        tabla: str = None, registro_id: int = None,
                        registro_uuid: str = None,
                        datos_anteriores=None, datos_nuevos=None,
                        ip_cliente: str = None):
    try:
        execute(
            """INSERT INTO auditoria
               (usuario_id, username, accion, tabla_afectada, registro_id,
                registro_uuid, datos_anteriores, datos_nuevos, ip_cliente)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (usuario["id"] if usuario else None,
             usuario["username"] if usuario else None,
             accion, tabla, registro_id, registro_uuid,
             a_json(datos_anteriores), a_json(datos_nuevos), ip_cliente)
        )
    except Exception:
        pass


# ============================================================
# ESTADOS DEL MILITANTE
# ============================================================

ESTADO_ACTIVO = "Activo"
ESTADO_DESACTIVADO = "Desactivado"
FILTRO_ESTADO_ACTIVOS = "Activos"
FILTRO_ESTADO_TODOS = "Todos"


def listar_estados_militantes() -> list[dict]:
    """Estados disponibles, en el orden definido por el catálogo."""
    return [
        dict(r) for r in fetch_all(
            "SELECT id, nombre, es_activo, es_sistema, orden "
            "FROM estados_militantes ORDER BY orden, nombre"
        )
    ]


def obtener_estado_militante(estado_id: int = None,
                             nombre: str = None) -> Optional[dict]:
    if estado_id is not None:
        row = fetch_one(
            "SELECT * FROM estados_militantes WHERE id = ?", (estado_id,)
        )
    elif nombre:
        row = fetch_one(
            "SELECT * FROM estados_militantes WHERE LOWER(nombre) = LOWER(?)",
            (str(nombre).strip(),),
        )
    else:
        return None
    return dict(row) if row else None


def _estado_para_activo(activo) -> Optional[dict]:
    nombre = ESTADO_ACTIVO if activo else ESTADO_DESACTIVADO
    return obtener_estado_militante(nombre=nombre)


def crear_estado_militante(nombre: str, es_activo: bool = True,
                           usuario: dict = None) -> tuple[bool, str]:
    nombre = re.sub(r"\s+", " ", str(nombre or "")).strip()
    if len(nombre) < 2:
        return False, "Escriba un nombre de estado válido."
    if len(nombre) > 60:
        return False, "El nombre del estado no puede superar 60 caracteres."
    if obtener_estado_militante(nombre=nombre):
        return False, "Ya existe un estado con ese nombre."

    try:
        row = fetch_one("SELECT COALESCE(MAX(orden), 0) + 1 AS n "
                        "FROM estados_militantes")
        orden = row["n"] if row else 1
        rid = execute(
            """INSERT INTO estados_militantes
               (nombre, es_activo, es_sistema, orden)
               VALUES (?, ?, 0, ?)""",
            (nombre, 1 if es_activo else 0, orden),
        )
        registrar_auditoria(
            "INSERT", usuario, "estados_militantes", rid,
            datos_nuevos={"nombre": nombre, "es_activo": bool(es_activo)},
        )
        return True, f"Estado '{nombre}' agregado."
    except Exception as e:
        return False, f"Error: {e}"


def eliminar_estado_militante(estado_id: int,
                              usuario: dict = None) -> tuple[bool, str]:
    estado = obtener_estado_militante(estado_id=estado_id)
    if not estado:
        return False, "El estado no existe."
    if estado["es_sistema"]:
        return False, "Los estados base no se pueden eliminar."

    usos = fetch_one(
        "SELECT COUNT(*) AS n FROM militantes WHERE estado_id = ?",
        (estado_id,),
    )
    if usos and usos["n"]:
        return False, (
            f"No se puede eliminar: {usos['n']} militante(s) usan el estado "
            f"'{estado['nombre']}'."
        )

    try:
        execute("DELETE FROM estados_militantes WHERE id = ?", (estado_id,))
        registrar_auditoria(
            "DELETE", usuario, "estados_militantes", estado_id,
            datos_anteriores=estado,
        )
        return True, f"Estado '{estado['nombre']}' eliminado."
    except Exception as e:
        return False, f"Error: {e}"


# ============================================================
# MILITANTES
# ============================================================

def listar_militantes(filtro_nucleo: str = None, busqueda: str = None) -> list[dict]:
    sql = "SELECT * FROM militantes WHERE activo = 1"
    params = []
    if filtro_nucleo and filtro_nucleo != "Todos":
        sql += " AND clave_nucleo = ?"
        params.append(filtro_nucleo)
    if busqueda:
        sql += " AND (nombre LIKE ? OR ci LIKE ?)"
        params.extend([f"%{busqueda}%", f"%{busqueda}%"])
    sql += " ORDER BY nombre"
    return [dict(r) for r in fetch_all(sql, tuple(params))]


def listar_nucleos(incluir_inactivos: bool = False) -> list[str]:
    sql = """SELECT DISTINCT clave_nucleo FROM militantes
             WHERE clave_nucleo IS NOT NULL AND clave_nucleo != ''"""
    if not incluir_inactivos:
        sql += " AND activo = 1"
    sql += " ORDER BY clave_nucleo"
    rows = fetch_all(sql)
    return [r["clave_nucleo"] for r in rows]


def obtener_militante_por_ci(ci: str) -> Optional[dict]:
    row = fetch_one(
        """SELECT m.*,
                  COALESCE(e.nombre,
                           CASE WHEN m.activo = 1
                                THEN 'Activo' ELSE 'Desactivado' END
                  ) AS estado_nombre
             FROM militantes m
             LEFT JOIN estados_militantes e ON e.id = m.estado_id
            WHERE m.ci = ?""",
        (ci,)
    )
    return dict(row) if row else None


def obtener_militante_por_id(militante_id: int) -> Optional[dict]:
    row = fetch_one(
        """SELECT m.*,
                  COALESCE(e.nombre,
                           CASE WHEN m.activo = 1
                                THEN 'Activo' ELSE 'Desactivado' END
                  ) AS estado_nombre
             FROM militantes m
             LEFT JOIN estados_militantes e ON e.id = m.estado_id
            WHERE m.id = ?""",
        (militante_id,)
    )
    return dict(row) if row else None


def crear_militante(ci: str, nombre: str, clave_nucleo: str,
                    usuario: dict = None, estado: str = None):
    existe = fetch_one("SELECT id FROM militantes WHERE ci = ?", (ci,))
    if existe:
        return False, "Ya existe un militante con esa CI."

    nombre_estado = estado or ESTADO_ACTIVO
    estado_row = obtener_estado_militante(nombre=nombre_estado)
    if not estado_row:
        return False, f"El estado '{nombre_estado}' no existe."

    try:
        rid = execute(
            """INSERT INTO militantes
               (ci, nombre, clave_nucleo, activo, estado_id)
               VALUES (?, ?, ?, ?, ?)""",
            (ci, nombre, clave_nucleo, estado_row["es_activo"],
             estado_row["id"])
        )
        registrar_auditoria(
            "INSERT", usuario, "militantes", rid,
            datos_nuevos={"ci": ci, "nombre": nombre, "nucleo": clave_nucleo,
                          "estado": estado_row["nombre"]},
        )
        return True, "Militante agregado."
    except Exception as e:
        return False, f"Error: {e}"


def eliminar_militante(militante_id: int, usuario: dict = None):
    m = fetch_one("SELECT * FROM militantes WHERE id = ?", (militante_id,))
    if not m:
        return False, "Militante no encontrado."
    try:
        execute("DELETE FROM militantes WHERE id = ?", (militante_id,))
        registrar_auditoria("DELETE", usuario, "militantes", militante_id,
                            datos_anteriores=dict(m))
        return True, "Militante eliminado."
    except Exception as e:
        return False, f"Error: {e}"


# ============================================================
# PAGOS
# ============================================================

def _construir_filtros_sql(filtros: dict) -> tuple[str, list]:
    """Devuelve (where_sql, params) para reutilizar."""
    sql = " WHERE 1=1"
    params = []
    if filtros.get("nucleo") and filtros["nucleo"] != "Todos":
        sql += " AND m.clave_nucleo = ?"
        params.append(filtros["nucleo"])
    if filtros.get("mes") and filtros["mes"] != "Todos":
        sql += " AND p.mes = ?"
        params.append(filtros["mes"])
    if filtros.get("anio") and filtros["anio"] != "Todos":
        sql += " AND p.anio = ?"
        params.append(int(filtros["anio"]))
    if filtros.get("busqueda"):
        like = f"%{filtros['busqueda']}%"
        sql += " AND (m.nombre LIKE ? OR m.ci LIKE ?)"
        params.extend([like, like])
    if filtros.get("pagado") in ("SI", "NO"):
        sql += " AND p.pagado = ?"
        params.append(filtros["pagado"])
    return sql, params


def contar_pagos(filtros: dict) -> int:
    where, params = _construir_filtros_sql(filtros)
    sql = f"""SELECT COUNT(*) as n
              FROM pagos p
              JOIN militantes m ON p.militante_id = m.id
              {where}"""
    row = fetch_one(sql, tuple(params))
    return row["n"] if row else 0


def listar_pagos_paginado(filtros: dict, offset: int, limite: int) -> list[dict]:
    where, params = _construir_filtros_sql(filtros)
    sql = f"""
        SELECT m.ci, m.nombre, m.clave_nucleo,
               p.id, p.uuid, p.salario_1ra, p.desc_1ra, p.salario_2da, p.desc_2da,
               p.pagado, p.forma_pago, p.codigo_pago, p.mes, p.anio,
               p.causa_no_cotiza, p.meses_atrasados,
               p.importe_atraso, p.importe_diferencia, p.importe_devolucion,
               p.importe_donacion, p.importe_adelanto,
               p.fecha_registro, p.requiere_revision, p.sincronizado
        FROM pagos p
        JOIN militantes m ON p.militante_id = m.id
        {where}
        ORDER BY p.anio DESC, {_ORDEN_MES_SQL} DESC, m.nombre
        LIMIT ? OFFSET ?
    """
    params.extend([limite, offset])
    return [dict(r) for r in fetch_all(sql, tuple(params))]


def calcular_estadisticas(filtros: dict) -> dict:
    where, params = _construir_filtros_sql(filtros)
    sql = f"""
        SELECT p.salario_1ra, p.desc_1ra, p.salario_2da, p.desc_2da,
               p.pagado, p.forma_pago
        FROM pagos p
        JOIN militantes m ON p.militante_id = m.id
        {where}
    """
    filas = fetch_all(sql, tuple(params))

    total = len(filas)
    pagaron = no_pagaron = 0
    total_efectivo = total_transferencia = 0

    for f in filas:
        neto = (f["salario_1ra"] + f["salario_2da"]) - (f["desc_1ra"] + f["desc_2da"])
        cuota = calcular_cuota_redondeada(neto)
        if f["pagado"] == "SI":
            pagaron += 1
            if f["forma_pago"] == "EFECTIVO":
                total_efectivo += cuota
            elif f["forma_pago"] == "TRANSFERENCIA":
                total_transferencia += cuota
        else:
            no_pagaron += 1

    porcentaje = (pagaron / total * 100) if total > 0 else 0
    return {
        "total": total,
        "pagaron": pagaron,
        "no_pagaron": no_pagaron,
        "porcentaje": porcentaje,
        "total_efectivo": total_efectivo,
        "total_transferencia": total_transferencia,
        "total_recaudado": total_efectivo + total_transferencia,
    }


def obtener_pago(militante_id: int, mes: str, anio: int) -> Optional[dict]:
    row = fetch_one(
        "SELECT * FROM pagos WHERE militante_id = ? AND mes = ? AND anio = ?",
        (militante_id, mes, anio)
    )
    return dict(row) if row else None


def obtener_pago_por_id(pago_id: int) -> Optional[dict]:
    """Obtiene un pago junto con los datos del militante."""
    row = fetch_one(
        """SELECT p.*, m.ci, m.nombre, m.clave_nucleo
           FROM pagos p
           JOIN militantes m ON p.militante_id = m.id
           WHERE p.id = ?""",
        (pago_id,)
    )
    return dict(row) if row else None


def listar_anios_pago() -> list[int]:
    """Años con pagos registrados, de más reciente a más antiguo."""
    rows = fetch_all("SELECT DISTINCT anio FROM pagos ORDER BY anio DESC")
    return [r["anio"] for r in rows]


def eliminar_pago(pago_id: int, usuario: dict = None) -> tuple[bool, str]:
    pago = fetch_one("SELECT * FROM pagos WHERE id = ?", (pago_id,))
    if not pago:
        return False, "Registro no encontrado."

    try:
        execute("DELETE FROM pagos WHERE id = ?", (pago_id,))
        registrar_auditoria(
            "DELETE", usuario, "pagos", pago_id,
            registro_uuid=pago["uuid"],
            datos_anteriores=dict(pago),
        )
        return True, "Registro eliminado."
    except Exception as e:
        return False, f"Error: {e}"


def _validar_pago(datos: dict) -> Optional[str]:
    """Valida los datos mínimos de un pago antes de guardarlo."""
    if not datos.get("militante_id"):
        return "Seleccione un militante."
    if datos.get("mes") not in MESES:
        return "Seleccione un mes válido."
    try:
        anio = int(datos.get("anio"))
    except (TypeError, ValueError):
        return "Seleccione un año válido."
    if not (2000 <= anio <= 2100):
        return "El año debe estar entre 2000 y 2100."

    for campo, etiqueta in (
        ("salario_1ra", "El salario de la primera quincena"),
        ("desc_1ra", "El descuento de la primera quincena"),
        ("salario_2da", "El salario de la segunda quincena"),
        ("desc_2da", "El descuento de la segunda quincena"),
        ("importe_atraso", "El importe de cuotas atrasadas"),
        ("importe_diferencia", "El importe por diferencia salarial"),
        ("importe_devolucion", "El importe de devoluciones"),
        ("importe_donacion", "El importe de donaciones"),
        ("importe_adelanto", "El importe de cuotas adelantadas"),
    ):
        try:
            valor = float(datos.get(campo) or 0)
        except (TypeError, ValueError):
            return f"{etiqueta} no es un número válido."
        if not math.isfinite(valor):
            return f"{etiqueta} no es un número válido."
        if valor < 0:
            return f"{etiqueta} no puede ser negativo."

    neto = (
        (float(datos.get("salario_1ra") or 0) + float(datos.get("salario_2da") or 0))
        - (float(datos.get("desc_1ra") or 0) + float(datos.get("desc_2da") or 0))
    )
    if neto < 0:
        return "Los descuentos no pueden superar los salarios."

    pagado = str(datos.get("pagado", "NO")).upper()
    if pagado not in ("SI", "NO"):
        return "El estado de pago no es válido."
    if pagado == "SI":
        forma = str(datos.get("forma_pago") or "").upper()
        if forma not in FORMAS_PAGO:
            return "Seleccione una forma de pago (Efectivo o Transferencia)."

    return None


def guardar_pago(datos: dict, usuario: dict = None, ip_cliente: str = None) -> tuple[bool, str]:
    """
    Inserta o actualiza un pago.
    datos: militante_id, salario_1ra, desc_1ra, salario_2da, desc_2da,
           pagado, forma_pago, codigo_pago, mes, anio
    """
    datos = dict(datos or {})

    error = _validar_pago(datos)
    if error:
        return False, error

    # Normalizar tipos y valores antes de persistir
    try:
        datos["militante_id"] = int(datos["militante_id"])
        datos["anio"] = int(datos["anio"])
        pago_id = int(datos["pago_id"]) if datos.get("pago_id") else None
    except (TypeError, ValueError):
        return False, "Militante, año o registro inválido."

    militante = fetch_one(
        "SELECT id, activo FROM militantes WHERE id = ?",
        (datos["militante_id"],)
    )
    if not militante:
        return False, "El militante seleccionado no existe."
    if not militante["activo"] and pago_id is None:
        return False, "El militante seleccionado está inactivo."

    for campo in ("salario_1ra", "desc_1ra", "salario_2da", "desc_2da"):
        datos[campo] = float(datos.get(campo) or 0)

    datos["pagado"] = str(datos.get("pagado", "NO")).upper()
    if datos["pagado"] == "SI":
        datos["forma_pago"] = str(datos.get("forma_pago") or "").upper()
        codigo = (datos.get("codigo_pago") or "").strip()
        datos["codigo_pago"] = (
            codigo if datos["forma_pago"] == "TRANSFERENCIA" and codigo else None
        )
    else:
        datos["forma_pago"] = None
        datos["codigo_pago"] = None

    for campo in CAMPOS_IMPORTES_CONCEPTO:
        if campo in datos:
            datos[campo] = float(datos.get(campo) or 0)
    for campo in CAMPOS_TEXTO_CONCEPTO:
        if campo in datos:
            texto = str(datos.get(campo) or "").strip()
            datos[campo] = texto[:200] or None

    try:
        if pago_id is not None:
            # Edición explícita por ID (permite cambiar el período sin duplicar)
            existente = fetch_one("SELECT * FROM pagos WHERE id = ?", (pago_id,))
            if not existente:
                return False, "El registro a editar ya no existe."

            colision = fetch_one(
                """SELECT id FROM pagos
                   WHERE militante_id = ? AND mes = ? AND anio = ? AND id != ?""",
                (datos["militante_id"], datos["mes"], datos["anio"], pago_id)
            )
            if colision:
                return False, "Ya existe un registro para ese militante en ese período."
        else:
            existente = obtener_pago(
                datos["militante_id"], datos["mes"], datos["anio"]
            )

        if existente:
            # Si ya estaba sincronizado y se modifica → marcar para revisión
            requiere_rev = 1 if existente["sincronizado"] else 0

            # Los conceptos no enviados conservan el valor que ya tenían.
            conceptos = [
                float(datos[campo]) if campo in datos
                else float(existente[campo] or 0)
                for campo in CAMPOS_IMPORTES_CONCEPTO
            ]
            textos = [
                datos[campo] if campo in datos else existente[campo]
                for campo in CAMPOS_TEXTO_CONCEPTO
            ]

            execute(
                """UPDATE pagos
                   SET militante_id = ?, mes = ?, anio = ?,
                       salario_1ra = ?, desc_1ra = ?, salario_2da = ?, desc_2da = ?,
                       pagado = ?, forma_pago = ?, codigo_pago = ?,
                       causa_no_cotiza = ?, meses_atrasados = ?,
                       importe_atraso = ?, importe_diferencia = ?,
                       importe_devolucion = ?, importe_donacion = ?,
                       importe_adelanto = ?,
                       fecha_modificacion = ?, modificado_por = ?,
                       requiere_revision = ?
                   WHERE id = ?""",
                (datos["militante_id"], datos["mes"], datos["anio"],
                 datos["salario_1ra"], datos["desc_1ra"],
                 datos["salario_2da"], datos["desc_2da"],
                 datos["pagado"], datos["forma_pago"], datos["codigo_pago"],
                 textos[0], textos[1],
                 conceptos[0], conceptos[1], conceptos[2],
                 conceptos[3], conceptos[4],
                 ahora_str(),
                 usuario["id"] if usuario else None,
                 requiere_rev,
                 existente["id"])
            )
            datos_auditoria = dict(datos)
            datos_auditoria.pop("pago_id", None)
            registrar_auditoria("UPDATE", usuario, "pagos", existente["id"],
                                registro_uuid=existente["uuid"],
                                datos_anteriores=dict(existente),
                                datos_nuevos=datos_auditoria,
                                ip_cliente=ip_cliente)
            return True, "Registro actualizado."
        else:
            u = nuevo_uuid()
            conceptos = [
                float(datos.get(campo) or 0) for campo in CAMPOS_IMPORTES_CONCEPTO
            ]
            textos = [
                datos.get(campo) for campo in CAMPOS_TEXTO_CONCEPTO
            ]
            rid = execute(
                """INSERT INTO pagos
                   (uuid, militante_id, salario_1ra, desc_1ra, salario_2da, desc_2da,
                    pagado, forma_pago, codigo_pago,
                    causa_no_cotiza, meses_atrasados,
                    importe_atraso, importe_diferencia, importe_devolucion,
                    importe_donacion, importe_adelanto,
                    mes, anio, registrado_por, sincronizado)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                           ?, ?, ?, 0)""",
                (u, datos["militante_id"], datos["salario_1ra"], datos["desc_1ra"],
                 datos["salario_2da"], datos["desc_2da"],
                 datos["pagado"], datos["forma_pago"], datos["codigo_pago"],
                 textos[0], textos[1],
                 conceptos[0], conceptos[1], conceptos[2],
                 conceptos[3], conceptos[4],
                 datos["mes"], datos["anio"],
                 usuario["id"] if usuario else None)
            )
            datos_auditoria = dict(datos)
            datos_auditoria.pop("pago_id", None)
            registrar_auditoria("INSERT", usuario, "pagos", rid,
                                registro_uuid=u, datos_nuevos=datos_auditoria,
                                ip_cliente=ip_cliente)
            return True, "Registro guardado."
    except Exception as e:
        return False, f"Error al guardar: {e}"


def registrar_pagos_nucleo(
    nucleo: str,
    militante_ids,
    datos_base: dict,
    usuario: dict = None,
    actualizar_existentes: bool = False,
    ip_cliente: str = None,
) -> dict:
    """
    Registra la misma cotización para varios militantes de un núcleo.

    - Solo acepta militantes activos que pertenezcan al núcleo indicado.
    - Por defecto omite los registros que ya existen para el período.
    - Si ``actualizar_existentes`` es True, actualiza los registros
      existentes en lugar de omitirlos.
    - Devuelve un resumen con creados, actualizados, omitidos y errores.
    """
    resultado = {
        "creados": 0,
        "actualizados": 0,
        "omitidos": 0,
        "errores": [],
    }

    nucleo = (nucleo or "").strip()
    if not nucleo:
        resultado["errores"].append(("", "Seleccione un núcleo."))
        return resultado

    if (usuario and usuario.get("rol") == SECRETARIO_NUCLEO
            and (usuario.get("nucleo_dirige") or "").strip() != nucleo):
        resultado["errores"].append(
            ("", "Solo puede registrar cotizaciones de su núcleo.")
        )
        return resultado

    try:
        ids = [int(x) for x in (militante_ids or [])]
    except (TypeError, ValueError):
        resultado["errores"].append(("", "Selección de militantes inválida."))
        return resultado

    if not ids:
        resultado["errores"].append(("", "Seleccione al menos un militante."))
        return resultado

    filas = fetch_all(
        "SELECT id, nombre, clave_nucleo FROM militantes "
        "WHERE clave_nucleo = ? AND activo = 1",
        (nucleo,),
    )
    activos = {int(f["id"]): dict(f) for f in filas}

    mes = str(datos_base.get("mes") or "")
    try:
        anio = int(datos_base.get("anio"))
    except (TypeError, ValueError):
        resultado["errores"].append(("", "Período inválido."))
        return resultado

    for militante_id in ids:
        militante = activos.get(militante_id)
        if not militante:
            resultado["errores"].append(
                (str(militante_id),
                 "No pertenece al núcleo o está inactivo.")
            )
            continue

        existente = obtener_pago(militante_id, mes, anio)
        if existente and not actualizar_existentes:
            resultado["omitidos"] += 1
            continue

        datos = dict(datos_base)
        datos["militante_id"] = militante_id
        datos["mes"] = mes
        datos["anio"] = anio
        datos["pago_id"] = (
            existente["id"]
            if existente and actualizar_existentes
            else None
        )

        ok, mensaje = guardar_pago(datos, usuario, ip_cliente)
        if not ok:
            resultado["errores"].append((militante["nombre"], mensaje))
        elif existente and actualizar_existentes:
            resultado["actualizados"] += 1
        else:
            resultado["creados"] += 1

    return resultado


def contar_cambios_pendientes() -> int:
    """Cuenta registros locales no sincronizados (para avisar al cerrar)."""
    row = fetch_one("SELECT COUNT(*) as n FROM pagos WHERE sincronizado = 0")
    return row["n"] if row else 0

def _filtro_estado_sql(filtro_estado: str) -> tuple[str, list]:
    if not filtro_estado or filtro_estado == FILTRO_ESTADO_TODOS:
        return "", []
    if filtro_estado == FILTRO_ESTADO_ACTIVOS:
        return " AND m.activo = 1", []
    return (
        " AND COALESCE(e.nombre, CASE WHEN m.activo = 1 "
        "THEN 'Activo' ELSE 'Desactivado' END) = ?",
        [filtro_estado],
    )


def contar_militantes(filtro_nucleo: str = None, busqueda: str = None,
                      filtro_estado: str = FILTRO_ESTADO_ACTIVOS) -> int:
    sql = ("SELECT COUNT(*) as n FROM militantes m "
           "LEFT JOIN estados_militantes e ON e.id = m.estado_id WHERE 1=1")
    params = []
    condicion, valores = _filtro_estado_sql(filtro_estado)
    sql += condicion
    params.extend(valores)
    if filtro_nucleo and filtro_nucleo != "Todos":
        sql += " AND m.clave_nucleo = ?"
        params.append(filtro_nucleo)
    if busqueda:
        sql += " AND (m.nombre LIKE ? OR m.ci LIKE ?)"
        params.extend([f"%{busqueda}%", f"%{busqueda}%"])
    row = fetch_one(sql, tuple(params))
    return row["n"] if row else 0


def listar_militantes_paginado(filtro_nucleo: str, busqueda: str,
                                offset: int, limite: int,
                                filtro_estado: str = FILTRO_ESTADO_ACTIVOS
                                ) -> list[dict]:
    sql = ("SELECT m.*, "
           "COALESCE(e.nombre, CASE WHEN m.activo = 1 "
           "THEN 'Activo' ELSE 'Desactivado' END) AS estado_nombre "
           "FROM militantes m "
           "LEFT JOIN estados_militantes e ON e.id = m.estado_id WHERE 1=1")
    params = []
    condicion, valores = _filtro_estado_sql(filtro_estado)
    sql += condicion
    params.extend(valores)
    if filtro_nucleo and filtro_nucleo != "Todos":
        sql += " AND m.clave_nucleo = ?"
        params.append(filtro_nucleo)
    if busqueda:
        sql += " AND (m.nombre LIKE ? OR m.ci LIKE ?)"
        params.extend([f"%{busqueda}%", f"%{busqueda}%"])
    sql += " ORDER BY m.nombre LIMIT ? OFFSET ?"
    params.extend([limite, offset])
    return [dict(r) for r in fetch_all(sql, tuple(params))]


def actualizar_militante(militante_id: int, ci: str, nombre: str,
                         clave_nucleo: str, usuario: dict = None,
                         estado: str = None):
    # Verificar que la CI no esté en otro militante
    existente = fetch_one(
        "SELECT id FROM militantes WHERE ci = ? AND id != ?",
        (ci, militante_id)
    )
    if existente:
        return False, "Ya existe otro militante con esa CI."

    anterior = fetch_one("SELECT * FROM militantes WHERE id = ?", (militante_id,))
    if not anterior:
        return False, "Militante no encontrado."

    if estado is not None:
        estado_row = obtener_estado_militante(nombre=estado)
        if not estado_row:
            return False, "El estado seleccionado no existe."
    else:
        estado_row = obtener_estado_militante(estado_id=anterior["estado_id"])
        if not estado_row:
            estado_row = _estado_para_activo(anterior["activo"])
    if not estado_row:
        return False, "No se pudo determinar el estado del militante."

    try:
        execute(
            """UPDATE militantes
               SET ci = ?, nombre = ?, clave_nucleo = ?,
                   activo = ?, estado_id = ?
               WHERE id = ?""",
            (ci, nombre, clave_nucleo, estado_row["es_activo"],
             estado_row["id"], militante_id)
        )
        registrar_auditoria(
            "UPDATE", usuario, "militantes", militante_id,
            datos_anteriores=dict(anterior),
            datos_nuevos={"ci": ci, "nombre": nombre, "nucleo": clave_nucleo,
                          "estado": estado_row["nombre"]},
        )
        return True, "Militante actualizado."
    except Exception as e:
        return False, f"Error: {e}"


def contar_pagos_de_militante(militante_id: int) -> int:
    row = fetch_one(
        "SELECT COUNT(*) as n FROM pagos WHERE militante_id = ?",
        (militante_id,)
    )
    return row["n"] if row else 0