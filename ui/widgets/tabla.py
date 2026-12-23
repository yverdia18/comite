"""
ui/widgets/tabla.py
Estilos compartidos y tabla reutilizable con autoajuste de columnas,
scroll vertical y scroll horizontal cuando el contenido no cabe.
"""
import tkinter.font as tkfont
import tkinter.ttk as ttk

import customtkinter as ctk

from ui.estilos import Colores, Fuentes, modo_actual

_PADDING_COLUMNA = 26


def configurar_estilo_treeview(nombre: str, rowheight: int = 30) -> ttk.Style:
    """
    Configura un estilo de Treeview y sus scrollbars.
    `nombre` debe usarse luego como f"{nombre}.Treeview".
    """
    estilo = ttk.Style()
    try:
        estilo.theme_use("clam")
    except Exception:
        pass

    if modo_actual() == "dark":
        bg_row = "#252526"
        bg_head = "#1e1e1e"
        fg_text = "#d4d4d4"
        fg_head = "#ffffff"
        sel_bg = "#0e639c"
    else:
        bg_row = "#ffffff"
        bg_head = "#2c3e50"
        fg_text = "#2c3e50"
        fg_head = "#ffffff"
        sel_bg = "#3498db"

    estilo.configure(
        f"{nombre}.Treeview",
        background=bg_row,
        foreground=fg_text,
        rowheight=rowheight,
        fieldbackground=bg_row,
        borderwidth=0,
        font=Fuentes.PEQUENA,
    )
    estilo.configure(
        f"{nombre}.Treeview.Heading",
        background=bg_head,
        foreground=fg_head,
        font=Fuentes.PEQUENA_BOLD,
        borderwidth=0,
        relief="flat",
    )
    estilo.map(
        f"{nombre}.Treeview",
        background=[("selected", sel_bg)],
        foreground=[("selected", "white")],
    )
    estilo.map(
        f"{nombre}.Treeview.Heading",
        background=[("active", bg_head)],
    )
    for orientacion in ("Vertical", "Horizontal"):
        estilo.configure(
            f"{nombre}.{orientacion}.TScrollbar",
            background=Colores.BG_CARD_ALT,
            troughcolor=Colores.BG_APP,
            bordercolor=Colores.BG_APP,
            arrowcolor=Colores.TEXT_SECONDARY,
            darkcolor=Colores.BG_CARD_ALT,
            lightcolor=Colores.BG_CARD_ALT,
        )
    return estilo


