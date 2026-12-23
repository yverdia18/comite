"""
ui/widgets/tooltip.py
ToolTip moderno basado en CTkToplevel.
"""
import customtkinter as ctk
from ui.estilos import Colores, Fuentes


class ToolTip:
    """Tooltip flotante que aparece al pasar el mouse sobre un widget."""

    def __init__(self, widget, texto: str, delay: int = 500):
        self.widget = widget
        self.texto = texto
        self.delay = delay
        self.tooltip_window: ctk.CTkToplevel | None = None
        self._after_id = None

        widget.bind("<Enter>", self._programar, add="+")
        widget.bind("<Leave>", self._ocultar, add="+")
        widget.bind("<ButtonPress>", self._ocultar, add="+")

    def _programar(self, event=None):
        self._cancelar()
        self._after_id = self.widget.after(self.delay, self._mostrar)

    def _cancelar(self):
        if self._after_id:
            self.widget.after_cancel(self._after_id)
            self._after_id = None

    def _mostrar(self):
        if self.tooltip_window is not None:
            return

        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5

        self.tooltip_window = ctk.CTkToplevel(self.widget)
        self.tooltip_window.wm_overrideredirect(True)
        self.tooltip_window.wm_geometry(f"+{x}+{y}")
        self.tooltip_window.attributes("-topmost", True)

        label = ctk.CTkLabel(
            self.tooltip_window,
            text=self.texto,
            fg_color=Colores.BG_CARD_ALT,
            text_color=Colores.TEXT_PRIMARY,
            corner_radius=6,
            border_width=1,
            border_color=Colores.BORDER,
            font=Fuentes.MINI,
            padx=10,
            pady=5,
            justify="left",
        )
        label.pack()

    def _ocultar(self, event=None):
        self._cancelar()
        if self.tooltip_window is not None:
            self.tooltip_window.destroy()
            self.tooltip_window = None