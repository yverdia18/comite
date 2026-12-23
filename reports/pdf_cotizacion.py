"""
reports/pdf_cotizacion.py
Generación de los reportes de cotización en PDF con reportlab.
"""
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from reports.cotizacion import (
    NOTA_REGISTRO,
    bloques_periodos,
    recortar_bloque,
    texto_tarifas_cuota,
)

AZUL = colors.HexColor("#1f3864")
AZUL_MEDIO = colors.HexColor("#2e5496")
AZUL_CLARO = colors.HexColor("#dbe5f1")
AZUL_SUAVE = colors.HexColor("#eef3fa")
GRIS_BORDE = colors.HexColor("#9aa8b8")
GRIS_TEXTO = colors.HexColor("#666666")
GRIS_FILA = colors.HexColor("#f7f9fc")
GRIS_TOTAL = colors.HexColor("#d9e2f3")
VERDE_SUAVE = colors.HexColor("#eaf3e6")
AMARILLO_SUAVE = colors.HexColor("#fff4d6")


# ============================================================
# ESTILOS
# ============================================================

ESTILO_ORG = ParagraphStyle(
    "org", fontName="Helvetica-Bold", fontSize=9, leading=11,
    alignment=1, textColor=AZUL, spaceAfter=2,
)
ESTILO_TITULO = ParagraphStyle(
    "titulo", fontName="Helvetica-Bold", fontSize=15, leading=18,
    alignment=1, textColor=AZUL, spaceBefore=2, spaceAfter=2,
)
ESTILO_SUBTITULO = ParagraphStyle(
    "subtitulo", fontName="Helvetica", fontSize=8.5, leading=10,
    alignment=1, textColor=GRIS_TEXTO, spaceAfter=6,
)
ESTILO_SUBTITULO_DER = ParagraphStyle(
    "subtitulo_der", fontName="Helvetica", fontSize=8.5, leading=10,
    alignment=2, textColor=GRIS_TEXTO, spaceAfter=6,
)
ESTILO_SECCION = ParagraphStyle(
    "seccion", fontName="Helvetica-Bold", fontSize=9.5, leading=11,
    textColor=AZUL, spaceBefore=8, spaceAfter=4,
)
ESTILO_NUCLEO = ParagraphStyle(
    "nucleo", fontName="Helvetica-Bold", fontSize=9, leading=11,
    textColor=AZUL, spaceBefore=2, spaceAfter=3,
)
ESTILO_NOTA = ParagraphStyle(
    "nota", fontName="Helvetica-Oblique", fontSize=5.8, leading=6.9,
    textColor=GRIS_TEXTO, spaceBefore=2, spaceAfter=1,
)
ESTILO_CELDA = ParagraphStyle(
    "celda", fontName="Helvetica", fontSize=5.6, leading=6.5,
    textColor=colors.black,
)
ESTILO_CELDA_B = ParagraphStyle(
    "celda_b", fontName="Helvetica-Bold", fontSize=5.6, leading=6.5,
    textColor=colors.black,
)
ESTILO_CELDA_C = ParagraphStyle(
    "celda_c", fontName="Helvetica", fontSize=5.6, leading=6.5,
    textColor=colors.black, alignment=1,
)
ESTILO_MES = ParagraphStyle(
    "mes", fontName="Helvetica-Bold", fontSize=5.8, leading=6.6,
    alignment=0, textColor=AZUL, leftIndent=2,
)
ESTILO_SUB = ParagraphStyle(
    "sub", fontName="Helvetica-Bold", fontSize=4.2, leading=5.0,
    alignment=1, textColor=AZUL,
)
ESTILO_TOTAL_CELDA = ParagraphStyle(
    "total_celda", fontName="Helvetica-Bold", fontSize=5.8, leading=6.6,
    alignment=1, textColor=colors.black,
)
ESTILO_TOTAL_NOMBRE = ParagraphStyle(
    "total_nombre", fontName="Helvetica-Bold", fontSize=6.2, leading=7,
    alignment=2, textColor=colors.black,
)
ESTILO_ANEXO_TITULO = ParagraphStyle(
    "anexo_titulo", fontName="Helvetica-Bold", fontSize=12, leading=14,
    textColor=AZUL, spaceAfter=2,
)
ESTILO_ANEXO_SUB = ParagraphStyle(
    "anexo_sub", fontName="Helvetica", fontSize=8, leading=10,
    textColor=GRIS_TEXTO, spaceAfter=8,
)
ESTILO_FIRMA = ParagraphStyle(
    "firma", fontName="Helvetica", fontSize=7.5, leading=9.5,
    alignment=1, textColor=colors.black,
)
ESTILO_RESUMEN_LABEL = ParagraphStyle(
    "resumen_label", fontName="Helvetica-Bold", fontSize=8, leading=10,
    textColor=AZUL,
)
ESTILO_RESUMEN_VALOR = ParagraphStyle(
    "resumen_valor", fontName="Helvetica-Bold", fontSize=10, leading=12,
    alignment=1, textColor=colors.black,
)


