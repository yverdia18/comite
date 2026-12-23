"""
ui/estilos.py
Paleta de colores (claro/oscuro), fuentes, dimensiones y helpers de ventana.
Tema por defecto: OSCURO estilo VS Code.
"""
import sys
import customtkinter as ctk


# ============================================================
# TEMA Y MODO
# ============================================================

MODO_ACTUAL = "dark"   # "dark" | "light"

def configurar_tema_inicial(modo: str = "dark"):
    global MODO_ACTUAL
    MODO_ACTUAL = modo
    ctk.set_appearance_mode(modo)
    ctk.set_default_color_theme("blue")
    refrescar_colores()


def cambiar_modo(modo: str):
    """Cambia el modo en caliente (los colores requieren refrescar la UI)."""
    global MODO_ACTUAL
    MODO_ACTUAL = modo
    ctk.set_appearance_mode(modo)


def modo_actual() -> str:
    return MODO_ACTUAL


# ============================================================
# PALETAS
# ============================================================

class _ColoresDark:
    # ====== Identidad (VS Code Dark) ======
    PRIMARY = "#1e1e1e"           # fondo de la barra superior
    PRIMARY_HOVER = "#2d2d2d"
    PRIMARY_LIGHT = "#252526"

    # ====== Acentos ======
    ACCENT = "#0e639c"            # azul VS Code
    ACCENT_HOVER = "#1177bb"
    ACCENT_LIGHT = "#264f78"

    # ====== Estados ======
    SUCCESS = "#16a34a"
    SUCCESS_HOVER = "#15803d"
    SUCCESS_LIGHT = "#1e4620"

    WARNING = "#d97706"
    WARNING_HOVER = "#b45309"
    WARNING_LIGHT = "#4a3a1a"

    DANGER = "#dc2626"
    DANGER_HOVER = "#b91c1c"
    DANGER_LIGHT = "#4a1f1f"

    INFO = "#7c3aed"
    INFO_HOVER = "#6d28d9"

    MUTED = "#4b5563"
    MUTED_HOVER = "#374151"

    # ====== Fondos ======
    BG_APP = "#1e1e1e"            # fondo principal
    BG_CARD = "#252526"           # tarjetas/paneles
    BG_CARD_ALT = "#2d2d30"       # variante más clara
    BG_DISABLED = "#3a3a3a"
    BG_HOVER = "#2a2d2e"

    # ====== Textos ======
    TEXT_PRIMARY = "#d4d4d4"      # texto principal
    TEXT_SECONDARY = "#858585"    # texto secundario
    TEXT_DISABLED = "#6b6b6b"
    TEXT_ON_DARK = "#ffffff"

    # ====== Bordes ======
    BORDER = "#3e3e42"
    BORDER_HOVER = "#0e639c"
    BORDER_FOCUS = "#1177bb"

    # ====== Extras ======
    DIVIDER = "#3e3e42"
    SHADOW = "#00000040"


class _ColoresLight:
    # ====== Identidad ======
    PRIMARY = "#2c3e50"
    PRIMARY_HOVER = "#34495e"
    PRIMARY_LIGHT = "#3d566e"

    # ====== Acentos ======
    ACCENT = "#3498db"
    ACCENT_HOVER = "#2980b9"
    ACCENT_LIGHT = "#ecf5fc"

    # ====== Estados ======
    SUCCESS = "#27ae60"
    SUCCESS_HOVER = "#229954"
    SUCCESS_LIGHT = "#eafaf1"

    WARNING = "#e67e22"
    WARNING_HOVER = "#d35400"
    WARNING_LIGHT = "#fef5e7"

    DANGER = "#e74c3c"
    DANGER_HOVER = "#c0392b"
    DANGER_LIGHT = "#fdedec"

    INFO = "#9b59b6"
    INFO_HOVER = "#8e44ad"

    MUTED = "#95a5a6"
    MUTED_HOVER = "#7f8c8d"

    # ====== Fondos ======
    BG_APP = "#ecf0f1"
    BG_CARD = "#ffffff"
    BG_CARD_ALT = "#f8f9fa"
    BG_DISABLED = "#f5f5f5"
    BG_HOVER = "#e8f0f7"

    # ====== Textos ======
    TEXT_PRIMARY = "#2c3e50"
    TEXT_SECONDARY = "#7f8c8d"
    TEXT_DISABLED = "#aaaaaa"
    TEXT_ON_DARK = "#ffffff"

    # ====== Bordes ======
    BORDER = "#dcdcdc"
    BORDER_HOVER = "#3498db"
    BORDER_FOCUS = "#2980b9"

    # ====== Extras ======
    DIVIDER = "#e1e1e1"
    SHADOW = "#00000015"


# Instancia activa ÚNICA: se accede como `Colores.ACCENT`, etc.
# Se actualiza EN SITIO para que todos los módulos que hicieron
# `from ui.estilos import Colores` vean también los nuevos valores.
Colores = _ColoresDark() if MODO_ACTUAL == "dark" else _ColoresLight()


def refrescar_colores():
    """Actualiza la instancia global de Colores según el modo actual."""
    paleta = _ColoresDark() if MODO_ACTUAL == "dark" else _ColoresLight()
    for nombre, valor in vars(type(paleta)).items():
        if not nombre.startswith("_") and isinstance(valor, str):
            setattr(Colores, nombre, valor)
    return Colores


# ============================================================
# FUENTES
# ============================================================

class Fuentes:
    FAMILIA = "Segoe UI"

    LOGO = (FAMILIA, 40, "bold")
    TITULO_GRANDE = (FAMILIA, 22, "bold")
    KPI = (FAMILIA, 20, "bold")
    TITULO = (FAMILIA, 18, "bold")
    SUBTITULO = (FAMILIA, 14, "bold")
    ENCABEZADO = (FAMILIA, 12, "bold")
    NORMAL = (FAMILIA, 11)
    NORMAL_BOLD = (FAMILIA, 11, "bold")
    PEQUENA = (FAMILIA, 10)
    PEQUENA_BOLD = (FAMILIA, 10, "bold")
    MINI = (FAMILIA, 9)


# ============================================================
# DIMENSIONES
# ============================================================

class Dim:
    PADDING = 10
    PADDING_SM = 5
    PADDING_LG = 20
    RADIUS = 8
    RADIUS_SM = 5
    ENTRY_WIDTH = 250
    BTN_HEIGHT = 32
    BTN_WIDTH_SM = 40
    BTN_WIDTH_MD = 120
    BTN_WIDTH_LG = 200


# ============================================================
# HELPERS DE VENTANA
# ============================================================

def iniciar_pantalla_completa(ventana, bloquear_atajos: bool = True):
    ventana.update_idletasks()
    ventana.attributes("-fullscreen", True)
    if bloquear_atajos:
        ventana.bind("<F11>", lambda e: "break")
        ventana.bind("<Escape>", lambda e: "break")
        ventana.protocol("WM_DELETE_WINDOW", lambda: None)


def permitir_cierre(ventana):
    ventana.protocol("WM_DELETE_WINDOW", ventana.destroy)


def salir_pantalla_completa(ventana):
    ventana.attributes("-fullscreen", False)