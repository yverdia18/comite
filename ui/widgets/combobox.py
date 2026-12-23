"""
ui/widgets/combobox.py
Combobox condicional que se habilita/deshabilita.
"""
import customtkinter as ctk
from ui.estilos import Colores, Fuentes


class ComboboxCondicional(ctk.CTkComboBox):
    """CTkComboBox que arranca deshabilitado y muestra un placeholder."""

    def __init__(self, master=None, placeholder: str = "", values=None, **kwargs):
        values = values or []
        super().__init__(master, values=values, **kwargs)
        self.placeholder = placeholder
        self.valores_normales = list(values)
        self.esta_habilitado = False

        self.configure(
            state="disabled",
            fg_color=Colores.BG_DISABLED,
            text_color=Colores.TEXT_DISABLED,
            border_color=Colores.MUTED,
            button_color=Colores.MUTED,
            button_hover_color=Colores.MUTED_HOVER,
        )
        self.set(self.placeholder)

    def habilitar(self):
        if not self.esta_habilitado:
            self.esta_habilitado = True
            self.configure(
                state="readonly",
                fg_color=Colores.BG_CARD,
                text_color=Colores.TEXT_PRIMARY,
                border_color=Colores.ACCENT,
                button_color=Colores.ACCENT,
                button_hover_color=Colores.ACCENT_HOVER,
            )
            self.set("")

    def deshabilitar(self):
        self.esta_habilitado = False
        self.configure(
            state="disabled",
            fg_color=Colores.BG_DISABLED,
            text_color=Colores.TEXT_DISABLED,
            border_color=Colores.MUTED,
            button_color=Colores.MUTED,
            button_hover_color=Colores.MUTED_HOVER,
        )
        self.set(self.placeholder)

    def obtener_valor(self):
        if not self.esta_habilitado:
            return None
        valor = self.get()
        return valor if valor != self.placeholder else None