# ============================================================
# UTILIDADES
# ============================================================

def _txt(valor) -> str:
    return escape(str(valor if valor is not None else ""))


def _num(valor) -> str:
    try:
        return f"{float(valor or 0):,.2f}"
    except (TypeError, ValueError):
        return "0.00"


def _entero(valor) -> int:
    try:
        return int(round(float(valor or 0)))
    except (TypeError, ValueError):
        return 0


def _moneda(valor) -> str:
    return f"$ {_num(valor)}"


def _moneda_ingreso(valor) -> str:
    return f"$ {_num(valor)}"


def _moneda_entero(valor) -> str:
    return f"$ {_entero(valor):,}"


def _p(texto: str, estilo=ESTILO_CELDA) -> Paragraph:
    return Paragraph(texto, estilo)


def _nombre_militante(fila: dict) -> Paragraph:
    texto = _txt(fila["nombre"])
    if not fila.get("activo", True):
        texto += (
            " <font size='4.6' color='#777777'>(Inactivo)</font>"
        )
    return Paragraph(texto, ESTILO_CELDA)


def _nota(texto: str) -> Paragraph:
    """Convierte los saltos de línea de una nota en líneas del PDF."""
    return _p(_txt(texto).replace("\n", "<br/>"), ESTILO_NOTA)


def _cabecera_pie(canvas, doc, datos: dict, titulo_corto: str):
    canvas.saveState()
    ancho, alto = doc.pagesize
    canvas.setFont("Helvetica-Bold", 7.5)
    canvas.setFillColor(AZUL)
    canvas.drawString(doc.leftMargin, alto - 19, datos["entidad"].upper())
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(GRIS_TEXTO)
    canvas.drawRightString(
        ancho - doc.rightMargin, alto - 19,
        f"{datos['modelo']}  |  {titulo_corto}",
    )
    canvas.setStrokeColor(AZUL_CLARO)
    canvas.setLineWidth(0.8)
    canvas.line(doc.leftMargin, alto - 23, ancho - doc.rightMargin, alto - 23)

    canvas.setFont("Helvetica", 6.3)
    canvas.setFillColor(GRIS_TEXTO)
    canvas.drawString(doc.leftMargin, 14, f"Generado: {datos['generado']}")
    canvas.drawRightString(
        ancho - doc.rightMargin, 14, f"Página {doc.page}"
    )
    canvas.restoreState()


def _documento(ruta: Path, datos: dict, titulo_corto: str,
               horizontal: bool) -> SimpleDocTemplate:
    pagina = landscape(A4) if horizontal else A4
    margenes = (
        dict(leftMargin=24, rightMargin=24, topMargin=32, bottomMargin=26)
        if horizontal else
        dict(leftMargin=34, rightMargin=34, topMargin=32, bottomMargin=28)
    )
    return SimpleDocTemplate(
        str(ruta),
        pagesize=pagina,
        title=f"{datos['titulo']} - {datos.get('periodo', {}).get('etiqueta', '')}".strip(" -"),
        author=datos["entidad"],
        subject=datos["modelo"],
        **margenes,
    )


