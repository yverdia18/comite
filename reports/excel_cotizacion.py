"""
reports/excel_cotizacion.py
Generación de los reportes de cotización en Excel con openpyxl.
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.pagebreak import Break

from reports.cotizacion import (
    NOTA_REGISTRO,
    bloques_periodos,
    recortar_bloque,
    texto_tarifas_cuota,
)

AZUL = "1F3864"
AZUL_MEDIO = "2E5496"
AZUL_CLARO = "DBE5F1"
AZUL_SUAVE = "EEF3FA"
GRIS_BORDE = "9AA8B8"
GRIS_FILA = "F7F9FC"
GRIS_TOTAL = "D9E2F3"
VERDE_SUAVE = "EAF3E6"
AMARILLO_SUAVE = "FFF4D6"
TEXTO_GRIS = "666666"

_BORDE = Border(
    left=Side(style="thin", color=GRIS_BORDE),
    right=Side(style="thin", color=GRIS_BORDE),
    top=Side(style="thin", color=GRIS_BORDE),
    bottom=Side(style="thin", color=GRIS_BORDE),
)
_SIN_BORDE = Border()


def _fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def _num(valor) -> float:
    try:
        return round(float(valor or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def _celda(ws, fila: int, columna: int, valor=None, *,
           negrita=False, tam=10, color="000000", fondo=None,
           alineacion="left", borde=True, wrap=False, formato=None):
    celda = ws.cell(row=fila, column=columna, value=valor)
    celda.font = Font(name="Calibri", size=tam, bold=negrita, color=color)
    celda.alignment = Alignment(
        horizontal=alineacion, vertical="center", wrap_text=wrap
    )
    if fondo:
        celda.fill = _fill(fondo)
    if borde:
        celda.border = _BORDE
    if formato:
        celda.number_format = formato
    return celda


def _combinar(ws, fila1, col1, fila2, col2, valor=None, **kwargs):
    ws.merge_cells(
        start_row=fila1, start_column=col1, end_row=fila2, end_column=col2
    )
    return _celda(ws, fila1, col1, valor, **kwargs)


def _titulo_documento(ws, datos: dict, columnas: int, subtitulo: str,
                      titulo: str = None, subtitulo_alineacion: str = "center"):
    ultima = get_column_letter(columnas)
    _combinar(
        ws, 1, 1, 1, columnas, datos["entidad"].upper(),
        negrita=True, tam=10, color=AZUL, alineacion="center", borde=False,
    )
    _combinar(
        ws, 2, 1, 2, columnas, (titulo or datos["titulo"]).upper(),
        negrita=True, tam=15, color=AZUL, alineacion="center", borde=False,
    )
    _combinar(
        ws, 3, 1, 3, columnas, subtitulo,
        tam=10, color=TEXTO_GRIS, alineacion=subtitulo_alineacion, borde=False,
    )
    for columna in range(1, columnas + 1):
        ws.cell(row=4, column=columna).border = Border(
            top=Side(style="medium", color=AZUL_MEDIO)
        )
    ws.row_dimensions[1].height = 16
    ws.row_dimensions[2].height = 24
    ws.row_dimensions[3].height = 16
    ws.row_dimensions[4].height = 6
    return 5


def _configurar_impresion(ws, horizontal=True, repetir=None, datos=None):
    ws.page_setup.orientation = "landscape" if horizontal else "portrait"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    if repetir:
        ws.print_title_rows = repetir
    if datos:
        ws.oddFooter.left.text = f"Generado: {datos['generado']}"
        ws.oddFooter.left.size = 8
        ws.oddFooter.right.text = "Página &P de &N"
        ws.oddFooter.right.size = 8
    ws.sheet_view.showGridLines = False


# ============================================================
# MODELO NO. 1
# ============================================================

def _anchos_registro(ws, periodos: int):
    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 34
    for indice in range(periodos * 3):
        ws.column_dimensions[get_column_letter(4 + indice)].width = 13


def _borde_rango(ws, fila1: int, col1: int, fila2: int, col2: int):
    for fila in range(fila1, fila2 + 1):
        for columna in range(col1, col2 + 1):
            ws.cell(row=fila, column=columna).border = _BORDE


def _encabezado_bloque(ws, fila: int, periodos: list[dict]) -> int:
    for columna, titulo in (
        (1, "No."), (2, "CI"), (3, "Nombre y apellidos"),
    ):
        _combinar(
            ws, fila, columna, fila + 2, columna, titulo,
            negrita=True, tam=8, color=AZUL, fondo=AZUL_CLARO,
            alineacion="center", wrap=True,
        )
        _borde_rango(ws, fila, columna, fila + 2, columna)

    for indice, periodo in enumerate(periodos):
        columna = 4 + indice * 3
        _combinar(
            ws, fila, columna, fila, columna + 2,
            f"MES: {periodo['mes'].upper()} {periodo['anio']}",
            negrita=True, tam=8, color=AZUL, fondo=AZUL_CLARO,
            alineacion="left",
        )
        _borde_rango(ws, fila, columna, fila, columna + 2)
        _combinar(
            ws, fila + 1, columna, fila + 2, columna,
            "INGRESOS",
            negrita=True, tam=7, color=AZUL, fondo=AZUL_SUAVE,
            alineacion="center", wrap=True,
        )
        _borde_rango(ws, fila + 1, columna, fila + 2, columna)
        _combinar(
            ws, fila + 1, columna + 1, fila + 1, columna + 2,
            "CUOTA",
            negrita=True, tam=7, color=AZUL, fondo=AZUL_SUAVE,
            alineacion="center", wrap=True,
        )
        _borde_rango(ws, fila + 1, columna + 1, fila + 1, columna + 2)
        _celda(
            ws, fila + 2, columna + 1, "MES",
            negrita=True, tam=7, color=AZUL, fondo=AZUL_SUAVE,
            alineacion="center", wrap=True,
        )
        _celda(
            ws, fila + 2, columna + 2, "ATR.",
            negrita=True, tam=7, color=AZUL, fondo=AZUL_SUAVE,
            alineacion="center", wrap=True,
        )
        _borde_rango(ws, fila + 2, columna + 1, fila + 2, columna + 2)

    ws.row_dimensions[fila].height = 17
    ws.row_dimensions[fila + 1].height = 14
    ws.row_dimensions[fila + 2].height = 14
    return fila + 3


def _escribir_bloque_registro(ws, fila: int, bloque: dict,
                              periodos: list[dict], columnas: int) -> int:
    _combinar(
        ws, fila, 1, fila, columnas, f"NÚCLEO: {bloque['nombre']}",
        negrita=True, tam=10, color="FFFFFF", fondo=AZUL_MEDIO,
        alineacion="left",
    )
    ws.row_dimensions[fila].height = 18
    fila += 1

    fila = _encabezado_bloque(ws, fila, periodos)

    for indice, militante in enumerate(bloque["filas"], start=1):
        _celda(ws, fila, 1, indice, tam=8, alineacion="center")
        _celda(ws, fila, 2, militante["ci"], tam=8, alineacion="center")
        nombre = militante["nombre"]
        if not militante.get("activo", True):
            nombre += " (Inactivo)"
        _celda(ws, fila, 3, nombre, tam=8, alineacion="left")
        columna = 4
        for valor in militante["periodos"]:
            for clave, formato in (
                ("ingresos", '"$ "#,##0.00'),
                ("mes", '"$ "#,##0'),
                ("atraso", '"$ "#,##0'),
            ):
                _celda(
                    ws, fila, columna, _num(valor[clave]), tam=8,
                    alineacion="right", formato=formato,
                )
                columna += 1
        if indice % 2 == 0:
            for col in range(1, columnas + 1):
                ws.cell(row=fila, column=col).fill = _fill(GRIS_FILA)
        ws.row_dimensions[fila].height = 12.5
        fila += 1

    _combinar(
        ws, fila, 1, fila, 3, "TOTAL DEL NÚCLEO",
        negrita=True, tam=8, fondo=GRIS_TOTAL, alineacion="right",
    )
    columna = 4
    for total in bloque["totales"]:
        for clave, formato in (
            ("ingresos", '"$ "#,##0.00'),
            ("mes", '"$ "#,##0'),
            ("atraso", '"$ "#,##0'),
        ):
            _celda(
                ws, fila, columna, _num(total[clave]), negrita=True,
                tam=8, fondo=GRIS_TOTAL, alineacion="right",
                formato=formato,
            )
            columna += 1
    ws.row_dimensions[fila].height = 13
    fila += 1

    _combinar(
        ws, fila, 1, fila, 3, "EFECTIVO",
        negrita=True, tam=8, fondo=VERDE_SUAVE, alineacion="right",
    )
    columna = 4
    for valor in bloque["efectivo"]:
        _celda(ws, fila, columna, None, tam=8, fondo=VERDE_SUAVE,
               alineacion="right")
        columna += 1
        _celda(
            ws, fila, columna, _num(valor["mes"]), negrita=True,
            tam=8, fondo=VERDE_SUAVE, alineacion="right",
            formato='"$ "#,##0',
        )
        columna += 1
        _celda(
            ws, fila, columna, _num(valor["atraso"]), negrita=True,
            tam=8, fondo=VERDE_SUAVE, alineacion="right",
            formato='"$ "#,##0',
        )
        columna += 1
    ws.row_dimensions[fila].height = 13
    fila += 1

    _combinar(
        ws, fila, 1, fila, 3, "TRANSFERENCIA",
        negrita=True, tam=8, fondo=AMARILLO_SUAVE, alineacion="right",
    )
    columna = 4
    for valor in bloque["transferencia"]:
        _celda(ws, fila, columna, None, tam=8, fondo=AMARILLO_SUAVE,
               alineacion="right")
        columna += 1
        _celda(
            ws, fila, columna, _num(valor["mes"]), negrita=True,
            tam=8, fondo=AMARILLO_SUAVE, alineacion="right",
            formato='"$ "#,##0',
        )
        columna += 1
        _celda(
            ws, fila, columna, _num(valor["atraso"]), negrita=True,
            tam=8, fondo=AMARILLO_SUAVE, alineacion="right",
            formato='"$ "#,##0',
        )
        columna += 1
    ws.row_dimensions[fila].height = 13
    fila += 1

    _combinar(
        ws, fila, 1, fila, columnas, NOTA_REGISTRO,
        tam=7, color=TEXTO_GRIS, alineacion="left", borde=False, wrap=True,
    )
    ws.row_dimensions[fila].height = 20
    fila += 1
    _combinar(
        ws, fila, 1, fila, columnas, texto_tarifas_cuota(),
        tam=7, color=TEXTO_GRIS, alineacion="left", borde=False, wrap=True,
    )
    ws.row_dimensions[fila].height = 60
    fila += 2
    return fila


def _escribir_resumen_nucleos(ws, fila: int, bloques: list[dict],
                              columnas: int, titulo: str) -> int:
    _combinar(
        ws, fila, 1, fila, columnas, titulo,
        negrita=True, tam=10, color=AZUL, borde=False,
    )
    fila += 1
    encabezados = [
        "No.", "Núcleo", "Militantes", "Efectivo",
        "Transferencia", "Total cobrado",
    ]
    for columna, titulo_col in enumerate(encabezados, start=1):
        _celda(
            ws, fila, columna, titulo_col, negrita=True, tam=8,
            color=AZUL, fondo=AZUL_CLARO, alineacion="center",
        )
    fila += 1

    total_efectivo = 0.0
    total_transferencia = 0.0
    total_militantes = 0
    for indice, bloque in enumerate(bloques, start=1):
        efectivo = sum(v["mes"] + v["atraso"] for v in bloque["efectivo"])
        transferencia = sum(
            v["mes"] + v["atraso"] for v in bloque["transferencia"]
        )
        total = efectivo + transferencia
        total_efectivo += efectivo
        total_transferencia += transferencia
        total_militantes += len(bloque["filas"])
        _celda(ws, fila, 1, indice, tam=8, alineacion="center")
        _celda(ws, fila, 2, bloque["nombre"], tam=8)
        _celda(ws, fila, 3, len(bloque["filas"]), tam=8, alineacion="center")
        _celda(ws, fila, 4, _num(efectivo), tam=8, alineacion="right",
               formato='"$ "#,##0')
        _celda(ws, fila, 5, _num(transferencia), tam=8, alineacion="right",
               formato='"$ "#,##0')
        _celda(ws, fila, 6, _num(total), tam=8, alineacion="right",
               formato='"$ "#,##0')
        fila += 1

    _combinar(ws, fila, 1, fila, 2, "TOTAL GENERAL", negrita=True,
              tam=8, fondo=GRIS_TOTAL, alineacion="right")
    _celda(ws, fila, 3, total_militantes, negrita=True, tam=8,
           fondo=GRIS_TOTAL, alineacion="center")
    _celda(ws, fila, 4, _num(total_efectivo), negrita=True, tam=8,
           fondo=GRIS_TOTAL, alineacion="right", formato='"$ "#,##0')
    _celda(ws, fila, 5, _num(total_transferencia), negrita=True, tam=8,
           fondo=GRIS_TOTAL, alineacion="right", formato='"$ "#,##0')
    _celda(ws, fila, 6, _num(total_efectivo + total_transferencia),
           negrita=True, tam=8, fondo=GRIS_TOTAL, alineacion="right",
           formato='"$ "#,##0')
    return fila


def _hoja_registro(ws, datos: dict, periodos: list[dict],
                   inicio: int, fin: int):
    columnas = 3 + len(periodos) * 3
    _anchos_registro(ws, len(periodos))

    subtitulo = (
        f"{datos['modelo']} · Período: {periodos[0]['etiqueta']} al "
        f"{periodos[-1]['etiqueta']}"
    )
    fila = _titulo_documento(
        ws, datos, columnas, subtitulo, subtitulo_alineacion="right"
    )
    fila += 1

    bloques = [
        recortar_bloque(bloque, inicio, fin)
        for bloque in datos["nucleos"]
    ]
    for indice, bloque in enumerate(bloques):
        if indice:
            ws.row_breaks.append(Break(id=fila - 1))
        fila = _escribir_bloque_registro(
            ws, fila, bloque, periodos, columnas
        )

    if len(bloques) > 1:
        ws.row_breaks.append(Break(id=fila - 1))
        fila += 1
        fila = _escribir_resumen_nucleos(
            ws, fila, bloques, columnas,
            "RESUMEN DEL PERÍODO" if datos.get("anio_completo")
            else "RESUMEN GENERAL POR NÚCLEO",
        )


def _nombre_hoja_registro(datos: dict, periodos: list[dict]) -> str:
    if datos.get("anio_completo"):
        return f"{periodos[0]['mes']} a {periodos[-1]['mes']}"
    return "Registro de Cotización"


def generar_excel_registro(datos: dict, ruta) -> Path:
    """Genera el libro Excel del Registro de Cotización por Núcleo."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    paginas = bloques_periodos(datos)
    for indice, (inicio, fin, periodos) in enumerate(paginas):
        ws = wb.active if indice == 0 else wb.create_sheet()
        ws.title = _nombre_hoja_registro(datos, periodos)
        _hoja_registro(ws, datos, periodos, inicio, fin)
        _configurar_impresion(ws, horizontal=True, repetir="1:5", datos=datos)
        ws.freeze_panes = "A6"

    wb.save(ruta)
    return ruta


