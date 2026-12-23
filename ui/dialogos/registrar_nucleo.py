"""
ui/dialogos/registrar_nucleo.py
Alta rápida de cotizaciones para todos los militantes de un núcleo.
"""
from datetime import datetime

import customtkinter as ctk
from tkinter import messagebox

from ui.estilos import Colores, Fuentes, Dim
from ui.widgets import ToolTip
from ui.widgets.tabla import configurar_estilo_treeview, TablaScroll
from core.business_logic import (
    FORMAS_PAGO,
    calcular_cuota_redondeada,
    listar_anios_pago,
    listar_militantes,
    listar_nucleos,
    obtener_pago,
    registrar_pagos_nucleo,
)
from core.roles import SECRETARIO_NUCLEO
from core.utils import (
    MESES,
    formatear_moneda,
    formatear_numero,
    parsear_numero,
)


class DialogoRegistrarNucleo(ctk.CTkToplevel):
    """Registra la misma cotización para varios militantes de un núcleo."""

    def __init__(self, master, usuario: dict, nucleo_forzado: str | None = None,
                 datos_iniciales: dict | None = None):
        super().__init__(master)
        self.usuario = usuario or {}
        self.nucleo_forzado = (nucleo_forzado or "").strip() or None
        self.datos_iniciales = dict(datos_iniciales or {})

        self.resultado = {
            "creados": 0,
            "actualizados": 0,
            "omitidos": 0,
            "errores": [],
        }
        self._militantes = {}
        self._existentes = set()

        self.title("Registrar núcleo completo")
        ancho = min(980, self.winfo_screenwidth() - 80)
        alto = min(670, self.winfo_screenheight() - 100)
        self.geometry(f"{ancho}x{alto}")
        self.minsize(820, 560)
        self.configure(fg_color=Colores.BG_APP)
        self.transient(master.winfo_toplevel())
        self.grab_set()
        self._centrar(ancho, alto)

        self._construir_ui()
        self._cargar_nucleos()
        self._cargar_militantes()

    # ----------------------------------------------------------
    def _centrar(self, ancho, alto):
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (ancho // 2)
        y = (self.winfo_screenheight() // 2) - (alto // 2)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")

    # ==========================================================
    # CONSTRUCCIÓN
    # ==========================================================
    def _construir_ui(self):
        header = ctk.CTkFrame(
            self, fg_color=Colores.PRIMARY, corner_radius=0, height=58,
        )
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header, text="REGISTRAR NÚCLEO COMPLETO",
            font=Fuentes.SUBTITULO, text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left", padx=20)

        ctk.CTkLabel(
            header, text="Alta rápida de cotizaciones",
            font=Fuentes.PEQUENA, text_color=Colores.TEXT_ON_DARK,
        ).pack(side="right", padx=20)

        # El pie se empaqueta antes que la tabla para que siempre quede visible.
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", side="bottom", padx=15, pady=(6, 12))

        ctk.CTkButton(
            footer, text="Seleccionar todos",
            command=self._seleccionar_todos,
            width=135, height=34, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            footer, text="Quitar selección",
            command=self._quitar_seleccion,
            width=135, height=34, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left")

        self.btn_registrar = ctk.CTkButton(
            footer, text="REGISTRAR SELECCIONADOS",
            command=self._registrar,
            width=220, height=38, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_registrar.pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            footer, text="CANCELAR", command=self.destroy,
            width=120, height=38, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.DANGER, hover_color=Colores.DANGER_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="right")

        # --- Configuración ---
        config = ctk.CTkFrame(
            self, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        config.pack(fill="x", side="top", padx=15, pady=(12, 8))

        fila1 = ctk.CTkFrame(config, fg_color="transparent")
        fila1.pack(fill="x", padx=14, pady=(12, 4))

        ctk.CTkLabel(
            fila1, text="Núcleo:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.combo_nucleo = ctk.CTkComboBox(
            fila1, values=["(Sin núcleos)"], width=210, height=30,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._cargar_militantes(),
        )
        self.combo_nucleo.pack(side="left", padx=(4, 14))

        ctk.CTkLabel(
            fila1, text="Período:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.combo_mes = ctk.CTkComboBox(
            fila1, values=MESES, width=120, height=30,
            font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._al_cambiar_periodo(),
        )
        self.combo_mes.pack(side="left", padx=(4, 6))

        anios = {datetime.now().year, datetime.now().year + 1}
        anios.update(listar_anios_pago())
        self.combo_anio = ctk.CTkComboBox(
            fila1, values=[str(a) for a in sorted(anios, reverse=True)],
            width=90, height=30, font=Fuentes.PEQUENA, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._al_cambiar_periodo(),
        )
        self.combo_anio.pack(side="left")

        self.var_pagado = ctk.BooleanVar(value=False)
        self.switch_pagado = ctk.CTkSwitch(
            fila1, text="Pagado", variable=self.var_pagado,
            command=self._on_pagado_cambiado,
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
            progress_color=Colores.SUCCESS,
        )
        self.switch_pagado.pack(side="right")

        # --- Salarios y descuentos ---
        fila2 = ctk.CTkFrame(config, fg_color="transparent")
        fila2.pack(fill="x", padx=14, pady=(2, 4))
        for i in range(4):
            fila2.grid_columnconfigure(i, weight=1, uniform="monto")

        self.entry_s1 = self._crear_entry_monto(
            fila2, "Salario 1ra", 0, 0
        )
        self.entry_d1 = self._crear_entry_monto(
            fila2, "Descuento 1ra", 0, 1
        )
        self.entry_s2 = self._crear_entry_monto(
            fila2, "Salario 2da", 0, 2
        )
        self.entry_d2 = self._crear_entry_monto(
            fila2, "Descuento 2da", 0, 3
        )

        # --- Forma de pago ---
        fila3 = ctk.CTkFrame(config, fg_color="transparent")
        fila3.pack(fill="x", padx=14, pady=(2, 8))

        ctk.CTkLabel(
            fila3, text="Forma:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.combo_forma = ctk.CTkComboBox(
            fila3, values=list(FORMAS_PAGO), width=160, height=30,
            font=Fuentes.PEQUENA, state="disabled",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._on_forma_cambiada(),
        )
        self.combo_forma.pack(side="left", padx=(4, 14))
        self.combo_forma.set("EFECTIVO")

        self.lbl_codigo = ctk.CTkLabel(
            fila3, text="Código transferencia:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        )
        self.entry_codigo = ctk.CTkEntry(
            fila3, width=220, height=30, font=Fuentes.PEQUENA,
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )

        self.var_actualizar = ctk.BooleanVar(value=False)
        self.chk_actualizar = ctk.CTkCheckBox(
            fila3, text="Actualizar registros existentes",
            variable=self.var_actualizar,
            command=self._al_cambiar_actualizar,
            font=Fuentes.PEQUENA, text_color=Colores.TEXT_PRIMARY,
            fg_color=Colores.WARNING, hover_color=Colores.WARNING_HOVER,
        )
        self.chk_actualizar.pack(side="right")
        ToolTip(
            self.chk_actualizar,
            "Si está marcado, los registros que ya existan para el período "
            "se sobrescribirán con estos valores.",
        )

        # --- Tabla de militantes ---
        tabla_card = ctk.CTkFrame(
            self, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        tabla_card.pack(fill="both", expand=True, padx=15, pady=(0, 4))

        cabecera = ctk.CTkFrame(tabla_card, fg_color="transparent")
        cabecera.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            cabecera, text="MILITANTES DEL NÚCLEO",
            font=Fuentes.ENCABEZADO, text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.lbl_seleccion = ctk.CTkLabel(
            cabecera, text="0 de 0 seleccionados",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY,
        )
        self.lbl_seleccion.pack(side="right")

        configurar_estilo_treeview("RegistrarNucleo")

        self.tabla = TablaScroll(
            tabla_card,
            columnas=("estado", "ci", "nombre", "cuota"),
            encabezados={
                "estado": "Estado",
                "ci": "CI",
                "nombre": "Nombre y Apellidos",
                "cuota": "Cuota",
            },
            estilo="RegistrarNucleo",
            height=8,
            anchos_minimos={
                "estado": 85, "ci": 105, "nombre": 240, "cuota": 90,
            },
            anchos_maximos={
                "estado": 110, "ci": 150, "nombre": 520, "cuota": 120,
            },
            anchors={
                "estado": "center", "ci": "e", "nombre": "w", "cuota": "e",
            },
            pesos={"nombre": 4, "ci": 1},
        )
        self.tabla.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.tree = self.tabla.tree
        self.tree.configure(selectmode="extended")
        self.tree.tag_configure("nuevo", foreground=Colores.SUCCESS)
        self.tree.tag_configure("existente", foreground=Colores.WARNING)
        self.tree.bind("<<TreeviewSelect>>", self._actualizar_seleccion)

        self._aplicar_datos_iniciales()
        self._on_pagado_cambiado()

    def _crear_entry_monto(self, parent, etiqueta, fila, columna):
        celda = ctk.CTkFrame(parent, fg_color="transparent")
        celda.grid(
            row=fila, column=columna, sticky="ew",
            padx=(0, 4) if columna == 0 else
            ((4, 0) if columna == 3 else 4),
        )

        ctk.CTkLabel(
            celda, text=etiqueta, font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY, anchor="w",
        ).pack(fill="x")

        entry = ctk.CTkEntry(
            celda, height=30, font=Fuentes.NORMAL, justify="right",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )
        entry.pack(fill="x", pady=(1, 0))
        entry.bind("<FocusIn>", self._al_enfocar_monto)
        entry.bind("<FocusOut>", self._al_salir_monto)
        entry.bind("<KeyRelease>", lambda e: self._actualizar_cuotas())
        return entry

    def _aplicar_datos_iniciales(self):
        datos = self.datos_iniciales
        self.combo_mes.set(datos.get("mes") or MESES[datetime.now().month - 1])
        anio = str(datos.get("anio") or datetime.now().year)
        self.combo_anio.set(anio)

        valores = (
            (self.entry_s1, datos.get("salario_1ra", 0)),
            (self.entry_d1, datos.get("desc_1ra", 0)),
            (self.entry_s2, datos.get("salario_2da", 0)),
            (self.entry_d2, datos.get("desc_2da", 0)),
        )
        for entry, valor in valores:
            entry.delete(0, "end")
            entry.insert(0, formatear_numero(valor))

        self.var_pagado.set(bool(datos.get("pagado", False)))
        forma = str(datos.get("forma_pago") or "EFECTIVO").upper()
        if forma not in FORMAS_PAGO:
            forma = "EFECTIVO"
        self.combo_forma.set(forma)
        self.entry_codigo.delete(0, "end")
        self.entry_codigo.insert(0, str(datos.get("codigo_pago") or ""))

    # ==========================================================
    # CARGA DE DATOS
    # ==========================================================
    def _cargar_nucleos(self):
        nucleos = listar_nucleos()
        if self.nucleo_forzado is not None:
            valor = self.nucleo_forzado or "(Sin núcleo)"
            self.combo_nucleo.configure(values=[valor])
            self.combo_nucleo.set(valor)
            self.combo_nucleo.configure(state="disabled")
            return

        valores = nucleos or ["(Sin núcleos)"]
        self.combo_nucleo.configure(values=valores)
        elegido = self.datos_iniciales.get("nucleo")
        if elegido in valores:
            self.combo_nucleo.set(elegido)
        else:
            self.combo_nucleo.set(valores[0])

    def _nucleo_actual(self) -> str:
        valor = self.combo_nucleo.get().strip()
        if valor in ("", "(Sin núcleos)", "(Sin núcleo)"):
            return ""
        return valor

    def _periodo_actual(self):
        mes = self.combo_mes.get().strip()
        try:
            anio = int(self.combo_anio.get())
        except (TypeError, ValueError):
            return mes, None
        return mes, anio

    def _cargar_militantes(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._militantes.clear()
        self._existentes.clear()

        nucleo = self._nucleo_actual()
        mes, anio = self._periodo_actual()

        if not nucleo or anio is None:
            self.lbl_seleccion.configure(text="0 de 0 seleccionados")
            self.tabla.autoajustar()
            return

        militantes = listar_militantes(nucleo)
        nuevos = []
        for m in militantes:
            iid = str(m["id"])
            self._militantes[iid] = m
            existente = obtener_pago(m["id"], mes, anio)
            if existente:
                self._existentes.add(iid)

            estado = "Ya existe" if existente else "Nuevo"
            self.tree.insert(
                "", "end", iid=iid,
                values=(estado, m["ci"], m["nombre"], ""),
                tags=("existente",) if existente else ("nuevo",),
            )
            if not existente:
                nuevos.append(iid)

        self._actualizar_cuotas()
        if nuevos:
            self.tree.selection_set(nuevos)
            self.tree.see(nuevos[0])
        self._actualizar_seleccion()
        self.tabla.autoajustar()

    def _al_cambiar_periodo(self):
        self._cargar_militantes()

    # ==========================================================
    # FORMATO DE MONTOS
    # ==========================================================
    def _leer_monto(self, entry) -> float:
        return parsear_numero(entry.get())

    def _al_enfocar_monto(self, event):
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

    def _al_salir_monto(self, event):
        entry = event.widget
        texto = entry.get().strip()
        if texto:
            try:
                valor = parsear_numero(texto)
            except ValueError:
                entry.configure(border_color=Colores.DANGER)
                self._actualizar_cuotas()
                return
            entry.delete(0, "end")
            entry.insert(0, formatear_numero(valor))
        entry.configure(border_color=Colores.BORDER)
        self._actualizar_cuotas()

    def _valores_montos(self):
        return (
            self._leer_monto(self.entry_s1),
            self._leer_monto(self.entry_d1),
            self._leer_monto(self.entry_s2),
            self._leer_monto(self.entry_d2),
        )

    def _actualizar_cuotas(self):
        try:
            s1, d1, s2, d2 = self._valores_montos()
            neto = (s1 + s2) - (d1 + d2)
            if neto < 0:
                neto = 0
            cuota = formatear_moneda(calcular_cuota_redondeada(neto))
        except ValueError:
            cuota = "Valor inválido"

        for iid in self.tree.get_children():
            self.tree.set(iid, "cuota", cuota)

    # ==========================================================
    # ESTADO DEL FORMULARIO
    # ==========================================================
    def _on_pagado_cambiado(self):
        pagado = self.var_pagado.get()
        self.combo_forma.configure(state="readonly" if pagado else "disabled")
        if pagado:
            self._on_forma_cambiada()
        else:
            self.entry_codigo.delete(0, "end")
            self._ocultar_codigo()

    def _on_forma_cambiada(self):
        if not self.var_pagado.get():
            self._ocultar_codigo()
            return
        if self.combo_forma.get().strip().upper() == "TRANSFERENCIA":
            self.lbl_codigo.pack(side="left", padx=(0, 4))
            self.entry_codigo.pack(side="left")
        else:
            self.entry_codigo.delete(0, "end")
            self._ocultar_codigo()

    def _ocultar_codigo(self):
        self.lbl_codigo.pack_forget()
        self.entry_codigo.pack_forget()

    def _actualizar_seleccion(self, event=None):
        total = len(self.tree.get_children())
        seleccionados = len(self.tree.selection())
        self.lbl_seleccion.configure(
            text=f"{seleccionados} de {total} seleccionados"
        )

    def _seleccionar_todos(self):
        self.tree.selection_set(self.tree.get_children())
        self._actualizar_seleccion()

    def _quitar_seleccion(self):
        self.tree.selection_set(())
        self._actualizar_seleccion()

    def _al_cambiar_actualizar(self):
        if self.var_actualizar.get():
            self._seleccionar_todos()
            return
        nuevos = [
            iid for iid in self.tree.get_children()
            if iid not in self._existentes
        ]
        self.tree.selection_set(nuevos)
        self._actualizar_seleccion()

    # ==========================================================
    # REGISTRO
    # ==========================================================
    def _registrar(self):
        nucleo = self._nucleo_actual()
        if not nucleo:
            messagebox.showwarning(
                "Sin núcleo",
                "Seleccione un núcleo con militantes registrados.",
                parent=self,
            )
            return

        if (self.usuario.get("rol") == SECRETARIO_NUCLEO
                and (self.usuario.get("nucleo_dirige") or "").strip() != nucleo):
            messagebox.showerror(
                "Permiso denegado",
                "Solo puede registrar cotizaciones de su núcleo.",
                parent=self,
            )
            return

        seleccionados = list(self.tree.selection())
        if not seleccionados:
            messagebox.showinfo(
                "Sin selección",
                "Seleccione al menos un militante de la lista.",
                parent=self,
            )
            return

        mes, anio = self._periodo_actual()
        if not mes or anio is None:
            messagebox.showwarning(
                "Período inválido",
                "Seleccione un mes y un año válidos.",
                parent=self,
            )
            return

        try:
            s1, d1, s2, d2 = self._valores_montos()
        except ValueError:
            messagebox.showwarning(
                "Valor inválido",
                "Use solo números positivos en salarios y descuentos.",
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

        actualizar = bool(self.var_actualizar.get())
        omitidos_previos = sum(
            1 for iid in seleccionados
            if iid in self._existentes and not actualizar
        )
        a_procesar = len(seleccionados) - omitidos_previos

        if a_procesar <= 0:
            messagebox.showinfo(
                "Nada que registrar",
                "Todos los militantes seleccionados ya tienen un registro "
                "para ese período. Marque 'Actualizar registros existentes' "
                "si desea reemplazarlos.",
                parent=self,
            )
            return

        resumen = (
            f"Núcleo: {nucleo}\n"
            f"Período: {mes} {anio}\n"
            f"Registros a procesar: {a_procesar}\n"
        )
        if omitidos_previos:
            resumen += f"Se omitirán {omitidos_previos} registro(s) existente(s).\n"
        if actualizar:
            resumen += "Los registros existentes se actualizarán.\n"
        if pagado == "SI":
            resumen += f"Forma de pago: {forma}\n"
            if forma == "TRANSFERENCIA" and codigo:
                resumen += f"Código: {codigo}\n"
        resumen += "\n¿Desea continuar?"

        if not messagebox.askyesno("Confirmar carga por núcleo", resumen,
                                   parent=self):
            return

        datos = {
            "salario_1ra": s1,
            "desc_1ra": d1,
            "salario_2da": s2,
            "desc_2da": d2,
            "pagado": pagado,
            "forma_pago": forma,
            "codigo_pago": codigo,
            "mes": mes,
            "anio": anio,
        }

        self.resultado = registrar_pagos_nucleo(
            nucleo, seleccionados, datos, self.usuario,
            actualizar_existentes=actualizar,
        )

        resultado = self.resultado
        texto = (
            f"Proceso terminado.\n\n"
            f"Creados: {resultado['creados']}\n"
            f"Actualizados: {resultado['actualizados']}\n"
            f"Omitidos: {resultado['omitidos']}"
        )
        if resultado["errores"]:
            texto += f"\n\nErrores: {len(resultado['errores'])}"
            for nombre, mensaje in resultado["errores"][:5]:
                texto += f"\n- {nombre or 'General'}: {mensaje}"
            if len(resultado["errores"]) > 5:
                texto += "\n- ..."

        if resultado["creados"] or resultado["actualizados"]:
            messagebox.showinfo("Carga completada", texto, parent=self)
            self.destroy()
        else:
            messagebox.showwarning("Sin cambios", texto, parent=self)