def _tabla_resumen_global(datos: dict) -> Table:
    resumen = datos["resumen"]
    datos_tabla = [
        [
            _p("Total de núcleos", ESTILO_RESUMEN_LABEL),
            _p(str(resumen["total_nucleos"]), ESTILO_RESUMEN_VALOR),
            _p("Núcleos que cotizaron", ESTILO_RESUMEN_LABEL),
            _p(str(resumen["nucleos_cotizaron"]), ESTILO_RESUMEN_VALOR),
        ],
        [
            _p("Militantes", ESTILO_RESUMEN_LABEL),
            _p(str(resumen["militantes_total"]), ESTILO_RESUMEN_VALOR),
            _p("Militantes que cotizaron", ESTILO_RESUMEN_LABEL),
            _p(str(resumen["militantes_cotizaron"]), ESTILO_RESUMEN_VALOR),
        ],
        [
            _p("Militantes que no cotizaron", ESTILO_RESUMEN_LABEL),
            _p(str(resumen["militantes_no_cotizaron"]), ESTILO_RESUMEN_VALOR),
            _p("Porcentaje de cotización", ESTILO_RESUMEN_LABEL),
            _p(f"{resumen['porcentaje']:.1f} %", ESTILO_RESUMEN_VALOR),
        ],
    ]
    tabla = Table(datos_tabla, colWidths=[140, 50, 155, 65], hAlign="CENTER")
    tabla.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, GRIS_BORDE),
        ("BACKGROUND", (0, 0), (0, -1), AZUL_SUAVE),
        ("BACKGROUND", (2, 0), (2, -1), AZUL_SUAVE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tabla


def _tabla_liquidacion(datos: dict) -> Table:
    encabezados = [
        "No.", "Núcleo", "Milit.", "Cotiz.", "No cot.",
        "Cuota del mes", "Atrasos", "Dif. salariales", "Devoluciones",
        "Donaciones", "Adelantos", "Subtotal", "Total",
    ]
    estilo_enc = ParagraphStyle(
        "enc_liq", fontName="Helvetica-Bold", fontSize=5.5, leading=6.4,
        alignment=1, textColor=AZUL,
    )
    filas = [[_p(h, estilo_enc) for h in encabezados]]
    for indice, fila in enumerate(datos["nucleos"], start=1):
        filas.append([
            str(indice),
            _p(_txt(fila["nombre"]), ESTILO_CELDA),
            str(fila["militantes"]),
            str(fila["cotizaron"]),
            str(fila["no_cotizaron"]),
            _num(fila["cuota_mes"]),
            _num(fila["atrasos"]),
            _num(fila["diferencias"]),
            _num(fila["devoluciones"]),
            _num(fila["donaciones"]),
            _num(fila["adelantos"]),
            _num(fila["subtotal"]),
            _num(fila["total"]),
        ])

    total = datos["totales"]
    filas.append([
        "",
        _p("<b>TOTAL GENERAL</b>", ESTILO_CELDA_B),
        str(total["militantes"]),
        str(total["cotizaron"]),
        str(total["no_cotizaron"]),
        _num(total["cuota_mes"]),
        _num(total["atrasos"]),
        _num(total["diferencias"]),
        _num(total["devoluciones"]),
        _num(total["donaciones"]),
        _num(total["adelantos"]),
        _num(total["subtotal"]),
        _num(total["total"]),
    ])

    anchos = [16, 78, 28, 28, 30, 43, 40, 40, 40, 38, 38, 46, 46]
    tabla = LongTable(filas, colWidths=anchos, repeatRows=1)
    estilos = [
        ("GRID", (0, 0), (-1, -1), 0.35, GRIS_BORDE),
        ("BACKGROUND", (0, 0), (-1, 0), AZUL_CLARO),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("FONT", (1, 1), (1, -1), "Helvetica", 5.8),
        ("FONT", (2, 1), (-1, -1), "Helvetica", 5.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]
    for indice in range(1, len(filas) - 1):
        if indice % 2 == 0:
            estilos.append(("BACKGROUND", (0, indice), (-1, indice), GRIS_FILA))
    estilos.append(("BACKGROUND", (0, -1), (-1, -1), GRIS_TOTAL))
    tabla.setStyle(TableStyle(estilos))
    return tabla


def _bloque_firmas(datos: dict) -> Table:
    periodo = datos["periodo"]["etiqueta"]
    filas = [
        [
            _p("_____________________________", ESTILO_FIRMA),
            _p("_____________________________", ESTILO_FIRMA),
            _p("_____________________________", ESTILO_FIRMA),
        ],
        [
            _p("<b>Secretario/a de Núcleo</b><br/>Nombre y firma", ESTILO_FIRMA),
            _p("<b>Coordinador/a de Cotización</b><br/>Nombre y firma", ESTILO_FIRMA),
            _p("<b>Secretario/a de Comité</b><br/>Nombre y firma", ESTILO_FIRMA),
        ],
        [
            _p(f"Fecha: ____ / ____ / ________<br/>Liquidación de {periodo}", ESTILO_FIRMA),
            _p("", ESTILO_FIRMA),
            _p("", ESTILO_FIRMA),
        ],
    ]
    tabla = Table(filas, colWidths=[170, 170, 170], hAlign="CENTER")
    tabla.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    return tabla


# ============================================================
# MODELO NO. 1
# ============================================================

def _fila_registro(fila: dict, indice: int, en_blanco: bool = False) -> list:
    celdas = [str(indice), _txt(fila["ci"]), _nombre_militante(fila)]
    for periodo in fila["periodos"]:
        if en_blanco:
            celdas.extend([" ", " ", " "])
        else:
            celdas.extend([
                _moneda_ingreso(periodo["ingresos"]),
                _moneda_entero(periodo["mes"]),
                _moneda_entero(periodo["atraso"]),
            ])
    return celdas


def _titulo_nucleo(bloque: dict, periodos: list[dict]) -> str:
    rango = (
        f"{periodos[0]['etiqueta']} al {periodos[-1]['etiqueta']}"
        if periodos else ""
    )
    return f"NÚCLEO: {_txt(bloque['nombre'])} · {rango}"


def _tabla_registro_nucleo(bloque: dict, periodos: list[dict],
                           en_blanco: bool = False) -> list:
    fijos = [11, 34, 94]
    restante = 793.89 - sum(fijos)
    ancho_periodo = restante / max(len(periodos) * 3, 1)
    anchos = fijos + [ancho_periodo] * (len(periodos) * 3)

    fila_mes = [
        _p("No.", ESTILO_SUB),
        _p("CI", ESTILO_SUB),
        _p("NOMBRE Y APELLIDOS", ESTILO_SUB),
    ]
    fila_grupo = ["", "", ""]
    fila_sub = ["", "", ""]
    for periodo in periodos:
        fila_mes.extend([
            _p(
                f"MES: {_txt(periodo['mes'].upper())} {periodo['anio']}",
                ESTILO_MES,
            ), "", "",
        ])
        fila_grupo.extend([
            _p("INGRESOS", ESTILO_SUB),
            _p("CUOTA", ESTILO_SUB),
            "",
        ])
        fila_sub.extend([
            "",
            _p("MES", ESTILO_SUB),
            _p("ATR.", ESTILO_SUB),
        ])

    datos_tabla = [fila_mes, fila_grupo, fila_sub]
    for indice, fila in enumerate(bloque["filas"], start=1):
        datos_tabla.append(_fila_registro(fila, indice, en_blanco))

    relleno = " " if en_blanco else ""
    fila_total = [_p("TOTAL DEL NÚCLEO", ESTILO_TOTAL_NOMBRE), "", ""]
    for total in bloque["totales"]:
        fila_total.extend([
            relleno if en_blanco else _moneda_ingreso(total["ingresos"]),
            relleno if en_blanco else _moneda_entero(total["mes"]),
            relleno if en_blanco else _moneda_entero(total["atraso"]),
        ])
    datos_tabla.append(fila_total)

    fila_efectivo = [_p("EFECTIVO", ESTILO_TOTAL_NOMBRE), "", ""]
    for valor in bloque["efectivo"]:
        fila_efectivo.extend([
            "",
            relleno if en_blanco else _moneda_entero(valor["mes"]),
            relleno if en_blanco else _moneda_entero(valor["atraso"]),
        ])
    datos_tabla.append(fila_efectivo)

    fila_transf = [_p("TRANSFERENCIA", ESTILO_TOTAL_NOMBRE), "", ""]
    for valor in bloque["transferencia"]:
        fila_transf.extend([
            "",
            relleno if en_blanco else _moneda_entero(valor["mes"]),
            relleno if en_blanco else _moneda_entero(valor["atraso"]),
        ])
    datos_tabla.append(fila_transf)

    tabla = LongTable(
        datos_tabla, colWidths=anchos, repeatRows=3, hAlign="CENTER"
    )
    estilos = [
        ("GRID", (0, 0), (-1, -1), 0.3, GRIS_BORDE),
        ("LINEBELOW", (0, 2), (-1, 2), 0.55, AZUL_MEDIO),
        ("BACKGROUND", (0, 0), (-1, 0), AZUL_CLARO),
        ("BACKGROUND", (0, 1), (-1, 2), AZUL_SUAVE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, 2), "CENTER"),
        ("ALIGN", (3, 0), (-1, 0), "LEFT"),
        ("ALIGN", (0, 3), (1, -1), "CENTER"),
        ("ALIGN", (2, 3), (2, -1), "LEFT"),
        ("ALIGN", (3, 3), (-1, -1), "RIGHT"),
        ("FONT", (0, 3), (-1, -1), "Helvetica", 4.2),
        ("TOPPADDING", (0, 0), (-1, 2), 1.1),
        ("BOTTOMPADDING", (0, 0), (-1, 2), 1.1),
        ("TOPPADDING", (0, 3), (-1, -1), 1.3),
        ("BOTTOMPADDING", (0, 3), (-1, -1), 1.3),
        ("LEFTPADDING", (0, 0), (-1, -1), 0.7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0.7),
    ]
    if en_blanco:
        estilos.extend([
            ("FONT", (3, 3), (-1, -1), "Helvetica", 6.8),
            ("TOPPADDING", (0, 3), (-1, -1), 0.8),
            ("BOTTOMPADDING", (0, 3), (-1, -1), 0.8),
        ])
    for columna in range(3):
        estilos.append(("SPAN", (columna, 0), (columna, 2)))
    for indice, periodo in enumerate(periodos):
        columna = 3 + indice * 3
        estilos.extend([
            ("SPAN", (columna, 0), (columna + 2, 0)),
            ("SPAN", (columna, 1), (columna, 2)),
            ("SPAN", (columna + 1, 1), (columna + 2, 1)),
        ])

    fila_total_idx = len(datos_tabla) - 3
    fila_efectivo_idx = fila_total_idx + 1
    fila_transf_idx = fila_total_idx + 2
    estilos.extend([
        ("SPAN", (0, fila_total_idx), (2, fila_total_idx)),
        ("BACKGROUND", (0, fila_total_idx), (-1, fila_total_idx), GRIS_TOTAL),
        ("FONT", (3, fila_total_idx), (-1, fila_total_idx), "Helvetica-Bold", 4.2),
        ("SPAN", (0, fila_efectivo_idx), (2, fila_efectivo_idx)),
        ("SPAN", (0, fila_transf_idx), (2, fila_transf_idx)),
        ("BACKGROUND", (0, fila_efectivo_idx), (-1, fila_efectivo_idx), VERDE_SUAVE),
        ("BACKGROUND", (0, fila_transf_idx), (-1, fila_transf_idx), AMARILLO_SUAVE),
        ("FONT", (3, fila_efectivo_idx), (-1, fila_transf_idx), "Helvetica-Bold", 4.2),
        ("ALIGN", (3, fila_efectivo_idx), (-1, fila_transf_idx), "RIGHT"),
    ])
    for indice, fila in enumerate(bloque["filas"], start=3):
        if (indice - 3) % 2 == 1:
            estilos.append(("BACKGROUND", (0, indice), (-1, indice), GRIS_FILA))

    tabla.setStyle(TableStyle(estilos))
    return [tabla]


def _resumen_nucleos(datos: dict) -> Table:
    estilo_enc = ParagraphStyle(
        "enc_res", fontName="Helvetica-Bold", fontSize=7.5, leading=9,
        alignment=1, textColor=AZUL,
    )
    filas = [[
        _p("No.", estilo_enc), _p("Núcleo", estilo_enc),
        _p("Militantes", estilo_enc), _p("Efectivo", estilo_enc),
        _p("Transferencia", estilo_enc), _p("Total cobrado", estilo_enc),
    ]]
    for indice, bloque in enumerate(datos["nucleos"], start=1):
        efectivo = sum(v["mes"] + v["atraso"] for v in bloque["efectivo"])
        transferencia = sum(
            v["mes"] + v["atraso"] for v in bloque["transferencia"]
        )
        total = efectivo + transferencia
        filas.append([
            str(indice),
            _p(_txt(bloque["nombre"]), ESTILO_CELDA),
            str(len(bloque["filas"])),
            _moneda_entero(efectivo),
            _moneda_entero(transferencia),
            _moneda_entero(total),
        ])
    efectivo = sum(v["mes"] + v["atraso"] for v in datos["efectivo"])
    transferencia = sum(
        v["mes"] + v["atraso"] for v in datos["transferencia"]
    )
    total = efectivo + transferencia
    filas.append([
        "",
        _p("<b>TOTAL GENERAL</b>", ESTILO_CELDA_B),
        str(datos["cantidad_militantes"]),
        _moneda_entero(efectivo),
        _moneda_entero(transferencia),
        _moneda_entero(total),
    ])
    tabla = Table(
        filas, colWidths=[32, 200, 70, 90, 100, 100], hAlign="CENTER"
    )
    tabla.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, GRIS_BORDE),
        ("BACKGROUND", (0, 0), (-1, 0), AZUL_CLARO),
        ("BACKGROUND", (0, -1), (-1, -1), GRIS_TOTAL),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    return tabla