# ============================================================
# MODELO NO. 2
# ============================================================

def _hoja_resumen(ws, datos: dict):
    columnas = 13
    periodo = datos["periodo"]["etiqueta"]
    nucleo_txt = (
        f"Núcleo: {datos['nucleo_filtrado']}"
        if datos["nucleo_filtrado"] else "Todos los núcleos"
    )
    fila = _titulo_documento(
        ws, datos, columnas,
        f"{datos['modelo']} · {periodo} · {nucleo_txt}",
    )
    ws.column_dimensions["A"].width = 6
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 10
    ws.column_dimensions["D"].width = 10
    ws.column_dimensions["E"].width = 10
    for columna in range(6, 14):
        ws.column_dimensions[get_column_letter(columna)].width = 13

    resumen = datos["resumen"]
    pares = [
        ("Total de núcleos", resumen["total_nucleos"],
         "Núcleos que cotizaron", resumen["nucleos_cotizaron"]),
        ("Militantes", resumen["militantes_total"],
         "Militantes que cotizaron", resumen["militantes_cotizaron"]),
        ("Militantes que no cotizaron", resumen["militantes_no_cotizaron"],
         "Porcentaje de cotización", f"{resumen['porcentaje']:.1f} %"),
    ]
    for etiqueta1, valor1, etiqueta2, valor2 in pares:
        _celda(ws, fila, 1, etiqueta1, negrita=True, tam=9, color=AZUL,
               fondo=AZUL_SUAVE, wrap=True)
        ws.merge_cells(
            start_row=fila, start_column=1, end_row=fila, end_column=2
        )
        _celda(ws, fila, 3, valor1, negrita=True, tam=10,
               alineacion="center")
        ws.merge_cells(
            start_row=fila, start_column=3, end_row=fila, end_column=4
        )
        _celda(ws, fila, 5, etiqueta2, negrita=True, tam=9, color=AZUL,
               fondo=AZUL_SUAVE, wrap=True)
        ws.merge_cells(
            start_row=fila, start_column=5, end_row=fila, end_column=7
        )
        _celda(ws, fila, 8, valor2, negrita=True, tam=10,
               alineacion="center")
        ws.merge_cells(
            start_row=fila, start_column=8, end_row=fila, end_column=9
        )
        fila += 1

    fila += 1
    _combinar(
        ws, fila, 1, fila, columnas, "LIQUIDACIÓN POR NÚCLEO",
        negrita=True, tam=10, color=AZUL, borde=False,
    )
    fila += 1
    encabezados = [
        "No.", "Núcleo", "Militantes", "Cotizaron", "No cotizaron",
        "Cuota del mes", "Atrasos", "Dif. salariales", "Devoluciones",
        "Donaciones", "Adelantos", "Subtotal", "Total",
    ]
    for columna, titulo in enumerate(encabezados, start=1):
        _celda(ws, fila, columna, titulo, negrita=True, tam=8, color=AZUL,
               fondo=AZUL_CLARO, alineacion="center", wrap=True)
    ws.row_dimensions[fila].height = 30
    fila += 1

    for indice, nucleo in enumerate(datos["nucleos"], start=1):
        _celda(ws, fila, 1, indice, tam=8, alineacion="center")
        _celda(ws, fila, 2, nucleo["nombre"], tam=8)
        _celda(ws, fila, 3, nucleo["militantes"], tam=8, alineacion="center")
        _celda(ws, fila, 4, nucleo["cotizaron"], tam=8, alineacion="center")
        _celda(ws, fila, 5, nucleo["no_cotizaron"], tam=8, alineacion="center")
        for columna, clave in enumerate(
            ("cuota_mes", "atrasos", "diferencias", "devoluciones",
             "donaciones", "adelantos", "subtotal", "total"),
            start=6,
        ):
            _celda(ws, fila, columna, _num(nucleo[clave]), tam=8,
                   alineacion="right", formato="#,##0.00")
        if indice % 2 == 0:
            for col in range(1, columnas + 1):
                ws.cell(row=fila, column=col).fill = _fill(GRIS_FILA)
        fila += 1

    total = datos["totales"]
    _combinar(ws, fila, 1, fila, 2, "TOTAL GENERAL", negrita=True, tam=8,
              fondo=GRIS_TOTAL, alineacion="right")
    _celda(ws, fila, 3, total["militantes"], negrita=True, tam=8,
           fondo=GRIS_TOTAL, alineacion="center")
    _celda(ws, fila, 4, total["cotizaron"], negrita=True, tam=8,
           fondo=GRIS_TOTAL, alineacion="center")
    _celda(ws, fila, 5, total["no_cotizaron"], negrita=True, tam=8,
           fondo=GRIS_TOTAL, alineacion="center")
    for columna, clave in enumerate(
        ("cuota_mes", "atrasos", "diferencias", "devoluciones",
         "donaciones", "adelantos", "subtotal", "total"),
        start=6,
    ):
        _celda(ws, fila, columna, _num(total[clave]), negrita=True, tam=8,
               fondo=GRIS_TOTAL, alineacion="right", formato="#,##0.00")
    fila += 2

    _combinar(
        ws, fila, 1, fila, columnas,
        "Subtotal = Cuota del mes + Atrasos + Diferencias salariales. "
        "Total = Subtotal - Devoluciones + Donaciones + Adelantos.",
        tam=8, color=TEXTO_GRIS, borde=False,
    )
    fila += 1
    _combinar(
        ws, fila, 1, fila, columnas,
        f"Cobro por forma de pago: Efectivo "
        f"${datos['totales']['efectivo']:,.2f} · Transferencia "
        f"${datos['totales']['transferencia']:,.2f}.",
        tam=8, color=TEXTO_GRIS, borde=False,
    )
    fila += 3

    firmas = [
        ("Secretario/a de Núcleo", 1, 3),
        ("Coordinador/a de Cotización", 5, 7),
        ("Secretario/a de Comité", 9, 11),
    ]
    for titulo, col1, col2 in firmas:
        _combinar(
            ws, fila, col1, fila, col2,
            "_______________________________",
            tam=9, alineacion="center", borde=False,
        )
        _combinar(
            ws, fila + 1, col1, fila + 1, col2,
            titulo, negrita=True, tam=9, alineacion="center", borde=False,
        )
        _combinar(
            ws, fila + 2, col1, fila + 2, col2,
            "Nombre y firma", tam=8, color=TEXTO_GRIS,
            alineacion="center", borde=False,
        )
    _combinar(
        ws, fila + 4, 1, fila + 4, columnas,
        f"Fecha: ____ / ____ / ________     Liquidación de {periodo}",
        tam=8, color=TEXTO_GRIS, borde=False, alineacion="center",
    )