class TablaScroll(ctk.CTkFrame):
    """
    Tabla con scroll vertical permanente y horizontal automático.

    - Ajusta el ancho de cada columna al contenido (encabezado + celdas).
    - Si la suma de columnas supera el ancho visible, aparece el scroll
      horizontal; si cabe, se oculta.
    - Distribuye el espacio sobrante entre las columnas con `pesos`.
    """

    def __init__(
        self,
        master,
        columnas,
        encabezados=None,
        estilo="Tabla",
        height=8,
        anchos_minimos=None,
        anchos_maximos=None,
        anchors=None,
        pesos=None,
        **kwargs,
    ):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.columnas = tuple(columnas)
        self.encabezados = dict(encabezados or {})
        self._anchos_min = dict(anchos_minimos or {})
        self._anchos_max = dict(anchos_maximos or {})
        self._anchors = dict(anchors or {})
        self._pesos = dict(pesos or {})
        self._job_ajuste = None

        self._fuente = tkfont.Font(
            family=Fuentes.PEQUENA[0], size=Fuentes.PEQUENA[1]
        )
        self._fuente_bold = tkfont.Font(
            family=Fuentes.PEQUENA_BOLD[0],
            size=Fuentes.PEQUENA_BOLD[1],
            weight="bold",
        )

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            self,
            columns=self.columnas,
            show="headings",
            style=f"{estilo}.Treeview",
            height=height,
        )

        for columna in self.columnas:
            self.tree.heading(
                columna, text=self.encabezados.get(columna, columna)
            )
            self.tree.column(
                columna,
                width=self._anchos_min.get(columna, 80),
                minwidth=self._anchos_min.get(columna, 40),
                anchor=self._anchors.get(columna, "w"),
                stretch=False,
            )

        self.vsb = ttk.Scrollbar(
            self,
            orient="vertical",
            command=self.tree.yview,
            style=f"{estilo}.Vertical.TScrollbar",
        )
        self.hsb = ttk.Scrollbar(
            self,
            orient="horizontal",
            command=self.tree.xview,
            style=f"{estilo}.Horizontal.TScrollbar",
        )
        self.tree.configure(
            yscrollcommand=self._al_scroll_vertical,
            xscrollcommand=self._al_scroll_horizontal,
        )

        self.tree.grid(row=0, column=0, sticky="nsew")
        self.vsb.grid(row=0, column=1, sticky="ns")
        self.hsb.grid(row=1, column=0, sticky="ew")

        self.bind("<Configure>", self._programar_autoajuste)
        self.after_idle(self._programar_autoajuste)

    # ----------------------------------------------------------
    # Scrolls
    # ----------------------------------------------------------
    def _al_scroll_vertical(self, first, last):
        self.vsb.set(first, last)

    def _al_scroll_horizontal(self, first, last):
        self.hsb.set(first, last)
        if float(first) <= 0.0 and float(last) >= 1.0:
            self.hsb.grid_remove()
        else:
            self.hsb.grid()

    # ----------------------------------------------------------
    # Autoajuste
    # ----------------------------------------------------------
    def _programar_autoajuste(self, event=None):
        if self._job_ajuste is not None:
            try:
                self.after_cancel(self._job_ajuste)
            except Exception:
                pass
        self._job_ajuste = self.after(60, self._ejecutar_autoajuste)

    def _ejecutar_autoajuste(self):
        self._job_ajuste = None
        if self.winfo_exists():
            self.autoajustar()

    def autoajustar(self):
        """Calcula los anchos según el contenido y el espacio disponible."""
        if not self.winfo_exists():
            return

        filas = self.tree.get_children()
        valores_por_columna = {col: [] for col in self.columnas}

        for item in filas:
            valores = self.tree.item(item, "values")
            for indice, col in enumerate(self.columnas):
                if indice < len(valores):
                    valores_por_columna[col].append(str(valores[indice]))

        anchos = {}
        for col in self.columnas:
            encabezado = self.encabezados.get(col, col)
            ancho = self._fuente_bold.measure(str(encabezado)) + _PADDING_COLUMNA
            for texto in valores_por_columna[col]:
                ancho = max(
                    ancho, self._fuente.measure(texto) + _PADDING_COLUMNA
                )
            minimo = self._anchos_min.get(col, 50)
            maximo = self._anchos_max.get(col, 460)
            anchos[col] = max(minimo, min(ancho, maximo))

        total = sum(anchos.values())
        disponible = self.tree.winfo_width()
        if disponible <= 1:
            disponible = self.winfo_width() - 20
        else:
            # El Treeview reserva un pequeño borde interno; descontarlo evita
            # que aparezca el scroll horizontal por 1-2 píxeles.
            disponible -= 4

        if disponible > total:
            pesos = {
                col: self._pesos.get(col, 0) for col in self.columnas
            }
            suma_pesos = sum(pesos.values())
            if suma_pesos <= 0:
                pesos = {col: 1 for col in self.columnas}
                suma_pesos = len(self.columnas)
            extra = disponible - total
            for col in self.columnas:
                if pesos.get(col, 0):
                    anchos[col] += int(extra * pesos[col] / suma_pesos)

        for col in self.columnas:
            self.tree.column(
                col,
                width=max(40, int(anchos[col])),
                minwidth=self._anchos_min.get(col, 40),
                stretch=False,
            )

        # Actualiza el estado del scroll horizontal tras aplicar anchos.
        self.update_idletasks()
        self._al_scroll_horizontal(*self.tree.xview())

    # ----------------------------------------------------------
    # Utilidades de datos
    # ----------------------------------------------------------
    def limpiar(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def insertar(self, valores, iid=None, tags=()):
        kwargs = {"values": valores, "tags": tags}
        if iid is not None:
            kwargs["iid"] = iid
        return self.tree.insert("", "end", **kwargs)

    def destroy(self):
        if self._job_ajuste is not None:
            try:
                self.after_cancel(self._job_ajuste)
            except Exception:
                pass
            self._job_ajuste = None
        super().destroy()