def _subtitulo_registro(datos: dict, en_blanco: bool = False) -> str:
    periodos = datos["periodos"]
    prefijo = "Hoja de trabajo · " if en_blanco else ""
    return (
        f"{prefijo}{datos['modelo']} · Período: {periodos[0]['etiqueta']} "
        f"al {periodos[-1]['etiqueta']}"
    )


def _firma_hoja_blanca() -> Table:
    filas = [[
        _p("Entregado por: ______________________________", ESTILO_FIRMA),
        _p("Recibido por: ______________________________", ESTILO_FIRMA),
    ], [
        _p("Secretario/a de Comité · Fecha: ___/___/______", ESTILO_FIRMA),
        _p("Secretario/a de Núcleo · Fecha: ___/___/______", ESTILO_FIRMA),
    ]]
    tabla = Table(filas, colWidths=[340, 340], hAlign="CENTER")
    tabla.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]))
    return tabla


def generar_pdf_registro(datos: dict, ruta) -> Path:
    """Genera el PDF del Registro de Cotización por Núcleo."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = _documento(ruta, datos, "Registro de Cotización", horizontal=True)
    paginas = bloques_periodos(datos)

    historia = [
        _p(datos["titulo"].upper(), ESTILO_TITULO),
        _p(_subtitulo_registro(datos), ESTILO_SUBTITULO_DER),
    ]

    if not datos["nucleos"]:
        historia.append(_p("No hay datos para el período seleccionado.", ESTILO_NOTA))
    else:
        primero = True
        for bloque in datos["nucleos"]:
            for inicio, fin, periodos_pag in paginas:
                if not primero:
                    historia.append(PageBreak())
                primero = False
                bloque_pag = recortar_bloque(bloque, inicio, fin)
                historia.append(
                    _p(_titulo_nucleo(bloque, periodos_pag), ESTILO_NUCLEO)
                )
                historia.extend(
                    _tabla_registro_nucleo(bloque_pag, periodos_pag)
                )
                historia.append(_nota(NOTA_REGISTRO))
                historia.append(_nota(texto_tarifas_cuota()))

        if len(datos["nucleos"]) > 1:
            historia.append(PageBreak())
            historia.append(_p("RESUMEN GENERAL POR NÚCLEO", ESTILO_SECCION))
            historia.append(_resumen_nucleos(datos))

    def _pagina(canvas, doc_):
        _cabecera_pie(canvas, doc_, datos, "Registro de Cotización")

    doc.build(historia, onFirstPage=_pagina, onLaterPages=_pagina)
    return ruta


def generar_pdf_registro_en_blanco(datos: dict, ruta) -> Path:
    """Genera la hoja de trabajo en blanco del Registro de Cotización."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = _documento(
        ruta, datos, "Registro de Cotización (en blanco)", horizontal=True
    )
    paginas = bloques_periodos(datos)

    historia = [
        _p(datos["titulo"].upper(), ESTILO_TITULO),
        _p(_subtitulo_registro(datos, en_blanco=True), ESTILO_SUBTITULO_DER),
    ]

    primero = True
    for bloque in datos["nucleos"]:
        filas = [
            fila for fila in bloque["filas"] if fila.get("activo", True)
        ]
        if not filas:
            continue
        for inicio, fin, periodos_pag in paginas:
            if not primero:
                historia.append(PageBreak())
            primero = False

            bloque_blanco = recortar_bloque(
                {**bloque, "filas": filas}, inicio, fin
            )
            historia.append(
                _p(_titulo_nucleo(bloque, periodos_pag), ESTILO_NUCLEO)
            )
            historia.extend(
                _tabla_registro_nucleo(
                    bloque_blanco, periodos_pag, en_blanco=True
                )
            )
            historia.append(_nota(NOTA_REGISTRO))
            historia.append(_nota(texto_tarifas_cuota()))
            historia.append(Spacer(1, 2 * mm))
            historia.append(_firma_hoja_blanca())

    if primero:
        historia.append(
            _p("No hay militantes activos para el período seleccionado.",
               ESTILO_NOTA)
        )

    def _pagina(canvas, doc_):
        _cabecera_pie(
            canvas, doc_, datos, "Registro de Cotización (en blanco)"
        )

    doc.build(historia, onFirstPage=_pagina, onLaterPages=_pagina)
    return ruta


