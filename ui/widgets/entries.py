"""
ui/widgets/entries.py
Entries personalizados con placeholder, habilitación dinámica y tooltips.
"""
import customtkinter as ctk
from ui.estilos import Colores, Fuentes


class EntryConPlaceholder(ctk.CTkEntry):
    """Entry con texto de placeholder."""

    def __init__(self, master=None, placeholder: str = "", **kwargs):
        super().__init__(master, **kwargs)
        self.placeholder = placeholder
        self.placeholder_activo = False
        self.valor_original = ""

        self.bind("<FocusIn>", self._foco_entrada, add="+")
        self.bind("<FocusOut>", self._foco_salida, add="+")

        self._mostrar_placeholder()

    def _mostrar_placeholder(self):
        if not super().get():
            self.placeholder_activo = True
            self.configure(text_color=Colores.TEXT_DISABLED)
            self.insert(0, self.placeholder)

    def _foco_entrada(self, event=None):
        if self.placeholder_activo:
            self.delete(0, "end")
            self.configure(text_color=Colores.TEXT_PRIMARY)
            self.placeholder_activo = False

    def _foco_salida(self, event=None):
        if not super().get():
            self._mostrar_placeholder()

    def get(self) -> str:
        if self.placeholder_activo:
            return ""
        return super().get()

    def set(self, valor: str):
        self.delete(0, "end")
        if valor:
            self.insert(0, str(valor))
            self.configure(text_color=Colores.TEXT_PRIMARY)
            self.placeholder_activo = False
        else:
            self._mostrar_placeholder()


class EntryDeshabilitadoConPlaceholder(ctk.CTkEntry):
    """Entry que puede estar deshabilitado o habilitado con placeholder."""

    def __init__(self, master=None, placeholder: str = "", **kwargs):
        super().__init__(master, **kwargs)
        self.placeholder = placeholder
        self.valor_real = ""
        self.esta_habilitado = False

        self._config_estilo_deshabilitado()
        self._mostrar_placeholder()
        self.bind("<Key>", self._manejar_tecla, add="+")
        self.bind("<Button-1>", self._manejar_clic, add="+")

    # --- estilos ---
    def _config_estilo_habilitado(self):
        self.configure(
            fg_color=Colores.BG_CARD,
            text_color=Colores.TEXT_PRIMARY,
            border_color=Colores.ACCENT,
        )
        self.esta_habilitado = True

    def _config_estilo_deshabilitado(self):
        self.configure(
            fg_color=Colores.BG_DISABLED,
            text_color=Colores.TEXT_DISABLED,
            border_color=Colores.MUTED,
        )
        self.esta_habilitado = False

    def _mostrar_placeholder(self):
        if not self.valor_real and not self.esta_habilitado:
            self.delete(0, "end")
            self.insert(0, self.placeholder)
            self.configure(text_color=Colores.TEXT_DISABLED)

    # --- API pública ---
    def habilitar(self):
        self._config_estilo_habilitado()
        self.delete(0, "end")
        self.configure(text_color=Colores.TEXT_PRIMARY)
        self.valor_real = ""
        self.focus_set()

    def deshabilitar(self):
        self._config_estilo_deshabilitado()
        self._mostrar_placeholder()

    def establecer_valor(self, valor: str):
        if valor:
            self.valor_real = str(valor)
            self.delete(0, "end")
            self.insert(0, str(valor))
            self.configure(text_color=Colores.TEXT_PRIMARY)
            self.esta_habilitado = True
            self._config_estilo_habilitado()
        else:
            self.valor_real = ""
            self._config_estilo_deshabilitado()
            self._mostrar_placeholder()

    def get(self) -> str:
        if self.esta_habilitado and self.valor_real:
            return self.valor_real
        return super().get() if not self.esta_habilitado else self.valor_real

    def get_valor_real(self) -> str:
        return self.valor_real

    # --- eventos ---
    def _manejar_tecla(self, event):
        if not self.esta_habilitado:
            return "break"
        return None

    def _manejar_clic(self, event):
        if not self.esta_habilitado:
            self._mostrar_tooltip()
            return "break"
        return None

    def _mostrar_tooltip(self):
        tooltip = ctk.CTkToplevel(self)
        tooltip.wm_overrideredirect(True)
        x = self.winfo_rootx() + 30
        y = self.winfo_rooty() + 25
        tooltip.wm_geometry(f"+{x}+{y}")
        tooltip.attributes("-topmost", True)

        ctk.CTkLabel(
            tooltip,
            text="Primero seleccione un militante",
            fg_color=Colores.BG_CARD_ALT,
            text_color=Colores.TEXT_PRIMARY,
            corner_radius=6,
            border_width=1,
            border_color=Colores.BORDER,
            font=Fuentes.MINI,
            padx=8,
            pady=4,
        ).pack()
        tooltip.after(2000, tooltip.destroy)


