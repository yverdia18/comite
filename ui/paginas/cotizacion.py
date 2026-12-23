"""
ui/paginas/cotizacion.py
Página de registro y consulta de cotizaciones/pagos.
"""
from datetime import datetime

import customtkinter as ctk
from tkinter import messagebox

from ui.paginas.base import PaginaBase
from ui.estilos import Colores, Fuentes, Dim
from ui.widgets.tabla import configurar_estilo_treeview, TablaScroll
from ui.dialogos.seleccionar_militante import DialogoSeleccionarMilitante
from ui.dialogos.registrar_nucleo import DialogoRegistrarNucleo

from config.settings import settings
from core.utils import MESES, formatear_moneda, formatear_numero, parsear_numero
from core.roles import SECRETARIO_NUCLEO
from core.business_logic import (
    FORMAS_PAGO,
    calcular_cuota_redondeada,
    calcular_estadisticas,
    contar_pagos,
    eliminar_pago,
    guardar_pago,
    listar_anios_pago,
    listar_nucleos,
    listar_pagos_paginado,
    obtener_pago,
    obtener_pago_por_id,
)


class PaginaCotizacion(PaginaBase):
    NOMBRE = "cotizacion"
    ETIQUETA = "Cotización"
    ICONO = ""
    PERMISO = "registrar_pagos"

    # ==========================================================
    # CONSTRUCCIÓN
    # ==========================================================
    def _construir_layout(self):
        super()._construir_layout()

        self.pagina_actual = 1
        self.total_registros = 0
        self.registros_por_pagina = settings.registros_por_pagina
        self.militante_sel = None
        self.pago_editando_id = None
        self._cargando = False
        self._flash_job = None

        # Aislamiento por núcleo para Secretarios de Núcleo
        self.nucleo_forzado = None
        self.bloqueado = False
        if self.usuario.get("rol") == SECRETARIO_NUCLEO:
            self.nucleo_forzado = (self.usuario.get("nucleo_dirige") or "").strip()
            self.bloqueado = not self.nucleo_forzado

        contenedor = ctk.CTkFrame(self.frame_contenido, fg_color="transparent")
        contenedor.pack(fill="both", expand=True)
        contenedor.grid_columnconfigure(0, weight=0, minsize=380)
        contenedor.grid_columnconfigure(1, weight=1)
        contenedor.grid_rowconfigure(0, weight=1)

        self._construir_formulario(contenedor)
        self._construir_tabla(contenedor)

        self._recargar_todo()

    # ==========================================================
    # FORMULARIO
    # ==========================================================
    def _construir_formulario(self, parent):
        frame = ctk.CTkFrame(
            parent, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER, width=360,
        )
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        frame.grid_propagate(False)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(
            frame, fg_color=Colores.PRIMARY, corner_radius=0, height=42,
        )
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)

        ctk.CTkLabel(
            header, text="REGISTRO DE COTIZACIÓN",
            font=Fuentes.ENCABEZADO, text_color=Colores.TEXT_ON_DARK,
        ).pack(pady=8, padx=15, anchor="w")

        # Cuerpo desplazable: el pie con los botones nunca se oculta.
        cuerpo = ctk.CTkScrollableFrame(
            frame, fg_color="transparent",
            scrollbar_button_color=Colores.BORDER,
            scrollbar_button_hover_color=Colores.ACCENT,
        )
        cuerpo.grid(row=1, column=0, sticky="nsew", padx=(8, 2), pady=(6, 2))

        # --- Militante ---
        ctk.CTkLabel(
            cuerpo, text="Militante:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")

        fila_militante = ctk.CTkFrame(cuerpo, fg_color="transparent")
        fila_militante.pack(fill="x", pady=(2, 4))

        self.btn_buscar_militante = ctk.CTkButton(
            fila_militante, text="Seleccionar",
            command=self._seleccionar_militante,
            width=105, height=30, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_buscar_militante.pack(side="left")

        self.btn_cargar_nucleo = ctk.CTkButton(
            fila_militante, text="Cargar núcleo",
            command=self._abrir_carga_nucleo,
            width=120, height=30, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.INFO, hover_color=Colores.INFO_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_cargar_nucleo.pack(side="left", padx=(6, 0))

        self.lbl_militante = ctk.CTkLabel(
            cuerpo, text="Ninguno seleccionado",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY,
            wraplength=310, justify="left", anchor="w",
        )
        self.lbl_militante.pack(fill="x", pady=(0, 4))

        if self.bloqueado:
            ctk.CTkLabel(
                cuerpo,
                text="Aviso: su usuario no tiene núcleo asignado. "
                     "Pida al administrador que se lo asigne en Configuración.",
                font=Fuentes.MINI, text_color=Colores.DANGER,
                wraplength=280, justify="left", anchor="w",
            ).pack(fill="x", pady=(0, 6))

        # --- Período ---
        ctk.CTkLabel(
            cuerpo, text="Período:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")

        fila_periodo = ctk.CTkFrame(cuerpo, fg_color="transparent")
        fila_periodo.pack(fill="x", pady=(2, 4))

        self.combo_mes = ctk.CTkComboBox(
            fila_periodo, values=MESES, height=30, font=Fuentes.NORMAL,
            state="readonly", border_color=Colores.BORDER,
            fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._al_cambiar_periodo(),
        )
        self.combo_mes.pack(side="left", fill="x", expand=True)
        self.combo_mes.set(MESES[datetime.now().month - 1])

        self.combo_anio = ctk.CTkComboBox(
            fila_periodo, values=[str(datetime.now().year)], width=90, height=30,
            font=Fuentes.NORMAL, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._al_cambiar_periodo(),
        )
        self.combo_anio.pack(side="left", padx=(6, 0))
        self.combo_anio.set(str(datetime.now().year))

        # --- Salarios y descuentos ---
        ctk.CTkLabel(
            cuerpo, text="Salarios y descuentos:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")

        grid = ctk.CTkFrame(cuerpo, fg_color="transparent")
        grid.pack(fill="x", pady=(2, 4))
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        self.entry_s1 = self._crear_entry_numero(grid, "Salario 1ra", 0, 0)
        self.entry_d1 = self._crear_entry_numero(grid, "Descuento 1ra", 0, 1)
        self.entry_s2 = self._crear_entry_numero(grid, "Salario 2da", 1, 0)
        self.entry_d2 = self._crear_entry_numero(grid, "Descuento 2da", 1, 1)

        # --- Resumen calculado ---
        resumen = ctk.CTkFrame(
            cuerpo, fg_color=Colores.BG_CARD_ALT,
            corner_radius=Dim.RADIUS_SM,
            border_width=1, border_color=Colores.BORDER,
        )
        resumen.pack(fill="x", pady=(0, 5))

        fila_resumen = ctk.CTkFrame(resumen, fg_color="transparent")
        fila_resumen.pack(fill="x", padx=10, pady=4)

        self.lbl_neto = ctk.CTkLabel(
            fila_resumen, text="Neto: $ 0.00",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
        )
        self.lbl_neto.pack(side="left")

        self.lbl_cuota = ctk.CTkLabel(
            fila_resumen, text="Cuota: $ 0.00",
            font=Fuentes.SUBTITULO, text_color=Colores.SUCCESS,
        )
        self.lbl_cuota.pack(side="right")

        # --- Estado del pago ---
        fila_pago = ctk.CTkFrame(cuerpo, fg_color="transparent")
        fila_pago.pack(fill="x", pady=(0, 4))

        self.var_pagado = ctk.BooleanVar(value=False)
        self.chk_pagado = ctk.CTkSwitch(
            fila_pago, text="Pagado", variable=self.var_pagado,
            command=self._on_pagado_cambiado,
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
            progress_color=Colores.SUCCESS,
        )
        self.chk_pagado.pack(side="left")

        ctk.CTkLabel(
            fila_pago, text="Forma:", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
        ).pack(side="left", padx=(12, 4))

        self.combo_forma = ctk.CTkComboBox(
            fila_pago, values=list(FORMAS_PAGO), width=150, height=28,
            font=Fuentes.PEQUENA, state="disabled",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._on_forma_pago_cambiada(),
        )
        self.combo_forma.pack(side="left")
        self.combo_forma.set("EFECTIVO")

        self.frame_codigo = ctk.CTkFrame(cuerpo, fg_color="transparent")
        ctk.CTkLabel(
            self.frame_codigo, text="Código de transferencia:",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY, anchor="w",
        ).pack(fill="x")
        self.entry_codigo = ctk.CTkEntry(
            self.frame_codigo, height=28, font=Fuentes.NORMAL,
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )
        self.entry_codigo.pack(fill="x", pady=(1, 0))

        # --- Conceptos adicionales (sección plegable) ---
        self._conceptos_abiertos = False
        self.btn_conceptos = ctk.CTkButton(
            cuerpo, text="▸ Conceptos adicionales",
            command=self._alternar_conceptos,
            height=26, font=Fuentes.MINI,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM, anchor="w",
        )
        self.btn_conceptos.pack(fill="x", pady=(4, 0))

        self.frame_conceptos = ctk.CTkFrame(
            cuerpo, fg_color=Colores.BG_CARD_ALT,
            corner_radius=Dim.RADIUS_SM,
            border_width=1, border_color=Colores.BORDER,
        )
        caja_conceptos = ctk.CTkFrame(
            self.frame_conceptos, fg_color="transparent"
        )
        caja_conceptos.pack(fill="x", padx=8, pady=6)
        caja_conceptos.grid_columnconfigure(0, weight=1)
        caja_conceptos.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            caja_conceptos, text="Causa por la que no cotiza:",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY, anchor="w",
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            caja_conceptos, text="Meses atrasados:",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY, anchor="w",
        ).grid(row=0, column=1, sticky="w", padx=(4, 0))

        self.entry_causa = ctk.CTkEntry(
            caja_conceptos, height=26, font=Fuentes.PEQUENA,
            placeholder_text="Opcional",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD,
        )
        self.entry_causa.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(1, 4))

        self.entry_meses_atrasados = ctk.CTkEntry(
            caja_conceptos, height=26, font=Fuentes.PEQUENA,
            placeholder_text="Ej.: Enero, Febrero",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD,
        )
        self.entry_meses_atrasados.grid(
            row=1, column=1, sticky="ew", padx=(4, 0), pady=(1, 4)
        )

        self.entry_atraso = self._crear_entry_numero(
            caja_conceptos, "Atrasos", 2, 0
        )
        self.entry_diferencia = self._crear_entry_numero(
            caja_conceptos, "Diferencia salarial", 2, 1
        )
        self.entry_devolucion = self._crear_entry_numero(
            caja_conceptos, "Devoluciones", 3, 0
        )
        self.entry_donacion = self._crear_entry_numero(
            caja_conceptos, "Donaciones", 3, 1
        )
        self.entry_adelanto = self._crear_entry_numero(
            caja_conceptos, "Adelantos", 4, 0
        )

        self.lbl_info = ctk.CTkLabel(
            cuerpo, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
            wraplength=280, justify="left", anchor="w",
        )
        self.lbl_info.pack(fill="x", pady=(4, 0))

        # --- Botones (pie fijo, siempre visible) ---
        botones = ctk.CTkFrame(frame, fg_color="transparent")
        botones.grid(row=2, column=0, sticky="ew", padx=14, pady=(4, 10))
        botones.grid_columnconfigure(0, weight=1)

        self.btn_guardar = ctk.CTkButton(
            botones, text="GUARDAR REGISTRO",
            command=self._guardar,
            height=34, font=Fuentes.NORMAL_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_guardar.grid(row=0, column=0, sticky="ew", pady=(0, 4))

        self.btn_limpiar = ctk.CTkButton(
            botones, text="LIMPIAR FORMULARIO",
            command=self._limpiar_formulario,
            height=28, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_limpiar.grid(row=1, column=0, sticky="ew")

        if self.bloqueado:
            self.btn_buscar_militante.configure(state="disabled")
            self.btn_cargar_nucleo.configure(state="disabled")
            self.btn_guardar.configure(state="disabled")

        self._on_pagado_cambiado()
        self._recalcular()

    # ----------------------------------------------------------
    def _crear_entry_numero(self, parent, etiqueta, fila, columna):
        celda = ctk.CTkFrame(parent, fg_color="transparent")
        celda.grid(
            row=fila, column=columna, sticky="ew",
            padx=(0, 4) if columna == 0 else (4, 0), pady=1,
        )
        ctk.CTkLabel(
            celda, text=etiqueta, font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w",
        ).pack(fill="x")
        entry = ctk.CTkEntry(
            celda, height=28, font=Fuentes.NORMAL,
            placeholder_text="0.00", justify="right",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )
        entry.pack(fill="x", pady=(1, 0))
        entry.bind("<FocusIn>", self._al_enfocar_numero)
        entry.bind("<FocusOut>", self._al_salir_numero)
        entry.bind("<KeyRelease>", lambda e: self._recalcular())
        return entry

    # ==========================================================
    # TABLA
    # ==========================================================
    def _construir_tabla(self, parent):
        frame = ctk.CTkFrame(
            parent, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        frame.grid(row=0, column=1, sticky="nsew")

        self._construir_filtros(frame)
        self._construir_estadisticas(frame)

        # --- Paginación / acciones (abajo) ---
        inferior = ctk.CTkFrame(
            frame, fg_color=Colores.BG_CARD_ALT, corner_radius=0, height=52,
        )
        inferior.pack(fill="x", side="bottom")
        inferior.pack_propagate(False)

        inner_inf = ctk.CTkFrame(inferior, fg_color="transparent")
        inner_inf.pack(fill="both", expand=True, padx=12, pady=9)

        self.btn_prev = ctk.CTkButton(
            inner_inf, text="< Anterior", width=105, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            command=self._pagina_anterior, corner_radius=Dim.RADIUS_SM,
        )
        self.btn_prev.pack(side="left", padx=2)

        self.lbl_pagina = ctk.CTkLabel(
            inner_inf, text="Página 1 de 1",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
        )
        self.lbl_pagina.pack(side="left", padx=12)

        self.btn_next = ctk.CTkButton(
            inner_inf, text="Siguiente >", width=105, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            command=self._pagina_siguiente, corner_radius=Dim.RADIUS_SM,
        )
        self.btn_next.pack(side="left", padx=2)

        acciones = ctk.CTkFrame(inner_inf, fg_color="transparent")
        acciones.pack(side="right")

        ctk.CTkButton(
            acciones, text="Editar", width=100, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            command=self._editar_seleccionado, corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            acciones, text="Eliminar", width=100, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.DANGER, hover_color=Colores.DANGER_HOVER,
            command=self._eliminar_seleccionado, corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        # --- Tabla ---
        tabla_wrap = ctk.CTkFrame(frame, fg_color="transparent")
        tabla_wrap.pack(fill="both", expand=True, padx=12, pady=8)

        configurar_estilo_treeview("Cotizacion")

        self.tabla = TablaScroll(
            tabla_wrap,
            columnas=("no", "ci", "nombre", "nucleo", "periodo",
                      "neto", "cuota", "pagado", "forma"),
            encabezados={
                "no": "No.",
                "ci": "CI",
                "nombre": "Nombre y Apellidos",
                "nucleo": "Núcleo",
                "periodo": "Período",
                "neto": "Neto",
                "cuota": "Cuota",
                "pagado": "Pagado",
                "forma": "Forma de pago",
            },
            estilo="Cotizacion",
            height=8,
            anchos_minimos={
                "no": 45, "ci": 90, "nombre": 170, "nucleo": 95,
                "periodo": 90, "neto": 80, "cuota": 70,
                "pagado": 65, "forma": 105,
            },
            anchos_maximos={
                "no": 70, "ci": 140, "nombre": 380, "nucleo": 200,
                "periodo": 140, "neto": 120, "cuota": 110,
                "pagado": 90, "forma": 160,
            },
            anchors={
                "no": "e", "ci": "e", "nombre": "w", "nucleo": "center",
                "periodo": "center", "neto": "e", "cuota": "e",
                "pagado": "center", "forma": "center",
            },
            pesos={"nombre": 3, "nucleo": 1, "forma": 1},
        )
        self.tabla.pack(fill="both", expand=True)
        self.tree = self.tabla.tree

        self.tree.tag_configure("pagado", foreground=Colores.SUCCESS)
        self.tree.tag_configure("pendiente", foreground=Colores.DANGER)
        self.tree.bind("<Double-Button-1>", lambda e: self._editar_seleccionado())

    # ----------------------------------------------------------
    def _construir_filtros(self, frame):
        filtros = ctk.CTkFrame(
            frame, fg_color=Colores.PRIMARY, corner_radius=0, height=94,
        )
        filtros.pack(fill="x")
        filtros.pack_propagate(False)

        inner = ctk.CTkFrame(filtros, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=12, pady=8)

        fila1 = ctk.CTkFrame(inner, fg_color="transparent")
        fila1.pack(fill="x")

        ctk.CTkLabel(
            fila1, text="Buscar:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left")

        self.entry_buscar = ctk.CTkEntry(
            fila1, height=30, width=170, font=Fuentes.NORMAL,
            placeholder_text="CI o nombre...",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )
        self.entry_buscar.pack(side="left", padx=(4, 6))
        self.entry_buscar.bind("<Return>", lambda e: self._buscar())

        ctk.CTkButton(
            fila1, text="Buscar", command=self._buscar,
            width=70, height=30, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            fila1, text="Limpiar", command=self._limpiar_filtros,
            width=70, height=30, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        self.lbl_contador = ctk.CTkLabel(
            fila1, text="0 registros", font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_ON_DARK,
        )
        self.lbl_contador.pack(side="right", padx=4)

        fila2 = ctk.CTkFrame(inner, fg_color="transparent")
        fila2.pack(fill="x", pady=(6, 0))

        ctk.CTkLabel(
            fila2, text="Núcleo:", font=Fuentes.MINI,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left")

        self.combo_filtro_nucleo = ctk.CTkComboBox(
            fila2, values=["Todos"], width=130, height=28,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._buscar(),
        )
        self.combo_filtro_nucleo.set("Todos")
        self.combo_filtro_nucleo.pack(side="left", padx=(3, 10))

        ctk.CTkLabel(
            fila2, text="Mes:", font=Fuentes.MINI,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left")

        self.combo_filtro_mes = ctk.CTkComboBox(
            fila2, values=["Todos"] + MESES, width=110, height=28,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._buscar(),
        )
        self.combo_filtro_mes.set("Todos")
        self.combo_filtro_mes.pack(side="left", padx=(3, 10))

        ctk.CTkLabel(
            fila2, text="Año:", font=Fuentes.MINI,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left")

        self.combo_filtro_anio = ctk.CTkComboBox(
            fila2, values=["Todos"], width=80, height=28,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._buscar(),
        )
        self.combo_filtro_anio.set("Todos")
        self.combo_filtro_anio.pack(side="left", padx=(3, 10))

        ctk.CTkLabel(
            fila2, text="Estado:", font=Fuentes.MINI,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left")

        self.combo_filtro_estado = ctk.CTkComboBox(
            fila2, values=["Todos", "Pagados", "Pendientes"],
            width=105, height=28, font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._buscar(),
        )
        self.combo_filtro_estado.set("Todos")
        self.combo_filtro_estado.pack(side="left", padx=(3, 0))

    # ----------------------------------------------------------
    def _construir_estadisticas(self, frame):
        stats = ctk.CTkFrame(
            frame, fg_color=Colores.BG_CARD_ALT, corner_radius=0, height=62,
        )
        stats.pack(fill="x")
        stats.pack_propagate(False)

        inner = ctk.CTkFrame(stats, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=12, pady=6)

        fila1 = ctk.CTkFrame(inner, fg_color="transparent")
        fila1.pack(fill="x")

        self.lbl_stat_reg = ctk.CTkLabel(
            fila1, text="Registros: 0",
            font=Fuentes.MINI, text_color=Colores.TEXT_PRIMARY,
        )
        self.lbl_stat_reg.pack(side="left", padx=(0, 14))

        self.lbl_stat_pag = ctk.CTkLabel(
            fila1, text="Pagados: 0",
            font=Fuentes.MINI, text_color=Colores.SUCCESS,
        )
        self.lbl_stat_pag.pack(side="left", padx=(0, 14))

        self.lbl_stat_pend = ctk.CTkLabel(
            fila1, text="Pendientes: 0",
            font=Fuentes.MINI, text_color=Colores.DANGER,
        )
        self.lbl_stat_pend.pack(side="left", padx=(0, 14))

        self.lbl_stat_pct = ctk.CTkLabel(
            fila1, text="Cobrado: 0.0%",
            font=Fuentes.MINI, text_color=Colores.ACCENT,
        )
        self.lbl_stat_pct.pack(side="right")

        fila2 = ctk.CTkFrame(inner, fg_color="transparent")
        fila2.pack(fill="x", pady=(2, 0))

        self.lbl_stat_efectivo = ctk.CTkLabel(
            fila2, text="Efectivo: $ 0.00",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY,
        )
        self.lbl_stat_efectivo.pack(side="left", padx=(0, 14))

        self.lbl_stat_transf = ctk.CTkLabel(
            fila2, text="Transferencia: $ 0.00",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY,
        )
        self.lbl_stat_transf.pack(side="left", padx=(0, 14))

        self.lbl_stat_total = ctk.CTkLabel(
            fila2, text="Total recaudado: $ 0.00",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
        )
        self.lbl_stat_total.pack(side="right")

    # ==========================================================
    # CARGA DE DATOS
    # ==========================================================
    def _recargar_todo(self):
        self._recargar_nucleos()
        self._recargar_anios()
        self._recargar_tabla()
        self._recargar_estadisticas()

    def _recargar_nucleos(self):
        if self.nucleo_forzado is not None:
            valores = [self.nucleo_forzado] if self.nucleo_forzado else ["(Sin núcleo)"]
            self.combo_filtro_nucleo.configure(values=valores, state="readonly")
            self.combo_filtro_nucleo.set(valores[0])
            self.combo_filtro_nucleo.configure(state="disabled")
            return

        nucleos = listar_nucleos(incluir_inactivos=True)
        valores = ["Todos"] + nucleos if nucleos else ["Todos"]
        self.combo_filtro_nucleo.configure(values=valores, state="readonly")
        if self.combo_filtro_nucleo.get() not in valores:
            self.combo_filtro_nucleo.set("Todos")

    def _recargar_anios(self):
        anio_actual = datetime.now().year
        anios = set(listar_anios_pago())
        anios.update(range(anio_actual - 5, anio_actual + 2))
        try:
            anios.add(int(self.combo_anio.get()))
        except (TypeError, ValueError):
            pass
        anios = sorted(anios, reverse=True)

        valores = ["Todos"] + [str(a) for a in anios]
        self.combo_filtro_anio.configure(values=valores)
        if self.combo_filtro_anio.get() not in valores:
            self.combo_filtro_anio.set("Todos")

        valores_form = [str(a) for a in anios]
        valor_actual = self.combo_anio.get()
        self.combo_anio.configure(values=valores_form)
        if valor_actual not in valores_form:
            self.combo_anio.set(str(anio_actual))

    def _filtros_actuales(self) -> dict:
        if self.nucleo_forzado == "":
            nucleo = "__sin_nucleo__"
        elif self.nucleo_forzado:
            nucleo = self.nucleo_forzado
        else:
            nucleo = self.combo_filtro_nucleo.get()

        mes = self.combo_filtro_mes.get()
        anio = self.combo_filtro_anio.get()
        estado = self.combo_filtro_estado.get()

        return {
            "nucleo": nucleo,
            "mes": None if mes == "Todos" else mes,
            "anio": None if anio == "Todos" else anio,
            "busqueda": self.entry_buscar.get().strip() or None,
            "pagado": {"Pagados": "SI", "Pendientes": "NO"}.get(estado),
        }

    def _recargar_tabla(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        filtros = self._filtros_actuales()
        self.total_registros = contar_pagos(filtros)
        total_paginas = max(
            1,
            (self.total_registros + self.registros_por_pagina - 1)
            // self.registros_por_pagina,
        )
        if self.pagina_actual > total_paginas:
            self.pagina_actual = total_paginas

        offset = (self.pagina_actual - 1) * self.registros_por_pagina
        registros = listar_pagos_paginado(
            filtros, offset, self.registros_por_pagina
        )

        for i, p in enumerate(registros, start=offset + 1):
            neto = (p["salario_1ra"] + p["salario_2da"]) - (
                p["desc_1ra"] + p["desc_2da"]
            )
            cuota = calcular_cuota_redondeada(neto)
            pagado = p["pagado"] == "SI"

            self.tree.insert(
                "", "end", iid=str(p["id"]),
                values=(
                    i,
                    p["ci"],
                    p["nombre"],
                    p["clave_nucleo"],
                    f"{p['mes']} {p['anio']}",
                    formatear_moneda(neto),
                    formatear_moneda(cuota),
                    "SÍ" if pagado else "NO",
                    p["forma_pago"] or "—",
                ),
                tags=("pagado",) if pagado else ("pendiente",),
            )

        self.lbl_contador.configure(
            text=f"{self.total_registros} registro(s)"
        )
        self.tabla.autoajustar()
        self.lbl_pagina.configure(
            text=f"Página {self.pagina_actual} de {total_paginas}"
        )
        self.btn_prev.configure(
            state="normal" if self.pagina_actual > 1 else "disabled"
        )
        self.btn_next.configure(
            state="normal" if self.pagina_actual < total_paginas else "disabled"
        )

    def _recargar_estadisticas(self):
        stats = calcular_estadisticas(self._filtros_actuales())
        self.lbl_stat_reg.configure(text=f"Registros: {stats['total']}")
        self.lbl_stat_pag.configure(text=f"Pagados: {stats['pagaron']}")
        self.lbl_stat_pend.configure(text=f"Pendientes: {stats['no_pagaron']}")
        self.lbl_stat_pct.configure(
            text=f"Cobrado: {stats['porcentaje']:.1f}%"
        )
        self.lbl_stat_efectivo.configure(
            text=f"Efectivo: {formatear_moneda(stats['total_efectivo'])}"
        )
        self.lbl_stat_transf.configure(
            text=f"Transferencia: {formatear_moneda(stats['total_transferencia'])}"
        )
        self.lbl_stat_total.configure(
            text=f"Total recaudado: {formatear_moneda(stats['total_recaudado'])}"
        )

    # ==========================================================
    # FILTROS Y PAGINACIÓN
    # ==========================================================
    def _buscar(self):
        self.pagina_actual = 1
        self._recargar_tabla()
        self._recargar_estadisticas()

    def _limpiar_filtros(self):
        self.entry_buscar.delete(0, "end")
        self.combo_filtro_mes.set("Todos")
        self.combo_filtro_anio.set("Todos")
        self.combo_filtro_estado.set("Todos")
        if self.nucleo_forzado is None:
            self.combo_filtro_nucleo.set("Todos")
        self.pagina_actual = 1
        self._recargar_tabla()
        self._recargar_estadisticas()

    def _pagina_anterior(self):
        if self.pagina_actual > 1:
            self.pagina_actual -= 1
            self._recargar_tabla()

    def _pagina_siguiente(self):
        self.pagina_actual += 1
        self._recargar_tabla()

    # ==========================================================
    # FORMULARIO: SELECCIÓN, CÁLCULO Y GUARDADO
    # ==========================================================
    def _seleccionar_militante(self):
        if self.bloqueado:
            messagebox.showwarning(
                "Sin núcleo",
                "Su usuario no tiene un núcleo asignado.",
                parent=self,
            )
            return

        dialogo = DialogoSeleccionarMilitante(self, self.nucleo_forzado)
        self.wait_window(dialogo)

        if dialogo.seleccionado:
            self.militante_sel = dialogo.seleccionado
            self.pago_editando_id = None
            self._actualizar_label_militante()
            self._cargar_pago_existente()

    def _abrir_carga_nucleo(self):
        """Abre el alta rápida para todos los militantes de un núcleo."""
        if self.bloqueado:
            messagebox.showwarning(
                "Sin núcleo",
                "Su usuario no tiene un núcleo asignado.",
                parent=self,
            )
            return

        try:
            s1 = self._leer_numero(self.entry_s1)
            d1 = self._leer_numero(self.entry_d1)
            s2 = self._leer_numero(self.entry_s2)
            d2 = self._leer_numero(self.entry_d2)
        except ValueError:
            s1 = d1 = s2 = d2 = 0.0

        nucleo_inicial = None
        if self.nucleo_forzado is None:
            filtro = self.combo_filtro_nucleo.get().strip()
            if filtro and filtro != "Todos":
                nucleo_inicial = filtro

        datos = {
            "nucleo": nucleo_inicial,
            "mes": self.combo_mes.get(),
            "anio": self.combo_anio.get(),
            "salario_1ra": s1,
            "desc_1ra": d1,
            "salario_2da": s2,
            "desc_2da": d2,
            "pagado": bool(self.var_pagado.get()),
            "forma_pago": self.combo_forma.get(),
            "codigo_pago": self.entry_codigo.get(),
        }

        dialogo = DialogoRegistrarNucleo(
            self, self.usuario, self.nucleo_forzado, datos
        )
        self.wait_window(dialogo)

        resultado = dialogo.resultado
        if resultado["creados"] or resultado["actualizados"]:
            self._recargar_anios()
            self._recargar_tabla()
            self._recargar_estadisticas()
            self._flash_exito(
                "Carga por núcleo: "
                f"{resultado['creados']} creado(s), "
                f"{resultado['actualizados']} actualizado(s), "
                f"{resultado['omitidos']} omitido(s)."
            )

    def _actualizar_label_militante(self):
        if not self.militante_sel:
            self.lbl_militante.configure(
                text="Ninguno seleccionado",
                text_color=Colores.TEXT_SECONDARY,
            )
            return

        m = self.militante_sel
        self.lbl_militante.configure(
            text=f"{m['ci']} — {m['nombre']}\n{m['clave_nucleo']}",
            text_color=Colores.TEXT_PRIMARY,
        )

    def _al_cambiar_periodo(self):
        if self._cargando:
            return
        if self.pago_editando_id is not None:
            self.lbl_info.configure(
                text="Se moverá el registro al nuevo período al guardar.",
                text_color=Colores.WARNING,
            )
            return
        self._cargar_pago_existente()

    def _cargar_pago_existente(self):
        if self._cargando or not self.militante_sel:
            return

        mes = self.combo_mes.get()
        anio_txt = self.combo_anio.get()
        try:
            anio = int(anio_txt)
        except (TypeError, ValueError):
            return

        pago = obtener_pago(self.militante_sel["id"], mes, anio)
        if pago:
            self.pago_editando_id = pago["id"]
            self._pintar_pago(pago)
            self.lbl_info.configure(
                text="Registro existente cargado. Se actualizará al guardar.",
                text_color=Colores.WARNING,
            )
        else:
            self.pago_editando_id = None
            self._limpiar_montos()
            self.lbl_info.configure(
                text="Nuevo registro para este período.",
                text_color=Colores.TEXT_SECONDARY,
            )

    def _pintar_pago(self, pago: dict):
        self._cargando = True
        self.pago_editando_id = pago["id"]

        for entry, campo in (
            (self.entry_s1, "salario_1ra"),
            (self.entry_d1, "desc_1ra"),
            (self.entry_s2, "salario_2da"),
            (self.entry_d2, "desc_2da"),
        ):
            entry.delete(0, "end")
            entry.insert(0, self._formatear_numero(pago[campo]))

        self.var_pagado.set(pago["pagado"] == "SI")
        self.combo_forma.configure(state="normal")
        self.combo_forma.set(pago["forma_pago"] or "EFECTIVO")

        self.entry_codigo.delete(0, "end")
        if pago["codigo_pago"]:
            self.entry_codigo.insert(0, pago["codigo_pago"])

        self.entry_causa.delete(0, "end")
        if pago.get("causa_no_cotiza"):
            self.entry_causa.insert(0, pago["causa_no_cotiza"])

        self.entry_meses_atrasados.delete(0, "end")
        if pago.get("meses_atrasados"):
            self.entry_meses_atrasados.insert(0, pago["meses_atrasados"])

        for entry, campo in (
            (self.entry_atraso, "importe_atraso"),
            (self.entry_diferencia, "importe_diferencia"),
            (self.entry_devolucion, "importe_devolucion"),
            (self.entry_donacion, "importe_donacion"),
            (self.entry_adelanto, "importe_adelanto"),
        ):
            entry.delete(0, "end")
            if pago.get(campo):
                entry.insert(0, self._formatear_numero(pago[campo]))

        self._cargando = False
        self._on_pagado_cambiado()
        self._recalcular()

    def _on_pagado_cambiado(self):
        pagado = self.var_pagado.get()
        self.combo_forma.configure(state="readonly" if pagado else "disabled")

        if not pagado:
            self.frame_codigo.pack_forget()
            self.entry_codigo.delete(0, "end")
        else:
            self._on_forma_pago_cambiada()

    def _alternar_conceptos(self):
        """Muestra u oculta los conceptos adicionales del pago."""
        self._conceptos_abiertos = not self._conceptos_abiertos
        if self._conceptos_abiertos:
            self.frame_conceptos.pack(
                fill="x", pady=(2, 2), before=self.lbl_info
            )
            self.btn_conceptos.configure(text="▾ Conceptos adicionales")
        else:
            self.frame_conceptos.pack_forget()
            self.btn_conceptos.configure(text="▸ Conceptos adicionales")

    def _on_forma_pago_cambiada(self):
        if not self.var_pagado.get():
            self.frame_codigo.pack_forget()
            return

        if self.combo_forma.get() == "TRANSFERENCIA":
            self.frame_codigo.pack(
                fill="x", pady=(4, 0), before=self.lbl_info
            )
        else:
            self.frame_codigo.pack_forget()
            self.entry_codigo.delete(0, "end")

    def _recalcular(self):
        try:
            s1 = self._leer_numero(self.entry_s1)
            d1 = self._leer_numero(self.entry_d1)
            s2 = self._leer_numero(self.entry_s2)
            d2 = self._leer_numero(self.entry_d2)
            neto = (s1 + s2) - (d1 + d2)
        except ValueError:
            neto = 0.0

        cuota = calcular_cuota_redondeada(neto) if neto >= 0 else 0

        self.lbl_neto.configure(
            text=f"Neto: {formatear_moneda(neto)}",
            text_color=Colores.DANGER if neto < 0 else Colores.TEXT_PRIMARY,
        )
        self.lbl_cuota.configure(
            text=f"Cuota: {formatear_moneda(cuota)}",
            text_color=Colores.DANGER if neto < 0 else Colores.SUCCESS,
        )

    def _leer_numero(self, entry) -> float:
        return parsear_numero(entry.get())

    def _al_enfocar_numero(self, event):
        """Muestra el valor sin separadores para facilitar la edición."""
        entry = event.widget
        entry.configure(border_color=Colores.BORDER)
        try:
            valor = parsear_numero(entry.get())
        except ValueError:
            return
        entry.delete(0, "end")
        entry.insert(0, f"{valor:.2f}")
        entry.select_range(0, "end")
        entry.icursor("end")

    def _al_salir_numero(self, event):
        """Devuelve el formato de miles y dos decimales al salir del campo."""
        entry = event.widget
        texto = entry.get().strip()
        if texto:
            try:
                valor = parsear_numero(texto)
            except ValueError:
                entry.configure(border_color=Colores.DANGER)
                self._recalcular()
                return
            entry.delete(0, "end")
            entry.insert(0, formatear_numero(valor))
        entry.configure(border_color=Colores.BORDER)
        self._recalcular()

    def _limpiar_montos(self):
        for entry in (
            self.entry_s1, self.entry_d1, self.entry_s2, self.entry_d2,
            self.entry_atraso, self.entry_diferencia, self.entry_devolucion,
            self.entry_donacion, self.entry_adelanto,
            self.entry_causa, self.entry_meses_atrasados,
        ):
            entry.delete(0, "end")
            entry.configure(border_color=Colores.BORDER)

        self.var_pagado.set(False)
        self.combo_forma.configure(state="normal")
        self.combo_forma.set("EFECTIVO")
        self.entry_codigo.delete(0, "end")
        self._on_pagado_cambiado()
        self._recalcular()

    def _limpiar_formulario(self):
        self.militante_sel = None
        self.pago_editando_id = None
        self._actualizar_label_militante()
        self._limpiar_montos()
        self.lbl_info.configure(
            text="", text_color=Colores.TEXT_SECONDARY
        )

    def _guardar(self):
        if self.bloqueado:
            messagebox.showwarning(
                "Sin núcleo",
                "Su usuario no tiene un núcleo asignado.",
                parent=self,
            )
            return

        if not self.militante_sel:
            messagebox.showwarning(
                "Falta el militante",
                "Seleccione un militante antes de guardar.",
                parent=self,
            )
            return

        if (self.nucleo_forzado
                and self.militante_sel.get("clave_nucleo") != self.nucleo_forzado):
            messagebox.showerror(
                "Permiso denegado",
                "Solo puede registrar pagos de los militantes de su núcleo.",
                parent=self,
            )
            return

        mes = self.combo_mes.get()
        anio_txt = self.combo_anio.get()
        try:
            anio = int(anio_txt)
        except (TypeError, ValueError):
            messagebox.showwarning(
                "Período inválido",
                "Seleccione un mes y un año válidos.",
                parent=self,
            )
            return

        try:
            s1 = self._leer_numero(self.entry_s1)
            d1 = self._leer_numero(self.entry_d1)
            s2 = self._leer_numero(self.entry_s2)
            d2 = self._leer_numero(self.entry_d2)
        except ValueError:
            messagebox.showwarning(
                "Valor inválido",
                "Use solo números positivos. Se aceptan formatos como "
                "1600, 1,600.00 o 1.600,00.",
                parent=self,
            )
            return

        if (s1 + s2) - (d1 + d2) < 0:
            messagebox.showwarning(
                "Datos inconsistentes",
                "Los descuentos no pueden superar los salarios.",
                parent=self,
            )
            return

        try:
            importe_atraso = self._leer_numero(self.entry_atraso)
            importe_diferencia = self._leer_numero(self.entry_diferencia)
            importe_devolucion = self._leer_numero(self.entry_devolucion)
            importe_donacion = self._leer_numero(self.entry_donacion)
            importe_adelanto = self._leer_numero(self.entry_adelanto)
        except ValueError:
            messagebox.showwarning(
                "Valor inválido",
                "Los conceptos adicionales deben ser números positivos.",
                parent=self,
            )
            return

        pagado = "SI" if self.var_pagado.get() else "NO"
        forma = None
        codigo = ""

        if pagado == "SI":
            forma = self.combo_forma.get().strip().upper()
            if forma not in FORMAS_PAGO:
                messagebox.showwarning(
                    "Falta la forma de pago",
                    "Seleccione Efectivo o Transferencia.",
                    parent=self,
                )
                return
            if forma == "TRANSFERENCIA":
                codigo = self.entry_codigo.get().strip()

        datos = {
            "pago_id": self.pago_editando_id,
            "militante_id": self.militante_sel["id"],
            "salario_1ra": s1,
            "desc_1ra": d1,
            "salario_2da": s2,
            "desc_2da": d2,
            "pagado": pagado,
            "forma_pago": forma,
            "codigo_pago": codigo,
            "causa_no_cotiza": self.entry_causa.get().strip(),
            "meses_atrasados": self.entry_meses_atrasados.get().strip(),
            "importe_atraso": importe_atraso,
            "importe_diferencia": importe_diferencia,
            "importe_devolucion": importe_devolucion,
            "importe_donacion": importe_donacion,
            "importe_adelanto": importe_adelanto,
            "mes": mes,
            "anio": anio,
        }

        era_existente = self.pago_editando_id is not None
        ok, msg = guardar_pago(datos, self.usuario)

        if not ok:
            messagebox.showerror("No se pudo guardar", msg, parent=self)
            return

        self._recargar_anios()
        self._recargar_tabla()
        self._recargar_estadisticas()

        if era_existente:
            self._flash_exito(msg)
        else:
            self.militante_sel = None
            self.pago_editando_id = None
            self._actualizar_label_militante()
            self._limpiar_montos()
            self.lbl_info.configure(
                text=f"{msg} Ya puede registrar el próximo militante.",
                text_color=Colores.SUCCESS,
            )
            self.btn_buscar_militante.focus_set()

    def _flash_exito(self, mensaje: str):
        self.lbl_info.configure(
            text=f"{mensaje}", text_color=Colores.SUCCESS
        )
        if self._flash_job is not None:
            try:
                self.after_cancel(self._flash_job)
            except Exception:
                pass
        self._flash_job = self.after(4000, self._limpiar_flash)

    def _limpiar_flash(self):
        self._flash_job = None
        if not self.winfo_exists():
            return
        self.lbl_info.configure(text="", text_color=Colores.TEXT_SECONDARY)

    def destroy(self):
        if getattr(self, "_flash_job", None) is not None:
            try:
                self.after_cancel(self._flash_job)
            except Exception:
                pass
            self._flash_job = None
        super().destroy()

    # ==========================================================
    # EDICIÓN / ELIMINACIÓN DESDE LA TABLA
    # ==========================================================
    def _editar_seleccionado(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo(
                "Sin selección",
                "Seleccione un registro de la tabla.",
                parent=self,
            )
            return

        pago = obtener_pago_por_id(int(sel[0]))
        if not pago:
            messagebox.showerror(
                "Error", "El registro ya no existe.", parent=self
            )
            self._recargar_tabla()
            return

        if self.nucleo_forzado and pago["clave_nucleo"] != self.nucleo_forzado:
            messagebox.showerror(
                "Permiso denegado",
                "No puede editar registros de otro núcleo.",
                parent=self,
            )
            return

        self.militante_sel = {
            "id": pago["militante_id"],
            "ci": pago["ci"],
            "nombre": pago["nombre"],
            "clave_nucleo": pago["clave_nucleo"],
        }
        self.pago_editando_id = pago["id"]
        self._actualizar_label_militante()

        self._cargando = True
        self.combo_mes.set(pago["mes"])
        self.combo_anio.set(str(pago["anio"]))
        self._cargando = False

        self._pintar_pago(pago)
        self.lbl_info.configure(
            text="Editando registro existente.",
            text_color=Colores.ACCENT,
        )

    def _eliminar_seleccionado(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo(
                "Sin selección",
                "Seleccione un registro de la tabla.",
                parent=self,
            )
            return

        pago_id = int(sel[0])
        pago = obtener_pago_por_id(pago_id)
        if not pago:
            messagebox.showerror(
                "Error", "El registro ya no existe.", parent=self
            )
            self._recargar_tabla()
            return

        if self.nucleo_forzado and pago["clave_nucleo"] != self.nucleo_forzado:
            messagebox.showerror(
                "Permiso denegado",
                "No puede eliminar registros de otro núcleo.",
                parent=self,
            )
            return

        if not messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar el registro de {pago['nombre']} "
            f"para {pago['mes']} {pago['anio']}?",
            parent=self,
            icon="warning",
        ):
            return

        ok, msg = eliminar_pago(pago_id, self.usuario)
        if not ok:
            messagebox.showerror("Error", msg, parent=self)
            return

        self._recargar_tabla()
        self._recargar_estadisticas()

        if self.militante_sel:
            self._cargar_pago_existente()

        self._flash_exito(msg)

    # ==========================================================
    # UTILIDADES
    # ==========================================================
    @staticmethod
    def _formatear_numero(valor) -> str:
        return formatear_numero(valor)

    # ==========================================================
    # EVENTOS DE PÁGINA
    # ==========================================================
    def on_mostrar(self):
        self._recargar_todo()

    def refrescar(self):
        self._recargar_todo()
