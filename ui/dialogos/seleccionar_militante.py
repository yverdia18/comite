"""
ui/dialogos/seleccionar_militante.py
Diálogo modal para buscar y seleccionar un militante.
"""
import customtkinter as ctk
from tkinter import messagebox

from ui.estilos import Colores, Fuentes, Dim
from ui.widgets.tabla import configurar_estilo_treeview, TablaScroll
from core.business_logic import listar_militantes


class DialogoSeleccionarMilitante(ctk.CTkToplevel):
    def __init__(self, master, filtro_nucleo: str | None = None):
        super().__init__(master)
        self.filtro_nucleo = filtro_nucleo or None
        self.seleccionado = None
        self._militantes = {}

        self.title("Seleccionar militante")
        self.geometry("760x520")
        self.minsize(620, 420)
        self.configure(fg_color=Colores.BG_APP)
        self.transient(master.winfo_toplevel())
        self.grab_set()
        self._centrar(760, 520)
        self._construir_ui()
        self._cargar()
        self.entry_buscar.focus_set()

    # ----------------------------------------------------------
    def _centrar(self, ancho, alto):
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (ancho // 2)
        y = (self.winfo_screenheight() // 2) - (alto // 2)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")

    # ----------------------------------------------------------
    def _construir_ui(self):
        header = ctk.CTkFrame(self, fg_color=Colores.PRIMARY, corner_radius=0, height=56)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="SELECCIONAR MILITANTE",
            font=Fuentes.SUBTITULO,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left", padx=20)

        if self.filtro_nucleo:
            ctk.CTkLabel(
                header,
                text=f"Núcleo: {self.filtro_nucleo}",
                font=Fuentes.PEQUENA,
                text_color=Colores.TEXT_SECONDARY,
            ).pack(side="right", padx=20)

        # --- Búsqueda ---
        buscador = ctk.CTkFrame(self, fg_color=Colores.BG_CARD, corner_radius=0)
        buscador.pack(fill="x")

        inner = ctk.CTkFrame(buscador, fg_color="transparent")
        inner.pack(fill="x", padx=15, pady=10)

        ctk.CTkLabel(
            inner, text="Buscar:", font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left")

        self.entry_buscar = ctk.CTkEntry(
            inner, height=32, width=260, font=Fuentes.NORMAL,
            placeholder_text="CI o nombre...",
            border_color=Colores.BORDER, fg_color=Colores.BG_CARD_ALT,
        )
        self.entry_buscar.pack(side="left", padx=(6, 6))
        self.entry_buscar.bind("<Return>", lambda e: self._cargar())

        ctk.CTkButton(
            inner, text="Buscar", command=self._cargar,
            width=80, height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            inner, text="Limpiar", command=self._limpiar,
            width=80, height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED, hover_color=Colores.MUTED_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="left", padx=2)

        # --- Tabla ---
        tabla_wrap = ctk.CTkFrame(self, fg_color="transparent")
        tabla_wrap.pack(fill="both", expand=True, padx=15, pady=(10, 5))

        configurar_estilo_treeview("SeleccionMilitante")

        self.tabla = TablaScroll(
            tabla_wrap,
            columnas=("ci", "nombre", "nucleo"),
            encabezados={
                "ci": "CI",
                "nombre": "Nombre y Apellidos",
                "nucleo": "Núcleo",
            },
            estilo="SeleccionMilitante",
            height=10,
            anchos_minimos={"ci": 110, "nombre": 220, "nucleo": 130},
            anchos_maximos={"ci": 170, "nombre": 460, "nucleo": 260},
            anchors={"ci": "e", "nombre": "w", "nucleo": "center"},
            pesos={"nombre": 3, "nucleo": 1},
        )
        self.tabla.pack(fill="both", expand=True)
        self.tree = self.tabla.tree
        self.tree.bind("<Double-Button-1>", lambda e: self._seleccionar())

        # --- Botones ---
        botones = ctk.CTkFrame(self, fg_color="transparent")
        botones.pack(fill="x", padx=15, pady=(5, 15))

        ctk.CTkButton(
            botones, text="Seleccionar", command=self._seleccionar,
            width=150, height=38, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="right", padx=4)

        ctk.CTkButton(
            botones, text="Cancelar", command=self.destroy,
            width=130, height=38, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.DANGER, hover_color=Colores.DANGER_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="right", padx=4)

        self.lbl_resultados = ctk.CTkLabel(
            botones, text="", font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
        )
        self.lbl_resultados.pack(side="left")

    # ----------------------------------------------------------
    def _cargar(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._militantes.clear()

        busqueda = self.entry_buscar.get().strip()
        militantes = listar_militantes(self.filtro_nucleo, busqueda)

        for m in militantes:
            iid = str(m["id"])
            self._militantes[iid] = m
            self.tree.insert(
                "", "end", iid=iid,
                values=(m["ci"], m["nombre"], m["clave_nucleo"]),
            )

        self.lbl_resultados.configure(text=f"{len(militantes)} resultado(s)")
        self.tabla.autoajustar()

        if militantes:
            primero = self.tree.get_children()[0]
            self.tree.selection_set(primero)
            self.tree.focus(primero)

    def _limpiar(self):
        self.entry_buscar.delete(0, "end")
        self._cargar()
        self.entry_buscar.focus_set()

    def _seleccionar(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo(
                "Sin selección",
                "Seleccione un militante de la lista.",
                parent=self,
            )
            return
        self.seleccionado = self._militantes.get(sel[0])
        self.destroy()
