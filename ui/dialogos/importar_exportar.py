"""
ui/dialogos/importar_exportar.py
Importación desde una base SQLite externa y exportación a CSV.

La importación muestra una vista previa, exige confirmación y crea un
respaldo automático de la base actual antes de escribir.
"""
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from config.settings import settings
from core.business_logic import listar_anios_pago, listar_nucleos
from core.migracion import analizar_migracion, aplicar_migracion, exportar_csv
from core.utils import formatear_moneda
from ui.estilos import Colores, Dim, Fuentes
from ui.widgets.tabla import TablaScroll, configurar_estilo_treeview


class DialogoImportarExportar(ctk.CTkToplevel):
    """Diálogo con pestañas para importar datos externos y exportar CSV."""

    def __init__(self, master, usuario: dict):
        super().__init__(master)
        self.usuario = usuario or {}
        self._plan = None
        self._archivo = None

        self.title("Importar / Exportar datos")
        ancho = min(1060, self.winfo_screenwidth() - 80)
        alto = min(760, self.winfo_screenheight() - 90)
        self.geometry(f"{ancho}x{alto}")
        self.minsize(900, 650)
        self.configure(fg_color=Colores.BG_APP)
        self.transient(master.winfo_toplevel())
        self.grab_set()
        self._centrar(ancho, alto)

        self._construir_ui()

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
            header, text="IMPORTAR / EXPORTAR DATOS",
            font=Fuentes.SUBTITULO, text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left", padx=20)

        ctk.CTkLabel(
            header,
            text="Migración desde otra base y respaldo en CSV",
            font=Fuentes.PEQUENA, text_color=Colores.TEXT_ON_DARK,
        ).pack(side="right", padx=20)

        tabs = ctk.CTkTabview(
            self, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            segmented_button_fg_color=Colores.BG_CARD_ALT,
            segmented_button_selected_color=Colores.ACCENT,
            segmented_button_selected_hover_color=Colores.ACCENT_HOVER,
            text_color=Colores.TEXT_PRIMARY,
        )
        tabs.pack(fill="both", expand=True, padx=14, pady=(12, 14))
        self.tabs = tabs
        tab_importar = tabs.add("Importar")
        tab_exportar = tabs.add("Exportar")
        self._construir_importar(tab_importar)
        self._construir_exportar(tab_exportar)

    # ==========================================================
    # PESTAÑA IMPORTAR
    # ==========================================================
    def _construir_importar(self, padre):
        footer = ctk.CTkFrame(padre, fg_color="transparent")
        footer.pack(fill="x", side="bottom", pady=(8, 0))

        self.var_actualizar = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            footer,
            text="Actualizar pagos existentes",
            variable=self.var_actualizar,
            font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_PRIMARY,
            fg_color=Colores.ACCENT,
            hover_color=Colores.ACCENT_HOVER,
            border_color=Colores.BORDER,
        ).pack(side="left")

        self.btn_importar = ctk.CTkButton(
            footer, text="IMPORTAR DATOS",
            command=self._importar,
            width=190, height=40, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM, state="disabled",
        )
        self.btn_importar.pack(side="right")

        self.btn_analizar = ctk.CTkButton(
            footer, text="ANALIZAR",
            command=self._analizar,
            width=140, height=40, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM, state="disabled",
        )
        self.btn_analizar.pack(side="right", padx=(0, 8))

        # --- Archivo externo ---
        card_archivo = ctk.CTkFrame(
            padre, fg_color=Colores.BG_CARD_ALT, corner_radius=Dim.RADIUS_SM,
            border_width=1, border_color=Colores.BORDER,
        )
        card_archivo.pack(fill="x", pady=(4, 8))
        ctk.CTkLabel(
            card_archivo, text="Base de datos externa (.db)",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY,
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(9, 2))

        self.var_archivo = ctk.StringVar(value="")
        ctk.CTkEntry(
            card_archivo, textvariable=self.var_archivo, state="readonly",
            height=32, font=Fuentes.PEQUENA,
            fg_color=Colores.BG_CARD, border_color=Colores.BORDER,
            text_color=Colores.TEXT_PRIMARY,
        ).grid(row=1, column=0, sticky="ew", padx=(12, 6), pady=(0, 10))
        card_archivo.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            card_archivo, text="Examinar...", command=self._elegir_archivo,
            width=110, height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).grid(row=1, column=1, padx=(0, 12), pady=(0, 10))

        # --- Resumen del análisis ---
        self.card_resumen = ctk.CTkFrame(
            padre, fg_color=Colores.BG_CARD_ALT, corner_radius=Dim.RADIUS_SM,
            border_width=1, border_color=Colores.BORDER,
        )
        self.card_resumen.pack(fill="x", pady=(0, 8))

        self.lbl_resumen = ctk.CTkLabel(
            self.card_resumen,
            text="Seleccione una base de datos y pulse ANALIZAR para ver "
                 "la vista previa. No se modificará nada hasta confirmar.",
            font=Fuentes.PEQUENA, text_color=Colores.TEXT_SECONDARY,
            justify="left", anchor="w", wraplength=940,
        )
        self.lbl_resumen.pack(fill="x", padx=12, pady=10)

        self.lbl_aviso = ctk.CTkLabel(
            self.card_resumen, text="", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.WARNING, justify="left", anchor="w",
            wraplength=940,
        )
        self.lbl_aviso.pack(fill="x", padx=12, pady=(0, 8))

        # --- Vista previa ---
        preview = ctk.CTkFrame(padre, fg_color="transparent")
        preview.pack(fill="both", expand=True)

        self.segmento = ctk.CTkSegmentedButton(
            preview, values=["Militantes", "Pagos"],
            command=self._cambiar_vista,
            font=Fuentes.PEQUENA_BOLD,
            selected_color=Colores.ACCENT,
            selected_hover_color=Colores.ACCENT_HOVER,
            unselected_color=Colores.BG_CARD_ALT,
            unselected_hover_color=Colores.BG_HOVER,
            text_color=Colores.TEXT_PRIMARY,
        )
        self.segmento.pack(anchor="w", pady=(0, 6))
        self.segmento.set("Militantes")

        contenedor_tablas = ctk.CTkFrame(preview, fg_color="transparent")
        contenedor_tablas.pack(fill="both", expand=True)
        contenedor_tablas.grid_rowconfigure(0, weight=1)
        contenedor_tablas.grid_columnconfigure(0, weight=1)

        configurar_estilo_treeview("ImportarMilitantes")
        self.tabla_militantes = TablaScroll(
            contenedor_tablas,
            columnas=("nucleo", "ci", "nombre", "activo", "accion"),
            encabezados={
                "nucleo": "Núcleo", "ci": "CI", "nombre": "Nombre",
                "activo": "Estado", "accion": "Acción",
            },
            estilo="ImportarMilitantes", height=6,
            anchos_minimos={
                "nucleo": 95, "ci": 95, "nombre": 200, "activo": 80,
                "accion": 90,
            },
            anchors={"nucleo": "center", "ci": "e", "activo": "center",
                     "accion": "center"},
            pesos={"nombre": 3, "nucleo": 1},
        )

        configurar_estilo_treeview("ImportarPagos")
        self.tabla_pagos = TablaScroll(
            contenedor_tablas,
            columnas=("nucleo", "ci", "nombre", "periodo", "cuota",
                      "pagado", "accion"),
            encabezados={
                "nucleo": "Núcleo", "ci": "CI", "nombre": "Nombre",
                "periodo": "Período", "cuota": "Cuota", "pagado": "Pagado",
                "accion": "Acción",
            },
            estilo="ImportarPagos", height=6,
            anchos_minimos={
                "nucleo": 95, "ci": 95, "nombre": 180, "periodo": 95,
                "cuota": 80, "pagado": 65, "accion": 90,
            },
            anchors={"nucleo": "center", "ci": "e", "periodo": "center",
                     "cuota": "e", "pagado": "center", "accion": "center"},
            pesos={"nombre": 3, "nucleo": 1},
        )

        for tabla in (self.tabla_militantes, self.tabla_pagos):
            tabla.grid(row=0, column=0, sticky="nsew")
        self.tabla_pagos.grid_remove()

        self.lbl_estado = ctk.CTkLabel(
            padre, text="", font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_SECONDARY, anchor="w",
        )
        self.lbl_estado.pack(fill="x", pady=(4, 0))

    # ==========================================================
    # PESTAÑA EXPORTAR
    # ==========================================================
    def _construir_exportar(self, padre):
        ctk.CTkLabel(
            padre, text="EXPORTAR DATOS A CSV",
            font=Fuentes.SUBTITULO, text_color=Colores.TEXT_PRIMARY,
        ).pack(anchor="w", pady=(6, 2))
        ctk.CTkLabel(
            padre,
            text="Se crearán los archivos nucleos.csv, militantes.csv y "
                 "pagos.csv dentro de una carpeta nueva. Podrá abrirlos "
                 "directamente con Excel.",
            font=Fuentes.PEQUENA, text_color=Colores.TEXT_SECONDARY,
            justify="left", anchor="w", wraplength=900,
        ).pack(fill="x", pady=(0, 12))

        card = ctk.CTkFrame(
            padre, fg_color=Colores.BG_CARD_ALT, corner_radius=Dim.RADIUS_SM,
            border_width=1, border_color=Colores.BORDER,
        )
        card.pack(fill="x")
        card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            card, text="Carpeta destino", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(10, 3))

        self.var_carpeta = ctk.StringVar(value=str(settings.ruta_exportaciones))
        ctk.CTkEntry(
            card, textvariable=self.var_carpeta, height=32,
            font=Fuentes.PEQUENA, fg_color=Colores.BG_CARD,
            border_color=Colores.BORDER, text_color=Colores.TEXT_PRIMARY,
        ).grid(row=1, column=0, columnspan=2, sticky="ew", padx=(12, 6),
               pady=(0, 12))

        ctk.CTkButton(
            card, text="Elegir carpeta...", command=self._elegir_carpeta,
            width=130, height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).grid(row=1, column=2, padx=(0, 12), pady=(0, 12))

        filtros = ctk.CTkFrame(padre, fg_color="transparent")
        filtros.pack(fill="x", pady=(12, 0))

        ctk.CTkLabel(
            filtros, text="Núcleo:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 6))
        self.combo_nucleo = ctk.CTkComboBox(
            filtros, values=["Todos"], width=210, height=32,
            font=Fuentes.PEQUENA, state="readonly",
            fg_color=Colores.BG_CARD, border_color=Colores.BORDER,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            dropdown_font=Fuentes.PEQUENA,
        )
        self.combo_nucleo.pack(side="left", padx=(0, 18))

        ctk.CTkLabel(
            filtros, text="Año:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 6))
        self.combo_anio = ctk.CTkComboBox(
            filtros, values=["Todos"], width=110, height=32,
            font=Fuentes.PEQUENA, state="readonly",
            fg_color=Colores.BG_CARD, border_color=Colores.BORDER,
            button_color=Colores.ACCENT, button_hover_color=Colores.ACCENT_HOVER,
            dropdown_font=Fuentes.PEQUENA,
        )
        self.combo_anio.pack(side="left")

        self.btn_exportar = ctk.CTkButton(
            padre, text="EXPORTAR A CSV", command=self._exportar,
            width=200, height=40, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_exportar.pack(anchor="w", pady=(16, 8))

        self.lbl_exportacion = ctk.CTkLabel(
            padre, text="", font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_SECONDARY, justify="left", anchor="w",
            wraplength=900,
        )
        self.lbl_exportacion.pack(fill="x")

        ctk.CTkLabel(
            padre,
            text="Sugerencia: exporte antes de una importación masiva para "
                 "conservar una copia legible de los datos actuales.",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY,
            justify="left", anchor="w", wraplength=900,
        ).pack(fill="x", pady=(16, 0))

        self._cargar_filtros_exportacion()

    # ==========================================================
    # ARCHIVOS Y FILTROS
    # ==========================================================
    def _elegir_archivo(self):
        inicial = Path(self._archivo).parent if self._archivo else Path.home()
        ruta = filedialog.askopenfilename(
            parent=self,
            title="Seleccionar base de datos externa",
            initialdir=str(inicial),
            filetypes=[
                ("Bases SQLite", "*.db *.sqlite *.sqlite3"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if not ruta:
            return
        self._archivo = ruta
        self.var_archivo.set(ruta)
        self._plan = None
        self.btn_analizar.configure(state="normal")
        self.btn_importar.configure(state="disabled")
        self.lbl_resumen.configure(
            text="Archivo seleccionado. Pulse ANALIZAR para revisar los "
                 "datos antes de importar.",
            text_color=Colores.TEXT_SECONDARY,
        )
        self.lbl_aviso.configure(text="")
        self.lbl_estado.configure(text="")
        self.tabla_militantes.limpiar()
        self.tabla_pagos.limpiar()

    def _elegir_carpeta(self):
        ruta = filedialog.askdirectory(
            parent=self, title="Seleccionar carpeta para la exportación",
            initialdir=self.var_carpeta.get() or str(settings.ruta_exportaciones),
        )
        if ruta:
            self.var_carpeta.set(ruta)

    def _cargar_filtros_exportacion(self):
        nucleos = ["Todos"] + listar_nucleos(incluir_inactivos=True)
        self.combo_nucleo.configure(values=nucleos)
        self.combo_nucleo.set("Todos")

        anios = ["Todos"] + [str(a) for a in listar_anios_pago()]
        self.combo_anio.configure(values=anios)
        self.combo_anio.set("Todos")

    # ==========================================================
    # VISTA PREVIA
    # ==========================================================
    def _cambiar_vista(self, valor):
        if valor == "Pagos":
            self.tabla_militantes.grid_remove()
            self.tabla_pagos.grid()
            self.tabla_pagos.tkraise()
        else:
            self.tabla_pagos.grid_remove()
            self.tabla_militantes.grid()
            self.tabla_militantes.tkraise()

    def _cargar_tablas(self):
        self.tabla_militantes.limpiar()
        self.tabla_pagos.limpiar()
        if not self._plan:
            return

        for persona in self._plan["militantes"]:
            self.tabla_militantes.insertar((
                persona["nucleo_app"],
                persona["ci_destino"],
                persona["nombre"],
                "Activo" if persona["activo"] else "Inactivo",
                "Nuevo" if persona["accion"] == "nuevo" else "Ya existe",
            ))

        for pago in self._plan["pagos"]:
            self.tabla_pagos.insertar((
                pago["nucleo_app"],
                pago["militante_ci"],
                pago["militante_nombre"],
                f"{pago['mes']} {pago['anio']}",
                formatear_moneda(pago["cuota"]),
                "Sí" if pago["pagado"] == "SI" else "No",
                "Nuevo" if pago["accion"] == "nuevo" else "Ya existe",
            ))

    # ==========================================================
    # ANÁLISIS E IMPORTACIÓN
    # ==========================================================
    def _analizar(self):
        if not self._archivo:
            messagebox.showwarning(
                "Sin archivo", "Seleccione primero una base de datos.",
                parent=self,
            )
            return

        self._set_estado("Analizando la base de datos externa...",
                         Colores.WARNING)
        self.btn_analizar.configure(state="disabled")
        self.btn_importar.configure(state="disabled")
        self.update_idletasks()

        try:
            plan = analizar_migracion(self._archivo)
        except Exception as e:
            plan = {"ok": False, "error": str(e)}

        self.btn_analizar.configure(state="normal")
        if not plan.get("ok"):
            self._plan = None
            self.lbl_resumen.configure(
                text=f"No se pudo analizar el archivo:\n{plan.get('error')}",
                text_color=Colores.DANGER,
            )
            self.lbl_aviso.configure(text="")
            self._set_estado("", Colores.TEXT_SECONDARY)
            messagebox.showerror(
                "No se pudo analizar", plan.get("error", "Error desconocido"),
                parent=self,
            )
            return

        self._plan = plan
        self._mostrar_resumen(plan["resumen"])
        self._cargar_tablas()
        self.btn_importar.configure(state="normal")
        self._set_estado(
            "Vista previa lista. Revise los datos y confirme la importación.",
            Colores.SUCCESS,
        )

    def _mostrar_resumen(self, r):
        lineas = [
            f"Militantes: {r['militantes_total']} en total · "
            f"{r['militantes_nuevos']} nuevos · "
            f"{r['militantes_existentes']} ya existen · "
            f"{r['militantes_inactivos']} inactivos",
            f"Núcleos: {len(r['nucleos'])} · "
            f"{len(r['nucleos_nuevos'])} nuevos: "
            f"{', '.join(r['nucleos_nuevos']) or 'ninguno'}",
            f"Pagos: {r['pagos_total']} únicos · "
            f"{r['pagos_nuevos']} nuevos · "
            f"{r['pagos_existentes']} ya existen · "
            f"{r['pagos_sin_periodo']} sin período · "
            f"{r['pagos_sin_match']} sin vincular",
            f"Duplicados consolidados: {r['pagos_duplicados']} "
            f"({r['duplicados_identicos']} idénticos, "
            f"{r['duplicados_diferentes']} con diferencias)",
            f"Cuota externa acumulada: {formatear_moneda(r['cuota_total'])}",
        ]
        self.lbl_resumen.configure(
            text="\n".join(lineas), text_color=Colores.TEXT_PRIMARY,
        )

        avisos = list(r.get("advertencias") or [])
        if r["duplicados_diferentes"]:
            avisos.append(
                f"{r['duplicados_diferentes']} duplicado(s) tienen valores "
                f"diferentes; se conservará la fila con más datos y se "
                f"marcará para revisión."
            )
        if r["pagos_sin_periodo"]:
            avisos.append(
                f"{r['pagos_sin_periodo']} fila(s) sin mes o año no se "
                f"pueden importar y se omitirán."
            )
        if r["pagos_sin_match"]:
            avisos.append(
                f"{r['pagos_sin_match']} pago(s) no se pudieron vincular con "
                f"un militante y se omitirán."
            )
        self.lbl_aviso.configure(text="\n".join(avisos))

    def _importar(self):
        if not self._plan:
            return
        r = self._plan["resumen"]
        pregunta = (
            f"Se importarán {r['militantes_nuevos']} militantes nuevos y "
            f"{r['pagos_nuevos']} pagos.\n"
            f"{r['militantes_existentes']} militantes y "
            f"{r['pagos_existentes']} pagos ya existen y "
            + (
                "serán actualizados."
                if self.var_actualizar.get()
                else "serán omitidos."
            )
            + "\n\nSe creará un respaldo automático de la base actual antes "
              "de aplicar los cambios.\n\n¿Desea continuar?"
        )
        if not messagebox.askyesno(
            "Confirmar importación", pregunta, parent=self, icon="warning",
        ):
            return

        self._set_estado("Importando datos y creando respaldo...",
                         Colores.WARNING)
        self.btn_importar.configure(state="disabled")
        self.btn_analizar.configure(state="disabled")
        self.update_idletasks()

        try:
            resultado = aplicar_migracion(
                self._plan, self.usuario,
                actualizar_existentes=self.var_actualizar.get(),
            )
        except Exception as e:
            resultado = {"ok": False, "error": str(e)}

        self.btn_analizar.configure(state="normal")
        if not resultado.get("ok"):
            self._set_estado("La importación falló; no se guardaron cambios.",
                             Colores.DANGER)
            messagebox.showerror(
                "Error al importar",
                f"{resultado.get('error')}\n\n"
                f"Respaldo: {resultado.get('respaldo', 'no creado')}",
                parent=self,
            )
            self.btn_importar.configure(state="normal")
            return

        self._plan = None
        self.btn_importar.configure(state="disabled")
        self._set_estado("Importación completada correctamente.",
                         Colores.SUCCESS)
        self.lbl_aviso.configure(text="")
        self.lbl_resumen.configure(
            text="Importación completada. Analice de nuevo para verificar "
                 "el estado actual de la base.",
            text_color=Colores.TEXT_PRIMARY,
        )
        self.tabla_militantes.limpiar()
        self.tabla_pagos.limpiar()
        self._cargar_filtros_exportacion()

        errores = resultado.get("errores") or []
        detalle_errores = ""
        if errores:
            detalle_errores = f"\n\nIncidencias: {len(errores)}\n" + "\n".join(
                f"· {nombre}: {motivo}" for nombre, motivo in errores[:8]
            )
        messagebox.showinfo(
            "Importación completada",
            f"Militantes creados: {resultado['militantes_creados']}\n"
            f"Militantes ya existentes: {resultado['militantes_existentes']}\n"
            f"Pagos creados: {resultado['pagos_creados']}\n"
            f"Pagos actualizados: {resultado['pagos_actualizados']}\n"
            f"Pagos omitidos: {resultado['pagos_omitidos']}\n"
            f"{detalle_errores}\n\n"
            f"Respaldo guardado en:\n{resultado['respaldo']}",
            parent=self,
        )

    # ==========================================================
    # EXPORTACIÓN
    # ==========================================================
    def _exportar(self):
        carpeta = self.var_carpeta.get().strip()
        if not carpeta:
            messagebox.showwarning(
                "Sin carpeta", "Seleccione una carpeta de destino.",
                parent=self,
            )
            return

        filtros = {
            "nucleo": self.combo_nucleo.get(),
            "anio": self.combo_anio.get(),
        }
        self.btn_exportar.configure(state="disabled")
        self.lbl_exportacion.configure(
            text="Exportando datos...", text_color=Colores.WARNING,
        )
        self.update_idletasks()

        try:
            resultado = exportar_csv(carpeta, filtros)
        except Exception as e:
            resultado = {"ok": False, "error": str(e)}

        self.btn_exportar.configure(state="normal")
        if not resultado.get("ok"):
            self.lbl_exportacion.configure(
                text=f"No se pudo exportar: {resultado.get('error')}",
                text_color=Colores.DANGER,
            )
            messagebox.showerror(
                "Error al exportar", resultado.get("error", "Error desconocido"),
                parent=self,
            )
            return

        self.lbl_exportacion.configure(
            text=f"Exportación completada: {resultado['militantes']} "
                 f"militantes y {resultado['pagos']} pagos en "
                 f"{resultado['nucleos']} núcleo(s).\n"
                 f"Carpeta: {resultado['carpeta']}",
            text_color=Colores.SUCCESS,
        )
        messagebox.showinfo(
            "Exportación completada",
            f"Se generaron {len(resultado['archivos'])} archivos:\n\n"
            + "\n".join(Path(a).name for a in resultado["archivos"])
            + f"\n\nCarpeta:\n{resultado['carpeta']}",
            parent=self,
        )

    # ----------------------------------------------------------
    def _set_estado(self, texto, color):
        self.lbl_estado.configure(text=texto, text_color=color)