def _hoja_anexo(ws, datos: dict, tipo: str, anexo: dict):
    periodo = datos["periodo"]["etiqueta"]
    nucleo_txt = (
        f"Núcleo: {datos['nucleo_filtrado']}"
        if datos["nucleo_filtrado"] else "Todos los núcleos"
    )
    if tipo == "1":
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo",
                       "Cuota", "Forma de pago", "Código"]
        anchos = [6, 16, 36, 24, 12, 18, 20]
    elif tipo == "2":
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo", "Causa"]
        anchos = [6, 16, 36, 24, 52]
    elif tipo == "3":
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo",
                       "Meses atrasados", "Importe"]
        anchos = [6, 16, 36, 24, 34, 14]
    elif tipo in ("4", "6"):
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo", "Importe"]
        anchos = [6, 16, 40, 26, 14]
    else:
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo",
                       "Devolución", "Donación"]
        anchos = [6, 16, 36, 24, 15, 15]

    for indice, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(indice)].width = ancho

    fila = _titulo_documento(
        ws, datos, len(encabezados),
        f"{periodo} · {nucleo_txt} · Anexo {tipo} de 6",
        titulo=anexo["titulo"],
    )
    for columna, titulo in enumerate(encabezados, start=1):
        _celda(ws, fila, columna, titulo, negrita=True, tam=9, color=AZUL,
               fondo=AZUL_CLARO, alineacion="center", wrap=True)
    ws.row_dimensions[fila].height = 24
    fila += 1

    if not anexo["filas"]:
        _combinar(
            ws, fila, 1, fila, len(encabezados),
            "Sin datos en este período.", tam=9, color=TEXTO_GRIS,
            alineacion="center",
        )
        return

    for indice, registro in enumerate(anexo["filas"], start=1):
        _celda(ws, fila, 1, indice, tam=9, alineacion="center")
        _celda(ws, fila, 2, registro["ci"], tam=9, alineacion="center")
        _celda(ws, fila, 3, registro["nombre"], tam=9)
        _celda(ws, fila, 4, registro["nucleo"], tam=9)
        if tipo == "1":
            _celda(ws, fila, 5, _num(registro["cuota"]), tam=9,
                   alineacion="right", formato="#,##0.00")
            _celda(ws, fila, 6, registro["forma_pago"].capitalize(), tam=9,
                   alineacion="center")
            _celda(ws, fila, 7, registro["codigo_pago"], tam=9,
                   alineacion="center")
        elif tipo == "2":
            _celda(ws, fila, 5, registro["causa"] or "No especificada",
                   tam=9, wrap=True)
        elif tipo == "3":
            _celda(ws, fila, 5, registro["meses_atrasados"] or "-",
                   tam=9, wrap=True)
            _celda(ws, fila, 6, _num(registro["importe"]), tam=9,
                   alineacion="right", formato="#,##0.00")
        elif tipo in ("4", "6"):
            _celda(ws, fila, 5, _num(registro["importe"]), tam=9,
                   alineacion="right", formato="#,##0.00")
        else:
            _celda(ws, fila, 5, _num(registro["devolucion"]), tam=9,
                   alineacion="right", formato="#,##0.00")
            _celda(ws, fila, 6, _num(registro["donacion"]), tam=9,
                   alineacion="right", formato="#,##0.00")
        if indice % 2 == 0:
            for col in range(1, len(encabezados) + 1):
                ws.cell(row=fila, column=col).fill = _fill(GRIS_FILA)
        fila += 1

    if tipo == "2":
        texto = f"Total de militantes que no cotizaron: {len(anexo['filas'])}"
    elif tipo == "5":
        devoluciones = sum(f["devolucion"] for f in anexo["filas"])
        donaciones = sum(f["donacion"] for f in anexo["filas"])
        texto = (
            f"Devoluciones: ${devoluciones:,.2f} · "
            f"Donaciones: ${donaciones:,.2f} · Neto: ${anexo['total']:,.2f}"
        )
    else:
        texto = f"Total: ${anexo['total']:,.2f}"
    _combinar(
        ws, fila, 1, fila, len(encabezados), texto,
        negrita=True, tam=9, color=AZUL, fondo=GRIS_TOTAL,
        alineacion="right",
    )


def generar_excel_resumen(datos: dict, ruta) -> Path:
    """Genera el libro Excel del Resumen Mensual y Liquidación."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Resumen y Liquidación"
    _hoja_resumen(ws, datos)
    _configurar_impresion(ws, horizontal=False, repetir="1:5", datos=datos)
    ws.freeze_panes = "A10"

    for tipo in ("1", "2", "3", "4", "5", "6"):
        anexo = datos["anexos"][tipo]
        hoja = wb.create_sheet(f"Anexo {tipo}")
        _hoja_anexo(hoja, datos, tipo, anexo)
        _configurar_impresion(hoja, horizontal=True, repetir="1:5", datos=datos)
        hoja.freeze_panes = "A6"

    wb.save(ruta)
    return ruta