class EntryCodigoTransferencia(ctk.CTkEntry):
    """Entry especial para el código de transferencia (dinámico)."""

    def __init__(self, master=None, placeholder: str = "", **kwargs):
        super().__init__(master, **kwargs)
        self.placeholder = placeholder
        self.placeholder_activo = True
        self.esta_habilitado = False

        self.configure(
            fg_color=Colores.BG_DISABLED,
            text_color=Colores.TEXT_DISABLED,
            border_color=Colores.MUTED,
        )
        self._mostrar_placeholder()
        self.bind("<Button-1>", self._al_hacer_clic, add="+")

    def _mostrar_placeholder(self):
        if self.placeholder_activo and not self.esta_habilitado:
            self.delete(0, "end")
            self.insert(0, self.placeholder)
            self.configure(text_color=Colores.TEXT_DISABLED)

    def habilitar(self):
        self.esta_habilitado = True
        self.placeholder_activo = False
        self.delete(0, "end")
        self.configure(
            fg_color=Colores.BG_CARD,
            text_color=Colores.TEXT_PRIMARY,
            border_color=Colores.ACCENT,
        )
        self.focus_set()

    def deshabilitar(self):
        self.esta_habilitado = False
        self.placeholder_activo = True
        self.delete(0, "end")
        self.insert(0, self.placeholder)
        self.configure(
            fg_color=Colores.BG_DISABLED,
            text_color=Colores.TEXT_DISABLED,
            border_color=Colores.MUTED,
        )

    def establecer_valor(self, valor: str):
        if valor and valor != self.placeholder:
            self.esta_habilitado = True
            self.placeholder_activo = False
            self.delete(0, "end")
            self.insert(0, valor)
            self.configure(
                fg_color=Colores.BG_CARD,
                text_color=Colores.TEXT_PRIMARY,
                border_color=Colores.ACCENT,
            )
        else:
            self.deshabilitar()

    def get_valor(self) -> str:
        if self.placeholder_activo or not self.esta_habilitado:
            return ""
        return super().get()

    def _al_hacer_clic(self, event):
        if not self.esta_habilitado:
            tooltip = ctk.CTkToplevel(self)
            tooltip.wm_overrideredirect(True)
            x = self.winfo_rootx() + 30
            y = self.winfo_rooty() + 25
            tooltip.wm_geometry(f"+{x}+{y}")
            tooltip.attributes("-topmost", True)

            ctk.CTkLabel(
                tooltip,
                text="Marque 'Pago' y seleccione TRANSFERENCIA",
                fg_color=Colores.BG_CARD_ALT,
                text_color=Colores.TEXT_PRIMARY,
                corner_radius=6,
                border_width=1,
                border_color=Colores.BORDER,
                font=Fuentes.MINI,
                padx=8,
                pady=4,
            ).pack()
            tooltip.after(2000, tooltip.destroy)
            return "break"
        return None