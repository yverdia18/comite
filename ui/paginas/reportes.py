"""
ui/paginas/reportes.py
Página de reportes de cotización: Modelo No. 1 y Modelo No. 2.
"""
import os
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from config.settings import settings
from ui.paginas.base import PaginaBase
from ui.estilos import Colores, Fuentes, Dim
from core.business_logic import listar_anios_pago, listar_nucleos
from core.roles import SECRETARIO_NUCLEO, tiene_permiso
from core.utils import MESES
from reports.cotizacion import (
    MESES_POR_REGISTRO,
    obtener_registro_cotizacion,
    obtener_resumen_mensual,
)


class PaginaReportes(PaginaBase):
    NOMBRE = "reportes"
    ETIQUETA = "Reportes"
    ICONO = ""
    PERMISO = "generar_reportes"

    def _construir_layout(self):
        super()._construir_layout()

        self.nucleo_forzado = None
        self.bloqueado = False
        if self.usuario.get("rol") == SECRETARIO_NUCLEO:
            self.nucleo_forzado = (self.usuario.get("nucleo_dirige") or "").strip()
            self.bloqueado = not self.nucleo_forzado

        self._construir_tabs()
        self._recargar_filtros()

        if self.bloqueado:
            self._estado(
                self.lbl_estado_registro,
                "Su usuario no tiene un núcleo asignado. "
                "Pida al administrador que se lo asigne.",
                error=True,
            )
            self._estado(
                self.lbl_estado_resumen,
                "Su usuario no tiene un núcleo asignado. "
                "Pida al administrador que se lo asigne.",
                error=True,
            )

    # ==========================================================
    # CONSTRUCCIÓN DE LA INTERFAZ
    # ==========================================================
    def _construir_tabs(self):
        self.tabs = ctk.CTkTabview(
            self.frame_contenido,
            fg_color=Colores.BG_CARD,
            corner_radius=Dim.RADIUS,
            segmented_button_fg_color=Colores.BG_CARD_ALT,
            segmented_button_selected_color=Colores.ACCENT,
            segmented_button_selected_hover_color=Colores.ACCENT_HOVER,
            text_color=Colores.TEXT_PRIMARY,
        )
        self.tabs.pack(fill="both", expand=True)

        tab_registro = self.tabs.add("Registro por núcleo")
        tab_resumen = self.tabs.add("Resumen mensual")

        self._construir_tab_registro(tab_registro)
        self._construir_tab_resumen(tab_resumen)

    def _tarjeta(self, padre, titulo: str, subtitulo: str):
        card = ctk.CTkFrame(
            padre, fg_color=Colores.BG_CARD_ALT,
            corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        card.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(
            card, text=titulo, font=Fuentes.SUBTITULO,
            text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x", padx=18, pady=(14, 2))
        ctk.CTkLabel(
            card, text=subtitulo, font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w",
            justify="left", wraplength=1050,
        ).pack(fill="x", padx=18, pady=(0, 10))
        return card

    def _fila_filtros(self, padre, etiqueta_nucleo: bool = True):
        fila = ctk.CTkFrame(padre, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(0, 10))

        combo_nucleo = None
        if etiqueta_nucleo:
            ctk.CTkLabel(
                fila, text="Núcleo:", font=Fuentes.PEQUENA_BOLD,
                text_color=Colores.TEXT_PRIMARY,
            ).pack(side="left")
            combo_nucleo = ctk.CTkComboBox(
                fila, values=["Todos"], width=190, height=30,
                font=Fuentes.PEQUENA, state="readonly",
                border_color=Colores.BORDER, fg_color=Colores.BG_CARD,
                button_color=Colores.ACCENT,
                button_hover_color=Colores.ACCENT_HOVER,
                dropdown_font=Fuentes.PEQUENA,
            )
            combo_nucleo.set("Todos")
            combo_nucleo.pack(side="left", padx=(4, 18))

        ctk.CTkLabel(
            fila, text="Mes:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")
        combo_mes = ctk.CTkComboBox(
            fila, values=MESES, width=130, height=30,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD,
            button_color=Colores.ACCENT,
            button_hover_color=Colores.ACCENT_HOVER,
            dropdown_font=Fuentes.PEQUENA,
        )
        combo_mes.set(MESES[datetime.now().month - 1])
        combo_mes.pack(side="left", padx=(4, 18))

        ctk.CTkLabel(
            fila, text="Año:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")
        combo_anio = ctk.CTkComboBox(
            fila, values=[str(datetime.now().year)], width=95, height=30,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD,
            button_color=Colores.ACCENT,
            button_hover_color=Colores.ACCENT_HOVER,
            dropdown_font=Fuentes.PEQUENA,
        )
        combo_anio.set(str(datetime.now().year))
        combo_anio.pack(side="left", padx=(4, 0))

        return combo_nucleo, combo_mes, combo_anio

    def _fila_botones(self, padre, tipo: str, label_estado):
        fila = ctk.CTkFrame(padre, fg_color="transparent")
        fila.pack(fill="x", padx=18, pady=(2, 14))

        ctk.CTkButton(
            fila, text="Vista previa PDF", width=150, height=34,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
            command=lambda: self._pdf(tipo, "preview"),
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            fila, text="Guardar PDF", width=120, height=34,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM,
            command=lambda: self._pdf(tipo, "guardar"),
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            fila, text="Imprimir", width=105, height=34,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.INFO, hover_color=Colores.INFO_HOVER,
            corner_radius=Dim.RADIUS_SM,
            command=lambda: self._pdf(tipo, "imprimir"),
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            fila, text="Excel", width=105, height=34,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.WARNING, hover_color=Colores.WARNING_HOVER,
            corner_radius=Dim.RADIUS_SM,
            command=lambda: self._excel(tipo),
        ).pack(side="left", padx=6)

        if self.bloqueado:
            for boton in fila.winfo_children():
                boton.configure(state="disabled")

        label_estado.pack(fill="x", padx=18, pady=(0, 12))

    def _construir_tab_registro(self, padre):
        contenedor = ctk.CTkScrollableFrame(padre, fg_color="transparent")
        contenedor.pack(fill="both", expand=True, padx=6, pady=6)

        card = self._tarjeta(
            contenedor,
            "MODELO NO. 1 · REGISTRO DE COTIZACIÓN POR NÚCLEO",
            "Muestra seis meses consecutivos por núcleo o el año completo "
            "en dos hojas: Enero a Junio y Julio a Diciembre. Cada mes "
            "presenta INGRESOS y el grupo CUOTA con las subcolumnas MES y "
            "ATR. Incluye totales por mes, total del núcleo y la separación "
            "del cobro en Efectivo y Transferencia.",
        )
        (
            self.combo_reg_nucleo,
            self.combo_reg_mes,
            self.combo_reg_anio,
        ) = self._fila_filtros(card)

        fila_anual = ctk.CTkFrame(card, fg_color="transparent")
        fila_anual.pack(fill="x", padx=18, pady=(0, 10))
        self.var_anio_completo = ctk.BooleanVar(value=False)
        self.chk_anio_completo = ctk.CTkCheckBox(
            fila_anual,
            text="Año completo (Enero a Junio / Julio a Diciembre)",
            variable=self.var_anio_completo,
            command=self._al_cambiar_anio_completo,
            font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_PRIMARY,
            fg_color=Colores.ACCENT,
            hover_color=Colores.ACCENT_HOVER,
            border_color=Colores.BORDER,
            checkmark_color=Colores.TEXT_ON_DARK,
        )
        self.chk_anio_completo.pack(side="left")

        self.lbl_estado_registro = ctk.CTkLabel(
            card, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w", justify="left",
            wraplength=900,
        )
        self._fila_botones(card, "registro", self.lbl_estado_registro)

        hoja = self._tarjeta(
            contenedor,
            "HOJA DE TRABAJO EN BLANCO",
            "Genere la hoja con la nómina de militantes activos y los "
            "espacios en blanco para que cada secretario de núcleo la "
            "complete. Usa el núcleo, el año y la opción Año completo de la "
            "tarjeta Modelo No. 1. El documento lo entrega el secretario/a "
            "de Comité al secretario/a de Núcleo.",
        )
        fila_hoja = ctk.CTkFrame(hoja, fg_color="transparent")
        fila_hoja.pack(fill="x", padx=18, pady=(0, 8))

        ctk.CTkButton(
            fila_hoja, text="Guardar hoja en blanco", width=180, height=34,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
            command=lambda: self._pdf_en_blanco("guardar"),
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            fila_hoja, text="Imprimir hoja en blanco", width=180, height=34,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.INFO, hover_color=Colores.INFO_HOVER,
            corner_radius=Dim.RADIUS_SM,
            command=lambda: self._pdf_en_blanco("imprimir"),
        ).pack(side="left", padx=6)

        self.lbl_estado_blanco = ctk.CTkLabel(
            hoja, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w", justify="left",
            wraplength=900,
        )
        self.lbl_estado_blanco.pack(fill="x", padx=18, pady=(0, 12))
        if self.bloqueado:
            for boton in fila_hoja.winfo_children():
                boton.configure(state="disabled")

        recepcion = self._tarjeta(
            contenedor,
            "RECEPCIÓN DE COTIZACIÓN",
            "Cuando el secretario de núcleo entrega la hoja completada, "
            "seleccione el núcleo y el período, capture el ingreso de cada "
            "militante y el sistema calcula la cuota y guarda la forma de "
            "pago. Solo se guardan los militantes marcados como recibidos.",
        )
        fila_recepcion = ctk.CTkFrame(recepcion, fg_color="transparent")
        fila_recepcion.pack(fill="x", padx=18, pady=(0, 8))

        self.btn_recepcion = ctk.CTkButton(
            fila_recepcion, text="Recepcionar cotización", width=200,
            height=34, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM,
            command=self._abrir_recepcion,
        )
        self.btn_recepcion.pack(side="left")

        self.lbl_estado_recepcion = ctk.CTkLabel(
            recepcion, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w", justify="left",
            wraplength=900,
        )
        self.lbl_estado_recepcion.pack(fill="x", padx=18, pady=(0, 12))

        self.puede_recepcion = tiene_permiso(
            self.usuario.get("rol"), "registrar_pagos"
        )
        if self.bloqueado or not self.puede_recepcion:
            self.btn_recepcion.configure(state="disabled")
            self._estado(
                self.lbl_estado_recepcion,
                "Su usuario no tiene permiso para recepcionar cotizaciones."
                if not self.puede_recepcion else
                "Su usuario no tiene un núcleo asignado.",
                error=True,
            )

        ayuda = self._tarjeta(
            contenedor,
            "CÓMO SE CALCULA",
            "INGRESOS es el ingreso neto declarado (salarios menos descuentos). "
            "CUOTA agrupa MES, la cuota efectivamente cobrada en el mes, y "
            "ATR., las cuotas atrasadas registradas. Los militantes sin "
            "registro en un mes aparecen en cero para conservar la nómina "
            "completa del núcleo.",
        )
        ctk.CTkLabel(
            ayuda, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
        ).pack()

    def _construir_tab_resumen(self, padre):
        contenedor = ctk.CTkScrollableFrame(padre, fg_color="transparent")
        contenedor.pack(fill="both", expand=True, padx=6, pady=6)

        card = self._tarjeta(
            contenedor,
            "MODELO NO. 2 · RESUMEN MENSUAL Y LIQUIDACIÓN",
            "Resume un mes concreto: total de núcleos, núcleos que cotizaron, "
            "militantes totales, cotizaron, porcentaje y no cotizaron. "
            "Liquida cuota del mes, atrasos, diferencias salariales, "
            "devoluciones, donaciones y adelantos, con firmas y anexos 1 a 6.",
        )
        (
            self.combo_res_nucleo,
            self.combo_res_mes,
            self.combo_res_anio,
        ) = self._fila_filtros(card)

        self.lbl_estado_resumen = ctk.CTkLabel(
            card, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w", justify="left",
            wraplength=900,
        )
        self._fila_botones(card, "resumen", self.lbl_estado_resumen)

        ayuda = self._tarjeta(
            contenedor,
            "ANEXOS QUE INCLUYE",
            "Anexo 1: militantes que cotizaron. Anexo 2: militantes que no "
            "cotizaron y causa. Anexo 3: cuotas atrasadas. Anexo 4: "
            "diferencias salariales. Anexo 5: devoluciones y donaciones. "
            "Anexo 6: cuotas adelantadas. El PDF incluye las firmas de "
            "elaboración, revisión y aprobación.",
        )
        ctk.CTkLabel(
            ayuda, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
        ).pack()

    # ==========================================================
    # FILTROS
    # ==========================================================
    def _recargar_filtros(self):
        nucleos = listar_nucleos(incluir_inactivos=True)
        if self.nucleo_forzado:
            nucleos = [self.nucleo_forzado]
        valores = ["Todos"] + nucleos

        for combo in (self.combo_reg_nucleo, self.combo_res_nucleo):
            actual = combo.get()
            combo.configure(values=valores)
            if self.nucleo_forzado:
                combo.set(self.nucleo_forzado)
                combo.configure(state="disabled")
            else:
                combo.configure(state="readonly")
                combo.set(actual if actual in valores else "Todos")

        anios = sorted(
            {str(a) for a in listar_anios_pago()} | {str(datetime.now().year)},
            reverse=True,
        )
        for combo in (self.combo_reg_anio, self.combo_res_anio):
            actual = combo.get()
            combo.configure(values=anios)
            combo.set(actual if actual in anios else anios[0])

        actual = self.combo_reg_mes.get() or MESES[datetime.now().month - 1]
        self.combo_reg_mes.set(actual if actual in MESES else MESES[0])
        actual = self.combo_res_mes.get() or MESES[datetime.now().month - 1]
        self.combo_res_mes.set(actual if actual in MESES else MESES[0])

        self._actualizar_estado_registro()
        self._estado(
            self.lbl_estado_resumen,
            "Listo. El resumen y la liquidación corresponden al mes y año "
            "seleccionados.",
        )

    def _actualizar_estado_registro(self):
        completo = bool(self.var_anio_completo.get())
        self.combo_reg_mes.configure(
            state="disabled" if completo else "readonly"
        )
        if completo:
            self._estado(
                self.lbl_estado_registro,
                "Año completo: se generarán dos hojas, Enero a Junio y "
                "Julio a Diciembre, para el año seleccionado.",
            )
        else:
            self._estado(
                self.lbl_estado_registro,
                f"Listo. Se mostrarán {MESES_POR_REGISTRO} meses consecutivos "
                "desde el mes inicial seleccionado.",
            )

    def _al_cambiar_anio_completo(self):
        self._actualizar_estado_registro()

    def _nucleo(self, combo):
        if self.nucleo_forzado:
            return self.nucleo_forzado
        valor = combo.get().strip()
        return None if valor in ("", "Todos") else valor

    def _periodo(self, combo_mes, combo_anio):
        mes = combo_mes.get()
        try:
            anio = int(combo_anio.get())
        except (TypeError, ValueError):
            raise ValueError("Seleccione un año válido.") from None
        return mes, anio

    # ==========================================================
    # ACCIONES
    # ==========================================================
    def _estado(self, label, texto: str, error: bool = False,
                exito: bool = False):
        color = Colores.DANGER if error else (
            Colores.SUCCESS if exito else Colores.TEXT_SECONDARY
        )
        label.configure(text=texto, text_color=color)

    def _datos(self, tipo: str) -> dict:
        if tipo == "registro":
            mes, anio = self._periodo(
                self.combo_reg_mes, self.combo_reg_anio
            )
            return obtener_registro_cotizacion(
                self._nucleo(self.combo_reg_nucleo), mes, anio,
                anio_completo=bool(self.var_anio_completo.get()),
            )
        mes, anio = self._periodo(self.combo_res_mes, self.combo_res_anio)
        return obtener_resumen_mensual(
            self._nucleo(self.combo_res_nucleo), mes, anio
        )

    def _label(self, tipo: str):
        return (
            self.lbl_estado_registro
            if tipo == "registro" else self.lbl_estado_resumen
        )

    def _nombre_archivo(self, tipo: str, extension: str) -> str:
        fecha = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = "registro_cotizacion" if tipo == "registro" else "resumen_liquidacion"
        return f"{base}_{fecha}.{extension}"

    def _carpeta_temporal(self) -> Path:
        carpeta = Path(tempfile.gettempdir()) / "pcc_finanzas_reportes"
        carpeta.mkdir(parents=True, exist_ok=True)
        return carpeta

    def _generar_pdf(self, tipo: str, datos: dict, ruta: Path) -> Path:
        if tipo == "registro":
            from reports.pdf_cotizacion import generar_pdf_registro
            return generar_pdf_registro(datos, ruta)
        from reports.pdf_cotizacion import generar_pdf_resumen
        return generar_pdf_resumen(datos, ruta)

    def _pdf(self, tipo: str, accion: str):
        label = self._label(tipo)
        if self.bloqueado:
            return
        try:
            datos = self._datos(tipo)
        except Exception as e:
            self._estado(label, f"No se pudieron obtener los datos: {e}", error=True)
            return

        nombre = self._nombre_archivo(tipo, "pdf")
        if accion == "guardar":
            titulo = (
                "Guardar Registro de Cotización"
                if tipo == "registro" else "Guardar Resumen y Liquidación"
            )
            ruta = filedialog.asksaveasfilename(
                parent=self,
                title=titulo,
                defaultextension=".pdf",
                initialfile=nombre,
                initialdir=str(settings.ruta_exportaciones),
                filetypes=[("Documento PDF", "*.pdf")],
            )
            if not ruta:
                return
            destino = Path(ruta)
        else:
            destino = self._carpeta_temporal() / nombre

        try:
            self._estado(label, "Generando PDF...")
            self.update_idletasks()
            self._generar_pdf(tipo, datos, destino)
        except ImportError:
            messagebox.showerror(
                "Falta reportlab",
                "Para generar PDF instale la dependencia reportlab:\n\n"
                "pip install -r requirements.txt",
                parent=self,
            )
            self._estado(label, "No se pudo generar el PDF.", error=True)
            return
        except Exception as e:
            messagebox.showerror(
                "Error al generar el PDF", str(e), parent=self
            )
            self._estado(label, "No se pudo generar el PDF.", error=True)
            return

        if accion == "preview":
            try:
                self._abrir_archivo(destino)
                self._estado(label, f"Vista previa abierta: {destino}", exito=True)
            except Exception as e:
                self._estado(
                    label,
                    f"PDF generado en {destino}. No se pudo abrir: {e}",
                    error=True,
                )
        elif accion == "imprimir":
            try:
                if os.name == "nt":
                    os.startfile(str(destino), "print")
                else:
                    self._abrir_archivo(destino)
                self._estado(label, f"Enviado a impresión: {destino}", exito=True)
            except Exception as e:
                self._estado(
                    label,
                    f"PDF generado en {destino}. No se pudo imprimir: {e}",
                    error=True,
                )
        else:
            self._estado(label, f"PDF guardado: {destino}", exito=True)

    def _abrir_recepcion(self):
        """Abre el formulario de recepción de la cotización de un núcleo."""
        if self.bloqueado or not getattr(self, "puede_recepcion", False):
            return
        try:
            from ui.dialogos.recepcion_cotizacion import (
                DialogoRecepcionCotizacion,
            )
        except Exception as e:
            messagebox.showerror(
                "No se pudo abrir la recepción",
                f"Error al cargar el formulario: {e}",
                parent=self,
            )
            return

        try:
            dialogo = DialogoRecepcionCotizacion(
                self, self.usuario, self.nucleo_forzado
            )
        except Exception as e:
            messagebox.showerror(
                "No se pudo abrir la recepción",
                f"Error al abrir el formulario: {e}",
                parent=self,
            )
            self._estado(
                self.lbl_estado_recepcion,
                "No se pudo abrir el formulario de recepción.",
                error=True,
            )
            return
        self.wait_window(dialogo)
        resultado = getattr(dialogo, "resultado", None) or {}
        guardados = int(resultado.get("guardados") or 0)
        errores = resultado.get("errores") or []

        if guardados:
            texto = f"Recepción guardada: {guardados} militante(s) actualizado(s)."
            if errores:
                texto += f" Errores: {len(errores)}."
            self._estado(self.lbl_estado_recepcion, texto, exito=True)
            self._recargar_filtros()
        elif errores:
            self._estado(
                self.lbl_estado_recepcion,
                f"No se pudo guardar: {errores[0][1]}",
                error=True,
            )
        else:
            self._estado(
                self.lbl_estado_recepcion,
                "Recepción cerrada sin capturas guardadas.",
            )

    def _pdf_en_blanco(self, accion: str):
        label = self.lbl_estado_blanco
        if self.bloqueado:
            return
        try:
            datos = self._datos("registro")
        except Exception as e:
            self._estado(label, f"No se pudieron obtener los datos: {e}", error=True)
            return

        nombre = (
            "registro_cotizacion_en_blanco_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        )
        if accion == "guardar":
            ruta = filedialog.asksaveasfilename(
                parent=self,
                title="Guardar hoja de trabajo en blanco",
                defaultextension=".pdf",
                initialfile=nombre,
                initialdir=str(settings.ruta_exportaciones),
                filetypes=[("Documento PDF", "*.pdf")],
            )
            if not ruta:
                return
            destino = Path(ruta)
        else:
            destino = self._carpeta_temporal() / nombre

        try:
            self._estado(label, "Generando hoja en blanco...")
            self.update_idletasks()
            from reports.pdf_cotizacion import generar_pdf_registro_en_blanco
            generar_pdf_registro_en_blanco(datos, destino)
        except ImportError:
            messagebox.showerror(
                "Falta reportlab",
                "Para generar PDF instale la dependencia reportlab:\n\n"
                "pip install -r requirements.txt",
                parent=self,
            )
            self._estado(label, "No se pudo generar la hoja.", error=True)
            return
        except Exception as e:
            messagebox.showerror(
                "Error al generar la hoja en blanco", str(e), parent=self
            )
            self._estado(label, "No se pudo generar la hoja.", error=True)
            return

        if accion == "imprimir":
            try:
                if os.name == "nt":
                    os.startfile(str(destino), "print")
                else:
                    self._abrir_archivo(destino)
                self._estado(
                    label, f"Hoja enviada a impresión: {destino}", exito=True
                )
            except Exception as e:
                self._estado(
                    label,
                    f"Hoja generada en {destino}. No se pudo imprimir: {e}",
                    error=True,
                )
        else:
            self._estado(label, f"Hoja guardada: {destino}", exito=True)

    def _excel(self, tipo: str):
        label = self._label(tipo)
        if self.bloqueado:
            return
        try:
            datos = self._datos(tipo)
        except Exception as e:
            self._estado(label, f"No se pudieron obtener los datos: {e}", error=True)
            return

        titulo = (
            "Guardar Registro de Cotización"
            if tipo == "registro" else "Guardar Resumen y Liquidación"
        )
        ruta = filedialog.asksaveasfilename(
            parent=self,
            title=titulo,
            defaultextension=".xlsx",
            initialfile=self._nombre_archivo(tipo, "xlsx"),
            initialdir=str(settings.ruta_exportaciones),
            filetypes=[("Libro de Excel", "*.xlsx")],
        )
        if not ruta:
            return
        destino = Path(ruta)

        try:
            self._estado(label, "Generando Excel...")
            self.update_idletasks()
            if tipo == "registro":
                from reports.excel_cotizacion import generar_excel_registro
                generar_excel_registro(datos, destino)
            else:
                from reports.excel_cotizacion import generar_excel_resumen
                generar_excel_resumen(datos, destino)
        except ImportError:
            messagebox.showerror(
                "Falta openpyxl",
                "Para generar Excel instale la dependencia openpyxl:\n\n"
                "pip install -r requirements.txt",
                parent=self,
            )
            self._estado(label, "No se pudo generar el Excel.", error=True)
            return
        except Exception as e:
            messagebox.showerror(
                "Error al generar el Excel", str(e), parent=self
            )
            self._estado(label, "No se pudo generar el Excel.", error=True)
            return

        self._estado(label, f"Excel guardado: {destino}", exito=True)

    def _abrir_archivo(self, ruta: Path):
        if os.name == "nt":
            os.startfile(str(ruta))
        else:
            webbrowser.open(ruta.as_uri())

    # ==========================================================
    # CICLO DE VIDA
    # ==========================================================
    def on_mostrar(self):
        self._recargar_filtros()

    def refrescar(self):
        self._recargar_filtros()