# ============================================================
# MODELO NO. 2
# ============================================================

def _tabla_anexo(anexo: dict, tipo: str) -> list:
    estilo_enc = ParagraphStyle(
        "enc_anexo", fontName="Helvetica-Bold", fontSize=7.4, leading=8.8,
        alignment=1, textColor=AZUL,
    )
    estilo_dato = ParagraphStyle(
        "dato_anexo", fontName="Helvetica", fontSize=7.4, leading=8.8,
        textColor=colors.black,
    )
    if tipo == "1":
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo",
                       "Cuota", "Forma de pago", "Código"]
        anchos = [26, 64, 158, 88, 48, 70, 71]
        filas = [[_p(h, estilo_enc) for h in encabezados]]
        for indice, fila in enumerate(anexo["filas"], start=1):
            filas.append([
                str(indice), _txt(fila["ci"]),
                _p(_txt(fila["nombre"]), estilo_dato),
                _p(_txt(fila["nucleo"]), estilo_dato),
                _num(fila["cuota"]),
                _txt(fila["forma_pago"].capitalize()),
                _txt(fila["codigo_pago"]),
            ])
    elif tipo == "2":
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo", "Causa"]
        anchos = [26, 64, 162, 88, 185]
        filas = [[_p(h, estilo_enc) for h in encabezados]]
        for indice, fila in enumerate(anexo["filas"], start=1):
            filas.append([
                str(indice), _txt(fila["ci"]),
                _p(_txt(fila["nombre"]), estilo_dato),
                _p(_txt(fila["nucleo"]), estilo_dato),
                _p(_txt(fila["causa"] or "No especificada"), estilo_dato),
            ])
    elif tipo == "3":
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo",
                       "Meses atrasados", "Importe"]
        anchos = [26, 62, 158, 84, 138, 57]
        filas = [[_p(h, estilo_enc) for h in encabezados]]
        for indice, fila in enumerate(anexo["filas"], start=1):
            filas.append([
                str(indice), _txt(fila["ci"]),
                _p(_txt(fila["nombre"]), estilo_dato),
                _p(_txt(fila["nucleo"]), estilo_dato),
                _p(_txt(fila["meses_atrasados"] or "-"), estilo_dato),
                _num(fila["importe"]),
            ])
    elif tipo in ("4", "6"):
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo", "Importe"]
        anchos = [26, 72, 208, 128, 91]
        filas = [[_p(h, estilo_enc) for h in encabezados]]
        for indice, fila in enumerate(anexo["filas"], start=1):
            filas.append([
                str(indice), _txt(fila["ci"]),
                _p(_txt(fila["nombre"]), estilo_dato),
                _p(_txt(fila["nucleo"]), estilo_dato),
                _num(fila["importe"]),
            ])
    else:
        encabezados = ["No.", "CI", "Nombre y apellidos", "Núcleo",
                       "Devolución", "Donación"]
        anchos = [26, 66, 178, 91, 83, 83]
        filas = [[_p(h, estilo_enc) for h in encabezados]]
        for indice, fila in enumerate(anexo["filas"], start=1):
            filas.append([
                str(indice), _txt(fila["ci"]),
                _p(_txt(fila["nombre"]), estilo_dato),
                _p(_txt(fila["nucleo"]), estilo_dato),
                _num(fila["devolucion"]),
                _num(fila["donacion"]),
            ])

    tabla = LongTable(filas, colWidths=anchos, repeatRows=1)
    estilos = [
        ("GRID", (0, 0), (-1, -1), 0.35, GRIS_BORDE),
        ("BACKGROUND", (0, 0), (-1, 0), AZUL_CLARO),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 7.4),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    if tipo == "1":
        estilos.extend([
            ("ALIGN", (4, 1), (4, -1), "RIGHT"),
            ("ALIGN", (5, 1), (6, -1), "CENTER"),
        ])
    elif tipo == "2":
        estilos.append(("ALIGN", (4, 1), (4, -1), "LEFT"))
    elif tipo == "3":
        estilos.extend([
            ("ALIGN", (4, 1), (4, -1), "LEFT"),
            ("ALIGN", (5, 1), (5, -1), "RIGHT"),
        ])
    elif tipo in ("4", "6"):
        estilos.append(("ALIGN", (4, 1), (4, -1), "RIGHT"))
    else:
        estilos.append(("ALIGN", (4, 1), (5, -1), "RIGHT"))
    for indice in range(1, len(filas)):
        if indice % 2 == 0:
            estilos.append(("BACKGROUND", (0, indice), (-1, indice), GRIS_FILA))
    tabla.setStyle(TableStyle(estilos))
    return [tabla]


