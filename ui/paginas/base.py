"""
ui/paginas/base.py
Clase base para todas las páginas del sistema.
"""
import customtkinter as ctk

from ui.estilos import Colores, Fuentes, Dim


class PaginaBase(ctk.CTkFrame):
    """
    Clase base para páginas. Define:
      - Título de la página
      - Botón de refresco (opcional)
      - Método on_mostrar() para recargar datos al entrar
      - Método on_ocultar() para limpiar al salir
    """

    # Nombre interno (clave en el router)
    NOMBRE = "base"
    # Etiqueta visible en el botón de navegación
    ETIQUETA = "Base"
    ICONO = ""
    # Permiso requerido (None = visible para todos)
    PERMISO = None

    def __init__(self, master, app, usuario: dict):
        super().__init__(master, fg_color=Colores.BG_APP, corner_radius=0)
        self.app = app               # Referencia a VentanaPrincipal
        self.usuario = usuario
        self._construir_layout()

    # ----------------------------------------------------------
    def _construir_layout(self):
        """Layout común: título + área de contenido."""
        # Cabecera de la página
        self.frame_header = ctk.CTkFrame(
            self, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        self.frame_header.pack(fill="x", padx=15, pady=(15, 5))

        ctk.CTkLabel(
            self.frame_header,
            text=self.ETIQUETA.upper(),
            font=Fuentes.ENCABEZADO,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(side="left", padx=15, pady=10)

        # Botón de refrescar (a la derecha)
        self.btn_refresh = ctk.CTkButton(
            self.frame_header,
            text="Refrescar",
            command=self.refrescar,
            width=110, height=32,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT,
            hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_refresh.pack(side="right", padx=15, pady=10)

        # Área de contenido (cada página la llena)
        self.frame_contenido = ctk.CTkFrame(
            self, fg_color="transparent",
        )
        self.frame_contenido.pack(fill="both", expand=True, padx=15, pady=(5, 15))

    # ----------------------------------------------------------
    # Métodos que las subclases pueden sobrescribir
    # ----------------------------------------------------------
    def on_mostrar(self):
        """Se llama cada vez que la página se vuelve visible."""
        pass

    def on_ocultar(self):
        """Se llama cuando la página se oculta (cambio de pestaña)."""
        pass

    def refrescar(self):
        """Recarga los datos de la página. Sobrescribir si aplica."""
        pass