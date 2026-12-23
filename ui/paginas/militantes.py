"""
ui/paginas/militantes.py
Página de gestión de militantes con tabla (tema oscuro/claro).
"""
import customtkinter as ctk
from tkinter import messagebox

from ui.paginas.base import PaginaBase
from ui.estilos import Colores, Fuentes, Dim
from ui.widgets import ToolTip
from ui.widgets.tabla import configurar_estilo_treeview, TablaScroll
from config.settings import settings

from core.business_logic import (
    listar_militantes_paginado, contar_militantes,
    listar_nucleos, crear_militante, actualizar_militante,
    eliminar_militante, contar_pagos_de_militante,
    listar_estados_militantes, crear_estado_militante,
    eliminar_estado_militante, obtener_militante_por_id,
    FILTRO_ESTADO_ACTIVOS, FILTRO_ESTADO_TODOS,
)


class PaginaMilitantes(PaginaBase):
    NOMBRE = "militantes"
    ETIQUETA = "Militantes"
    ICONO = ""
    PERMISO = "gestionar_militantes"

    def _construir_layout(self):
        super()._construir_layout()

        self.pagina_actual = 1
        self.total_registros = 0
        self.registros_por_pagina = settings.registros_por_pagina
        self.militante_editando_id = None

        contenedor = ctk.CTkFrame(self.frame_contenido, fg_color="transparent")
        contenedor.pack(fill="both", expand=True)
        contenedor.grid_columnconfigure(0, weight=0, minsize=360)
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
            border_width=1, border_color=Colores.BORDER, width=340,
        )
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        frame.grid_propagate(False)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(frame, fg_color=Colores.PRIMARY, corner_radius=0, height=46)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)

        self.lbl_form_titulo = ctk.CTkLabel(
            header, text="NUEVO MILITANTE",
            font=Fuentes.ENCABEZADO, text_color=Colores.TEXT_ON_DARK,
        )
        self.lbl_form_titulo.pack(pady=11, padx=15, anchor="w")

        self.form_scroll = ctk.CTkScrollableFrame(
            frame, fg_color="transparent",
            scrollbar_button_color=Colores.BORDER,
            scrollbar_button_hover_color=Colores.ACCENT,
        )
        self.form_scroll.grid(row=1, column=0, sticky="nsew", padx=(4, 0), pady=(4, 0))

        cuerpo = ctk.CTkFrame(self.form_scroll, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=16, pady=10)

        ctk.CTkLabel(
            cuerpo, text="Carnet de Identidad:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")
        self.entry_ci = ctk.CTkEntry(
            cuerpo, height=36, font=Fuentes.NORMAL,
            placeholder_text="Ej: 85010112345",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )
        self.entry_ci.pack(fill="x", pady=(4, 14))

        ctk.CTkLabel(
            cuerpo, text="Nombre y apellidos:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")
        self.entry_nombre = ctk.CTkEntry(
            cuerpo, height=36, font=Fuentes.NORMAL,
            placeholder_text="Ej: Juan Pérez González",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )
        self.entry_nombre.pack(fill="x", pady=(4, 14))

        ctk.CTkLabel(
            cuerpo, text="Núcleo:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")

        frame_nucleo = ctk.CTkFrame(cuerpo, fg_color="transparent")
        frame_nucleo.pack(fill="x", pady=(4, 14))

        self.combo_nucleo = ctk.CTkComboBox(
            frame_nucleo, values=["Cargando..."],
            height=36, font=Fuentes.NORMAL, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
        )
        self.combo_nucleo.pack(side="left", fill="x", expand=True)

        btn_nucleo = ctk.CTkButton(
            frame_nucleo, text="+", width=36, height=36,
            font=Fuentes.NORMAL_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            command=self._agregar_nucleo_rapido,
        )
        btn_nucleo.pack(side="left", padx=(5, 0))
        ToolTip(btn_nucleo, "Añadir un nuevo núcleo")

        ctk.CTkLabel(
            cuerpo, text="Estado del militante:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")

        self.combo_estado = ctk.CTkComboBox(
            cuerpo, values=["Activo"], height=36, font=Fuentes.NORMAL,
            state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
        )
        self.combo_estado.set("Activo")
        self.combo_estado.pack(fill="x", pady=(4, 4))

        frame_estado_btns = ctk.CTkFrame(cuerpo, fg_color="transparent")
        frame_estado_btns.pack(fill="x", pady=(0, 14))

        btn_nuevo_estado = ctk.CTkButton(
            frame_estado_btns, text="+ Nuevo estado", height=30,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            command=self._agregar_estado_rapido,
        )
        btn_nuevo_estado.pack(side="left", fill="x", expand=True, padx=(0, 3))
        ToolTip(btn_nuevo_estado, "Agregar un estado al catálogo")

        btn_eliminar_estado = ctk.CTkButton(
            frame_estado_btns, text="Eliminar estado", height=30,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.DANGER, hover_color=Colores.DANGER_HOVER,
            command=self._eliminar_estado_seleccionado,
        )
        btn_eliminar_estado.pack(side="left", fill="x", expand=True, padx=(3, 0))
        ToolTip(btn_eliminar_estado,
                "Eliminar el estado seleccionado (solo estados personalizados)")

        self.lbl_info_form = ctk.CTkLabel(
            cuerpo, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
            wraplength=260, justify="left",
        )
        self.lbl_info_form.pack(fill="x", pady=(8, 0))

        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.grid(row=2, column=0, sticky="ew", padx=20, pady=(4, 10))
        btns.grid_columnconfigure(0, weight=1)

        self.btn_guardar = ctk.CTkButton(
            btns, text="GUARDAR", command=self._guardar,
            height=38, font=Fuentes.NORMAL_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_guardar.grid(row=0, column=0, sticky="ew", pady=(0, 4))

        self.btn_cancelar = ctk.CTkButton(
            btns, text="LIMPIAR", command=self._reset_formulario,
            height=30, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_cancelar.grid(row=1, column=0, sticky="ew")

    # ==========================================================
    # TABLA
    # ==========================================================
    def _construir_tabla(self, parent):
        frame = ctk.CTkFrame(
            parent, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        frame.grid(row=0, column=1, sticky="nsew")

        # ---- Filtros ----
        filtros = ctk.CTkFrame(
            frame, fg_color=Colores.PRIMARY, corner_radius=0, height=100,
        )
        filtros.pack(fill="x")
        filtros.pack_propagate(False)

        inner = ctk.CTkFrame(filtros, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=15, pady=8)

        fila_busqueda = ctk.CTkFrame(inner, fg_color="transparent")
        fila_busqueda.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(fila_busqueda, text="Buscar:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_ON_DARK).pack(side="left", padx=(0, 4))

        self.entry_buscar = ctk.CTkEntry(
            fila_busqueda, height=32, font=Fuentes.NORMAL,
            placeholder_text="CI o nombre...", width=250,
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )
        self.entry_buscar.pack(side="left", padx=(0, 10))
        self.entry_buscar.bind("<Return>", lambda e: self._buscar())

        ctk.CTkButton(
            fila_busqueda, text="Buscar", command=self._buscar,
            width=90, height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            fila_busqueda, text="Limpiar", command=self._limpiar_filtros,
            width=90, height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        self.lbl_contador = ctk.CTkLabel(
            fila_busqueda, text="0 registros", font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_ON_DARK,
        )
        self.lbl_contador.pack(side="right", padx=5)

        fila_filtros = ctk.CTkFrame(inner, fg_color="transparent")
        fila_filtros.pack(fill="x")

        ctk.CTkLabel(fila_filtros, text="Núcleo:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_ON_DARK).pack(side="left", padx=(0, 4))

        self.combo_filtro_nucleo = ctk.CTkComboBox(
            fila_filtros, values=["Todos"], width=170, height=32,
            font=Fuentes.NORMAL, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._buscar(),
        )
        self.combo_filtro_nucleo.set("Todos")
        self.combo_filtro_nucleo.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(fila_filtros, text="Estado:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_ON_DARK).pack(side="left", padx=(0, 4))

        self.combo_filtro_estado = ctk.CTkComboBox(
            fila_filtros, values=[FILTRO_ESTADO_ACTIVOS, FILTRO_ESTADO_TODOS],
            width=190, height=32, font=Fuentes.NORMAL, state="readonly",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            command=lambda _: self._buscar(),
        )
        self.combo_filtro_estado.set(FILTRO_ESTADO_ACTIVOS)
        self.combo_filtro_estado.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(
            fila_filtros,
            text="Los procesos siguen contando como activos.",
            font=Fuentes.MINI, text_color=Colores.TEXT_ON_DARK,
        ).pack(side="right", padx=5)

        # ---- Tabla (Treeview) ----
        tabla_wrap = ctk.CTkFrame(frame, fg_color="transparent")
        tabla_wrap.pack(fill="both", expand=True, padx=15, pady=10)

        configurar_estilo_treeview("Militantes")

        self.tabla = TablaScroll(
            tabla_wrap,
            columnas=("no", "ci", "nombre", "nucleo", "estado", "pagos"),
            encabezados={
                "no": "No.",
                "ci": "CI",
                "nombre": "Nombre y Apellidos",
                "nucleo": "Núcleo",
                "estado": "Estado",
                "pagos": "Pagos",
            },
            estilo="Militantes",
            height=8,
            anchos_minimos={
                "no": 50, "ci": 110, "nombre": 200,
                "nucleo": 100, "estado": 140, "pagos": 70,
            },
            anchos_maximos={
                "no": 70, "ci": 170, "nombre": 420,
                "nucleo": 190, "estado": 220, "pagos": 100,
            },
            anchors={
                "no": "e", "ci": "e", "nombre": "w",
                "nucleo": "center", "estado": "center", "pagos": "e",
            },
            pesos={"nombre": 3, "nucleo": 1, "estado": 1},
        )
        self.tabla.pack(fill="both", expand=True)
        self.tree = self.tabla.tree
        self.tree.bind("<Double-Button-1>", lambda e: self._editar_seleccionado())

        # ---- Paginación + acciones ----
        inferior = ctk.CTkFrame(frame, fg_color=Colores.BG_CARD_ALT, corner_radius=0, height=55)
        inferior.pack(fill="x", side="bottom")
        inferior.pack_propagate(False)

        inner_inf = ctk.CTkFrame(inferior, fg_color="transparent")
        inner_inf.pack(fill="both", expand=True, padx=15, pady=10)

        self.btn_prev = ctk.CTkButton(
            inner_inf, text="< Anterior", width=110, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            command=self._pagina_anterior,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_prev.pack(side="left", padx=2)

        self.lbl_pagina = ctk.CTkLabel(
            inner_inf, text="Página 1 de 1",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
        )
        self.lbl_pagina.pack(side="left", padx=15)

        self.btn_next = ctk.CTkButton(
            inner_inf, text="Siguiente >", width=110, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            command=self._pagina_siguiente,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_next.pack(side="left", padx=2)

        acc = ctk.CTkFrame(inner_inf, fg_color="transparent")
        acc.pack(side="right")

        ctk.CTkButton(
            acc, text="Editar", width=110, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            command=self._editar_seleccionado,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            acc, text="Eliminar", width=110, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.DANGER, hover_color=Colores.DANGER_HOVER,
            command=self._eliminar_seleccionado,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

    # ==========================================================
    # CARGA DE DATOS
    # ==========================================================
    def _recargar_todo(self):
        self._recargar_estados()
        self._recargar_nucleos()
        self._recargar_tabla()

    def _recargar_estados(self):
        """Actualiza el catálogo de estados en el formulario y en el filtro."""
        self.estados = listar_estados_militantes()
        nombres = [e["nombre"] for e in self.estados] or ["Activo"]

        self.combo_estado.configure(values=nombres)
        if self.combo_estado.get() not in nombres:
            self.combo_estado.set("Activo" if "Activo" in nombres else nombres[0])

        valores_filtro = [FILTRO_ESTADO_ACTIVOS, FILTRO_ESTADO_TODOS] + nombres
        self.combo_filtro_estado.configure(values=valores_filtro)
        if self.combo_filtro_estado.get() not in valores_filtro:
            self.combo_filtro_estado.set(FILTRO_ESTADO_ACTIVOS)

    def _recargar_nucleos(self):
        nucleos = listar_nucleos()
        valores = ["Todos"] + nucleos if nucleos else ["Todos"]
        self.combo_filtro_nucleo.configure(values=valores)
        if self.combo_filtro_nucleo.get() not in valores:
            self.combo_filtro_nucleo.set("Todos")

        valores_form = nucleos if nucleos else ["(Sin núcleos)"]
        self.combo_nucleo.configure(values=valores_form)
        if self.combo_nucleo.get() not in valores_form:
            self.combo_nucleo.set(valores_form[0])

    def _recargar_tabla(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        filtro_nucleo = self.combo_filtro_nucleo.get()
        filtro_estado = self.combo_filtro_estado.get()
        busqueda = self.entry_buscar.get().strip()

        self.total_registros = contar_militantes(
            filtro_nucleo, busqueda, filtro_estado
        )
        total_paginas = max(1, (self.total_registros + self.registros_por_pagina - 1) // self.registros_por_pagina)

        if self.pagina_actual > total_paginas:
            self.pagina_actual = total_paginas

        offset = (self.pagina_actual - 1) * self.registros_por_pagina
        registros = listar_militantes_paginado(
            filtro_nucleo, busqueda, offset, self.registros_por_pagina,
            filtro_estado,
        )

        for i, m in enumerate(registros, start=offset + 1):
            n_pagos = contar_pagos_de_militante(m["id"])
            self.tree.insert("", "end", iid=str(m["id"]), values=(
                i, m["ci"], m["nombre"], m["clave_nucleo"],
                m["estado_nombre"], n_pagos,
            ))

        self.lbl_contador.configure(text=f"{self.total_registros} registro(s)")
        self.tabla.autoajustar()
        self.lbl_pagina.configure(text=f"Página {self.pagina_actual} de {total_paginas}")
        self.btn_prev.configure(state="normal" if self.pagina_actual > 1 else "disabled")
        self.btn_next.configure(state="normal" if self.pagina_actual < total_paginas else "disabled")

    # ==========================================================
    # FILTROS Y PAGINACIÓN
    # ==========================================================
    def _buscar(self):
        self.pagina_actual = 1
        self._recargar_tabla()

    def _limpiar_filtros(self):
        self.entry_buscar.delete(0, "end")
        self.combo_filtro_nucleo.set("Todos")
        self.combo_filtro_estado.set(FILTRO_ESTADO_ACTIVOS)
        self.pagina_actual = 1
        self._recargar_tabla()

    def _pagina_anterior(self):
        if self.pagina_actual > 1:
            self.pagina_actual -= 1
            self._recargar_tabla()

    def _pagina_siguiente(self):
        self.pagina_actual += 1
        self._recargar_tabla()

    # ==========================================================
    # CRUD
    # ==========================================================
    def _guardar(self):
        ci = self.entry_ci.get().strip()
        nombre = self.entry_nombre.get().strip()
        nucleo = self.combo_nucleo.get()
        estado = self.combo_estado.get()

        if not ci or not nombre:
            messagebox.showwarning("Campos incompletos",
                                   "CI y nombre son obligatorios.", parent=self)
            return

        if not nucleo or nucleo in ("(Sin núcleos)", "Cargando..."):
            messagebox.showwarning("Falta el núcleo",
                                   "Debe seleccionar un núcleo.", parent=self)
            return

        if not estado:
            messagebox.showwarning("Falta el estado",
                                   "Debe seleccionar un estado.", parent=self)
            return

        if self.militante_editando_id is None:
            ok, msg = crear_militante(
                ci, nombre, nucleo, self.usuario, estado=estado
            )
        else:
            ok, msg = actualizar_militante(
                self.militante_editando_id, ci, nombre, nucleo,
                self.usuario, estado=estado,
            )

        if ok:
            self._reset_formulario()
            self._recargar_estados()
            self._recargar_nucleos()
            self._recargar_tabla()
            self._flash_exito(msg)
        else:
            messagebox.showerror("Error", msg, parent=self)

    def _editar_seleccionado(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Sin selección",
                                "Seleccione un militante de la tabla.", parent=self)
            return

        m = obtener_militante_por_id(int(sel[0]))
        if not m:
            messagebox.showwarning("No encontrado",
                                   "No se pudo cargar el militante seleccionado.",
                                   parent=self)
            self._recargar_tabla()
            return

        self.militante_editando_id = m["id"]
        self.lbl_form_titulo.configure(text="EDITANDO MILITANTE")
        self.btn_guardar.configure(
            text="GUARDAR CAMBIOS",
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
        )
        self.lbl_info_form.configure(
            text=f"Editando ID {m['id']}. Pulse LIMPIAR para cancelar."
        )

        self.entry_ci.delete(0, "end")
        self.entry_ci.insert(0, m["ci"])
        self.entry_nombre.delete(0, "end")
        self.entry_nombre.insert(0, m["nombre"])
        if m["clave_nucleo"] in self.combo_nucleo.cget("values"):
            self.combo_nucleo.set(m["clave_nucleo"])
        if m["estado_nombre"] in self.combo_estado.cget("values"):
            self.combo_estado.set(m["estado_nombre"])

    def _eliminar_seleccionado(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Sin selección",
                                "Seleccione un militante de la tabla.", parent=self)
            return

        m = obtener_militante_por_id(int(sel[0]))
        if not m:
            messagebox.showwarning("No encontrado",
                                   "No se pudo cargar el militante seleccionado.",
                                   parent=self)
            self._recargar_tabla()
            return

        nombre = m["nombre"]
        ci = m["ci"]
        n_pagos = contar_pagos_de_militante(m["id"])

        if int(n_pagos) > 0:
            if not messagebox.askyesno(
                "Militante con pagos",
                f"'{nombre}' tiene {n_pagos} pago(s).\n\n"
                "Al eliminarlo se eliminarán también sus pagos.\n\n¿Continuar?",
                parent=self, icon="warning",
            ):
                return

        if not messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar definitivamente a '{nombre}' ({ci})?",
            parent=self, icon="warning",
        ):
            return

        ok, msg = eliminar_militante(m["id"], self.usuario)
        if ok:
            self._recargar_tabla()
            self._recargar_nucleos()
            self._flash_exito(msg)
        else:
            messagebox.showerror("Error", msg, parent=self)

    def _reset_formulario(self):
        self.militante_editando_id = None
        self.lbl_form_titulo.configure(text="NUEVO MILITANTE")
        self.btn_guardar.configure(
            text="GUARDAR",
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
        )
        self.lbl_info_form.configure(text="")
        self.entry_ci.delete(0, "end")
        self.entry_nombre.delete(0, "end")
        valores_estado = list(self.combo_estado.cget("values") or [])
        if "Activo" in valores_estado:
            self.combo_estado.set("Activo")
        elif valores_estado:
            self.combo_estado.set(valores_estado[0])
        self._recargar_nucleos()

    # ==========================================================
    # NÚCLEOS RÁPIDOS
    # ==========================================================
    def _agregar_nucleo_rapido(self):
        dialogo = ctk.CTkToplevel(self)
        dialogo.title("Nuevo núcleo")
        dialogo.geometry("360x200")
        dialogo.resizable(False, False)
        dialogo.transient(self.winfo_toplevel())
        dialogo.grab_set()
        dialogo.configure(fg_color=Colores.BG_APP)

        dialogo.update_idletasks()
        x = (dialogo.winfo_screenwidth() // 2) - 180
        y = (dialogo.winfo_screenheight() // 2) - 100
        dialogo.geometry(f"+{x}+{y}")

        frame = ctk.CTkFrame(dialogo, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS)
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(frame, text="NUEVO NÚCLEO",
                     font=Fuentes.ENCABEZADO,
                     text_color=Colores.TEXT_PRIMARY).pack(pady=(15, 10))

        entry = ctk.CTkEntry(frame, height=36, font=Fuentes.NORMAL,
                             placeholder_text="Ej: N05",
                             border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT)
        entry.pack(fill="x", padx=25, pady=5)
        entry.focus_set()

        def guardar():
            clave = entry.get().strip()
            if not clave:
                messagebox.showwarning("Vacío", "Escriba el nombre del núcleo.", parent=dialogo)
                return
            if clave in self.combo_nucleo.cget("values"):
                messagebox.showinfo("Existe", f"El núcleo '{clave}' ya está en la lista.", parent=dialogo)
                return
            valores_actuales = list(self.combo_nucleo.cget("values"))
            valores_actuales.append(clave)
            self.combo_nucleo.configure(values=valores_actuales)
            self.combo_nucleo.set(clave)
            dialogo.destroy()

        entry.bind("<Return>", lambda e: guardar())

        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.pack(pady=10)

        ctk.CTkButton(btns, text="Añadir", command=guardar,
                      width=120, height=34, font=Fuentes.PEQUENA_BOLD,
                      fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
                      corner_radius=Dim.RADIUS_SM).pack(side="left", padx=5)

        ctk.CTkButton(btns, text="Cancelar", command=dialogo.destroy,
                      width=120, height=34, font=Fuentes.PEQUENA_BOLD,
                      fg_color=Colores.DANGER, hover_color=Colores.DANGER_HOVER,
                      corner_radius=Dim.RADIUS_SM).pack(side="left", padx=5)

    # ==========================================================
    # ESTADOS RÁPIDOS
    # ==========================================================
    def _agregar_estado_rapido(self):
        dialogo = ctk.CTkToplevel(self)
        dialogo.title("Nuevo estado")
        dialogo.geometry("420x330")
        dialogo.resizable(False, False)
        dialogo.transient(self.winfo_toplevel())
        dialogo.grab_set()
        dialogo.configure(fg_color=Colores.BG_APP)

        dialogo.update_idletasks()
        x = (dialogo.winfo_screenwidth() // 2) - 210
        y = (dialogo.winfo_screenheight() // 2) - 165
        dialogo.geometry(f"+{x}+{y}")

        frame = ctk.CTkFrame(dialogo, fg_color=Colores.BG_CARD,
                             corner_radius=Dim.RADIUS)
        frame.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(frame, text="NUEVO ESTADO",
                     font=Fuentes.ENCABEZADO,
                     text_color=Colores.TEXT_PRIMARY).pack(pady=(15, 10))

        entry = ctk.CTkEntry(frame, height=36, font=Fuentes.NORMAL,
                             placeholder_text="Ej: Baja temporal",
                             border_color=Colores.BORDER,
                             fg_color=Colores.BG_CARD_ALT)
        entry.pack(fill="x", padx=25, pady=5)
        entry.focus_set()

        var_activo = ctk.IntVar(value=1)
        check = ctk.CTkCheckBox(
            frame, text="Cuenta como activo (puede cotizar)",
            variable=var_activo, font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_PRIMARY,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
        )
        check.pack(fill="x", padx=25, pady=(10, 4))

        ctk.CTkLabel(
            frame,
            text="Si lo desmarca, los militantes con este estado no podrán "
                 "registrar pagos nuevos, igual que 'Desactivado'.",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY,
            wraplength=340, justify="left",
        ).pack(fill="x", padx=25, pady=(0, 8))

        def guardar():
            nombre = " ".join(entry.get().split())
            if not nombre:
                messagebox.showwarning("Vacío",
                                       "Escriba el nombre del estado.",
                                       parent=dialogo)
                return
            ok, msg = crear_estado_militante(
                nombre, bool(var_activo.get()), self.usuario
            )
            if not ok:
                messagebox.showerror("Error", msg, parent=dialogo)
                return

            self._recargar_estados()
            self.combo_estado.set(nombre)
            self._flash_exito(msg)
            dialogo.destroy()

        entry.bind("<Return>", lambda e: guardar())

        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.pack(pady=10)

        ctk.CTkButton(btns, text="Añadir", command=guardar,
                      width=120, height=34, font=Fuentes.PEQUENA_BOLD,
                      fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
                      corner_radius=Dim.RADIUS_SM).pack(side="left", padx=5)

        ctk.CTkButton(btns, text="Cancelar", command=dialogo.destroy,
                      width=120, height=34, font=Fuentes.PEQUENA_BOLD,
                      fg_color=Colores.DANGER, hover_color=Colores.DANGER_HOVER,
                      corner_radius=Dim.RADIUS_SM).pack(side="left", padx=5)

    def _eliminar_estado_seleccionado(self):
        nombre = self.combo_estado.get().strip()
        estado = next(
            (e for e in getattr(self, "estados", []) if e["nombre"] == nombre),
            None,
        )
        if not estado:
            messagebox.showinfo(
                "Sin estado",
                "Seleccione primero un estado en la lista del formulario.",
                parent=self,
            )
            return

        if estado["es_sistema"]:
            messagebox.showinfo(
                "Estado base",
                f"'{nombre}' es un estado base y no se puede eliminar.",
                parent=self,
            )
            return

        if not messagebox.askyesno(
            "Eliminar estado",
            f"¿Eliminar el estado '{nombre}' del catálogo?\n\n"
            "Solo se permite si ningún militante lo está usando.",
            parent=self, icon="warning",
        ):
            return

        ok, msg = eliminar_estado_militante(estado["id"], self.usuario)
        if not ok:
            messagebox.showerror("No se puede eliminar", msg, parent=self)
            return

        self._recargar_estados()
        self.combo_estado.set("Activo")
        self._recargar_tabla()
        self._flash_exito(msg)

    # ==========================================================
    # UTILIDADES
    # ==========================================================
    def _flash_exito(self, mensaje: str):
        self.lbl_info_form.configure(text=f"{mensaje}", text_color=Colores.SUCCESS)
        self.after(3000, lambda: self.lbl_info_form.configure(
            text="", text_color=Colores.TEXT_SECONDARY))

    def on_mostrar(self):
        self._recargar_todo()