def _total_anexo(anexo: dict, tipo: str) -> str:
    if tipo == "2":
        return f"Total de militantes que no cotizaron: {int(anexo['total'])}"
    if tipo == "5":
        devoluciones = sum(f["devolucion"] for f in anexo["filas"])
        donaciones = sum(f["donacion"] for f in anexo["filas"])
        return (
            f"Devoluciones: {_moneda(devoluciones)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"Donaciones: {_moneda(donaciones)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"Neto: {_moneda(anexo['total'])}"
        )
    return f"Total: {_moneda(anexo['total'])}"


def generar_pdf_resumen(datos: dict, ruta) -> Path:
    """Genera el PDF del Resumen Mensual y Liquidación."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = _documento(ruta, datos, "Resumen Mensual y Liquidación", horizontal=False)
    periodo = datos["periodo"]["etiqueta"]
    nucleo_txt = (
        f"Núcleo: {datos['nucleo_filtrado']}"
        if datos["nucleo_filtrado"] else "Todos los núcleos"
    )

    historia = [
        _p(datos["entidad"].upper(), ESTILO_ORG),
        _p(datos["titulo"].upper(), ESTILO_TITULO),
        _p(f"{datos['modelo']} · {periodo} · {nucleo_txt}", ESTILO_SUBTITULO),
        _tabla_resumen_global(datos),
        Spacer(1, 8 * mm),
        _p("LIQUIDACIÓN POR NÚCLEO", ESTILO_SECCION),
    ]

    if datos["nucleos"]:
        historia.append(_tabla_liquidacion(datos))
    else:
        historia.append(_p("No hay datos para el período seleccionado.", ESTILO_NOTA))

    historia.extend([
        _p(
            "Subtotal = Cuota del mes + Atrasos + Diferencias salariales. "
            "Total = Subtotal - Devoluciones + Donaciones + Adelantos.",
            ESTILO_NOTA,
        ),
        _p(
            f"Cobro por forma de pago: Efectivo {_moneda(datos['totales']['efectivo'])} "
            f"· Transferencia {_moneda(datos['totales']['transferencia'])}.",
            ESTILO_NOTA,
        ),
        Spacer(1, 13 * mm),
        _bloque_firmas(datos),
    ])

    for tipo in ("1", "2", "3", "4", "5", "6"):
        anexo = datos["anexos"][tipo]
        historia.append(PageBreak())
        historia.append(_p(_txt(anexo["titulo"]), ESTILO_ANEXO_TITULO))
        historia.append(_p(
            f"{periodo} · {nucleo_txt} · Anexo {tipo} de 6",
            ESTILO_ANEXO_SUB,
        ))
        if anexo["filas"]:
            historia.extend(_tabla_anexo(anexo, tipo))
            historia.append(_p(_total_anexo(anexo, tipo), ESTILO_NOTA))
        else:
            historia.append(_p(
                "Sin datos en este período.", ESTILO_NOTA
            ))

    def _pagina(canvas, doc_):
        _cabecera_pie(canvas, doc_, datos, "Resumen Mensual y Liquidación")

    doc.build(historia, onFirstPage=_pagina, onLaterPages=_pagina)
    return ruta
