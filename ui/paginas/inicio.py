"""
ui/paginas/inicio.py
Panel de inicio: resumen de métricas, actividad reciente y accesos rápidos.
"""
from datetime import datetime

import customtkinter as ctk

from ui.paginas.base import PaginaBase
from ui.estilos import Colores, Fuentes, Dim
from ui.widgets.tabla import configurar_estilo_treeview, TablaScroll
from core.roles import SECRETARIO_NUCLEO, display_rol, tiene_permiso
from core.utils import formatear_moneda
from core.business_logic import (
    calcular_cuota_redondeada,
    calcular_estadisticas,
    contar_militantes,
    listar_nucleos,
    listar_pagos_paginado,
)


class PaginaInicio(PaginaBase):
    NOMBRE = "inicio"
    ETIQUETA = "Inicio"
    ICONO = ""
    PERMISO = None  # Visible para todos

    # ==========================================================
    # CONSTRUCCIÓN
    # ==========================================================
    def _construir_layout(self):
        super()._construir_layout()

        self.nucleo_forzado = None
        if self.usuario.get("rol") == SECRETARIO_NUCLEO:
            self.nucleo_forzado = (self.usuario.get("nucleo_dirige") or "").strip()

        self.scroll = ctk.CTkScrollableFrame(
            self.frame_contenido, fg_color="transparent",
        )
        self.scroll.pack(fill="both", expand=True)

        self._construir_bienvenida()
        self._construir_kpis()
        self._construir_zona_inferior()

        self._recargar_dashboard()

    # ----------------------------------------------------------
    def _construir_bienvenida(self):
        card = ctk.CTkFrame(
            self.scroll, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        card.pack(fill="x")
        card.grid_columnconfigure(0, weight=1)

        info = ctk.CTkFrame(card, fg_color="transparent")
        info.grid(row=0, column=0, sticky="w", padx=22, pady=16)

        self.lbl_bienvenida = ctk.CTkLabel(
            info, text="", font=Fuentes.TITULO_GRANDE,
            text_color=Colores.TEXT_PRIMARY, anchor="w",
        )
        self.lbl_bienvenida.pack(anchor="w")

        self.lbl_rol = ctk.CTkLabel(
            info, text="", font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_SECONDARY, anchor="w",
        )
        self.lbl_rol.pack(anchor="w", pady=(4, 0))

        filtro = ctk.CTkFrame(card, fg_color="transparent")
        filtro.grid(row=0, column=1, sticky="e", padx=22, pady=16)

        ctk.CTkLabel(
            filtro, text="Núcleo:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_SECONDARY,
        ).pack(side="left", padx=(0, 6))

        self.combo_nucleo = ctk.CTkComboBox(
            filtro, values=["Todos"], width=190, height=32,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._recargar_dashboard(),
        )
        self.combo_nucleo.pack(side="left")

        if self.nucleo_forzado is not None:
            valor = self.nucleo_forzado or "(Sin núcleo)"
            self.combo_nucleo.configure(values=[valor])
            self.combo_nucleo.set(valor)
            self.combo_nucleo.configure(state="disabled")
        else:
            self.combo_nucleo.set("Todos")

    # ----------------------------------------------------------
    def _crear_tarjeta_kpi(self, parent, columna, titulo, color):
        card = ctk.CTkFrame(
            parent, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        card.grid(
            row=0, column=columna, sticky="nsew",
            padx=(0, 8) if columna < 4 else 0,
        )

        ctk.CTkLabel(
            card, text=titulo, font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 2))

        valor = ctk.CTkLabel(
            card, text="0", font=Fuentes.KPI,
            text_color=color, anchor="w",
        )
        valor.pack(fill="x", padx=14)

        detalle = ctk.CTkLabel(
            card, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w",
            wraplength=190, justify="left",
        )
        detalle.pack(fill="x", padx=14, pady=(2, 12))

        return valor, detalle

    def _construir_kpis(self):
        frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        frame.pack(fill="x", pady=(12, 0))

        for i in range(5):
            frame.grid_columnconfigure(i, weight=1, uniform="kpi")

        self.lbl_kpi_militantes, self.lbl_det_militantes = self._crear_tarjeta_kpi(
            frame, 0, "MILITANTES", Colores.ACCENT
        )
        self.lbl_kpi_registros, self.lbl_det_registros = self._crear_tarjeta_kpi(
            frame, 1, "REGISTROS", Colores.TEXT_PRIMARY
        )
        self.lbl_kpi_pagados, self.lbl_det_pagados = self._crear_tarjeta_kpi(
            frame, 2, "PAGADOS", Colores.SUCCESS
        )
        self.lbl_kpi_pendientes, self.lbl_det_pendientes = self._crear_tarjeta_kpi(
            frame, 3, "PENDIENTES", Colores.DANGER
        )
        self.lbl_kpi_recaudado, self.lbl_det_recaudado = self._crear_tarjeta_kpi(
            frame, 4, "RECAUDADO", Colores.SUCCESS
        )

    # ----------------------------------------------------------
    def _construir_zona_inferior(self):
        fila = ctk.CTkFrame(self.scroll, fg_color="transparent")
        fila.pack(fill="both", expand=True, pady=(12, 0))
        fila.grid_columnconfigure(0, weight=3)
        fila.grid_columnconfigure(1, weight=1)

        # ---- Actividad reciente ----
        card_act = ctk.CTkFrame(
            fila, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        card_act.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        cabecera = ctk.CTkFrame(card_act, fg_color="transparent")
        cabecera.pack(fill="x", padx=16, pady=(14, 8))

        ctk.CTkLabel(
            cabecera, text="ACTIVIDAD RECIENTE",
            font=Fuentes.ENCABEZADO, text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.lbl_actividad_total = ctk.CTkLabel(
            cabecera, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
        )
        self.lbl_actividad_total.pack(side="right")

        configurar_estilo_treeview("Inicio")

        self.tabla_actividad = TablaScroll(
            card_act,
            columnas=("nombre", "nucleo", "periodo", "cuota", "forma", "estado"),
            encabezados={
                "nombre": "Militante",
                "nucleo": "Núcleo",
                "periodo": "Período",
                "cuota": "Cuota",
                "forma": "Forma",
                "estado": "Estado",
            },
            estilo="Inicio",
            height=6,
            anchos_minimos={
                "nombre": 180, "nucleo": 90, "periodo": 90,
                "cuota": 80, "forma": 100, "estado": 80,
            },
            anchos_maximos={
                "nombre": 360, "nucleo": 180, "periodo": 130,
                "cuota": 110, "forma": 150, "estado": 100,
            },
            anchors={
                "nombre": "w", "nucleo": "center", "periodo": "center",
                "cuota": "e", "forma": "center", "estado": "center",
            },
            pesos={"nombre": 3, "nucleo": 1},
        )
        self.tabla_actividad.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        self.tree_actividad = self.tabla_actividad.tree
        self.tree_actividad.tag_configure("pagado", foreground=Colores.SUCCESS)
        self.tree_actividad.tag_configure("pendiente", foreground=Colores.DANGER)

        # ---- Columna lateral ----
        lateral = ctk.CTkFrame(fila, fg_color="transparent")
        lateral.grid(row=0, column=1, sticky="nsew")

        self._construir_resumen(lateral)
        self._construir_acciones(lateral)

    def _construir_resumen(self, parent):
        card = ctk.CTkFrame(
            parent, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        card.pack(fill="x")

        ctk.CTkLabel(
            card, text="RESUMEN DE COBRANZA",
            font=Fuentes.ENCABEZADO, text_color=Colores.TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 6))

        self.progress_cobranza = ctk.CTkProgressBar(
            card, height=10, progress_color=Colores.SUCCESS,
            fg_color=Colores.BG_CARD_ALT,
        )
        self.progress_cobranza.set(0)
        self.progress_cobranza.pack(fill="x", padx=16, pady=(2, 5))

        self.lbl_porcentaje = ctk.CTkLabel(
            card, text="0.0% cobrado", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.SUCCESS, anchor="w",
        )
        self.lbl_porcentaje.pack(fill="x", padx=16, pady=(0, 8))

        self.lbl_res_efectivo = self._fila_resumen(card, "Efectivo")
        self.lbl_res_transferencia = self._fila_resumen(card, "Transferencia")
        self.lbl_res_total = self._fila_resumen(card, "Total recaudado", True)
        self.lbl_res_anio = self._fila_resumen(card, "Recaudado este año")

        ctk.CTkFrame(card, fg_color="transparent", height=6).pack(fill="x")

    def _fila_resumen(self, parent, etiqueta, destacada=False):
        fila = ctk.CTkFrame(parent, fg_color="transparent")
        fila.pack(fill="x", padx=16, pady=2)

        ctk.CTkLabel(
            fila, text=etiqueta,
            font=Fuentes.PEQUENA_BOLD if destacada else Fuentes.MINI,
            text_color=Colores.TEXT_PRIMARY if destacada else Colores.TEXT_SECONDARY,
        ).pack(side="left")

        valor = ctk.CTkLabel(
            fila, text="$ 0.00",
            font=Fuentes.PEQUENA_BOLD if destacada else Fuentes.MINI,
            text_color=Colores.TEXT_PRIMARY if destacada else Colores.TEXT_SECONDARY,
        )
        valor.pack(side="right")
        return valor

    def _construir_acciones(self, parent):
        card = ctk.CTkFrame(
            parent, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        card.pack(fill="x", pady=(10, 0))

        ctk.CTkLabel(
            card, text="ACCESOS RÁPIDOS",
            font=Fuentes.ENCABEZADO, text_color=Colores.TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 8))

        acciones = (
            ("registrar_pagos", "Registrar cotización", "cotizacion",
             Colores.SUCCESS, Colores.SUCCESS_HOVER),
            ("generar_reportes", "Reportes de cotización", "reportes",
             Colores.WARNING, Colores.WARNING_HOVER),
            ("gestionar_militantes", "Gestionar militantes", "militantes",
             Colores.ACCENT, Colores.ACCENT_HOVER),
            ("gestionar_usuarios", "Configuración", "configuracion",
             Colores.INFO, Colores.INFO_HOVER),
        )

        creadas = 0
        for permiso, texto, destino, color, hover in acciones:
            if not tiene_permiso(self.usuario.get("rol"), permiso):
                continue
            ctk.CTkButton(
                card, text=texto,
                command=lambda d=destino: self.app._cambiar_pagina(d),
                height=34, font=Fuentes.PEQUENA_BOLD,
                fg_color=color, hover_color=hover,
                corner_radius=Dim.RADIUS_SM,
            ).pack(fill="x", padx=16, pady=3)
            creadas += 1

        if creadas == 0:
            ctk.CTkLabel(
                card, text="No hay acciones disponibles para su rol.",
                font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY,
                wraplength=240, justify="left",
            ).pack(fill="x", padx=16, pady=(0, 14))
        else:
            ctk.CTkFrame(card, fg_color="transparent", height=8).pack(fill="x")

    # ==========================================================
    # DATOS
    # ==========================================================
    def _filtros(self) -> dict:
        if self.nucleo_forzado is not None:
            if not self.nucleo_forzado:
                return {"nucleo": "__sin_nucleo__"}
            return {"nucleo": self.nucleo_forzado}

        seleccion = self.combo_nucleo.get()
        if seleccion and seleccion != "Todos":
            return {"nucleo": seleccion}
        return {}

    def _recargar_dashboard(self):
        if not self.winfo_exists():
            return

        if self.nucleo_forzado is None:
            nucleos = ["Todos"] + listar_nucleos(incluir_inactivos=True)
            self.combo_nucleo.configure(values=nucleos)
            if self.combo_nucleo.get() not in nucleos:
                self.combo_nucleo.set("Todos")

        filtros = self._filtros()
        stats = calcular_estadisticas(filtros)
        militantes = contar_militantes(filtros.get("nucleo"))
        stats_anio = calcular_estadisticas(
            {**filtros, "anio": str(datetime.now().year)}
        )

        # Bienvenida
        nombre = self.usuario.get("nombre_completo", "")
        self.lbl_bienvenida.configure(text=f"Bienvenido/a, {nombre}")
        self.lbl_rol.configure(
            text=f"Rol: {display_rol(self.usuario.get('rol', ''))}"
                 f"   |   {datetime.now().strftime('%d/%m/%Y')}"
        )

        # Tarjetas KPI
        self.lbl_kpi_militantes.configure(text=str(militantes))
        self.lbl_det_militantes.configure(text="militantes activos")

        self.lbl_kpi_registros.configure(text=str(stats["total"]))
        self.lbl_det_registros.configure(text="registros de cotización")

        self.lbl_kpi_pagados.configure(text=str(stats["pagaron"]))
        self.lbl_det_pagados.configure(
            text=f"{stats['porcentaje']:.1f}% del total"
        )

        self.lbl_kpi_pendientes.configure(text=str(stats["no_pagaron"]))
        self.lbl_det_pendientes.configure(text="pendientes de cobro")

        self.lbl_kpi_recaudado.configure(
            text=formatear_moneda(stats["total_recaudado"])
        )
        self.lbl_det_recaudado.configure(
            text=f"Efectivo {formatear_moneda(stats['total_efectivo'])}"
        )

        # Resumen
        self.progress_cobranza.set(min(1.0, stats["porcentaje"] / 100))
        self.lbl_porcentaje.configure(
            text=f"{stats['porcentaje']:.1f}% cobrado"
        )
        self.lbl_res_efectivo.configure(
            text=formatear_moneda(stats["total_efectivo"])
        )
        self.lbl_res_transferencia.configure(
            text=formatear_moneda(stats["total_transferencia"])
        )
        self.lbl_res_total.configure(
            text=formatear_moneda(stats["total_recaudado"])
        )
        self.lbl_res_anio.configure(
            text=formatear_moneda(stats_anio["total_recaudado"])
        )

        # Actividad reciente
        self._recargar_actividad(filtros)

    def _recargar_actividad(self, filtros):
        self.tabla_actividad.limpiar()
        registros = listar_pagos_paginado(filtros, 0, 6)

        for p in registros:
            neto = (p["salario_1ra"] + p["salario_2da"]) - (
                p["desc_1ra"] + p["desc_2da"]
            )
            cuota = calcular_cuota_redondeada(neto)
            pagado = p["pagado"] == "SI"

            self.tabla_actividad.insertar(
                valores=(
                    p["nombre"],
                    p["clave_nucleo"],
                    f"{p['mes']} {p['anio']}",
                    formatear_moneda(cuota),
                    p["forma_pago"] or "-",
                    "Pagado" if pagado else "Pendiente",
                ),
                tags=("pagado",) if pagado else ("pendiente",),
            )

        if registros:
            self.lbl_actividad_total.configure(
                text=f"Últimos {len(registros)} movimientos"
            )
        else:
            self.lbl_actividad_total.configure(text="Sin movimientos registrados")

        self.tabla_actividad.autoajustar()

    # ==========================================================
    # EVENTOS DE PÁGINA
    # ==========================================================
    def on_mostrar(self):
        self._recargar_dashboard()

    def refrescar(self):
        self._recargar_dashboard()
