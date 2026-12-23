"""
ui/paginas/configuracion.py
Página de configuración (solo Admin).
"""
import customtkinter as ctk

from ui.paginas.base import PaginaBase
from ui.estilos import Colores, Fuentes, Dim


class PaginaConfiguracion(PaginaBase):
    NOMBRE = "configuracion"
    ETIQUETA = "Configuración"
    ICONO = ""
    PERMISO = "gestionar_usuarios"  # Solo admin

    def _construir_layout(self):
        super()._construir_layout()

        contenedor = ctk.CTkScrollableFrame(
            self.frame_contenido, fg_color="transparent",
        )
        contenedor.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            contenedor, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            card, text="ADMINISTRACIÓN DEL SISTEMA",
            font=Fuentes.TITULO, text_color=Colores.TEXT_PRIMARY,
        ).pack(anchor="w", padx=24, pady=(22, 6))

        ctk.CTkLabel(
            card,
            text="Gestione las cuentas de usuario, los roles y el núcleo "
                 "asignado a cada secretario.",
            font=Fuentes.NORMAL, text_color=Colores.TEXT_SECONDARY,
            wraplength=720, justify="left", anchor="w",
        ).pack(fill="x", padx=24)

        ctk.CTkButton(
            card, text="GESTIONAR USUARIOS Y ROLES",
            command=self._abrir_usuarios,
            height=44, width=340,
            font=Fuentes.NORMAL_BOLD,
            fg_color=Colores.INFO,
            hover_color=Colores.INFO_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(anchor="w", padx=24, pady=(18, 24))

        card_datos = ctk.CTkFrame(
            contenedor, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        card_datos.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            card_datos, text="IMPORTAR / EXPORTAR DATOS",
            font=Fuentes.TITULO, text_color=Colores.TEXT_PRIMARY,
        ).pack(anchor="w", padx=24, pady=(22, 6))

        ctk.CTkLabel(
            card_datos,
            text="Migre militantes y pagos desde otra base SQLite, o "
                 "exporte núcleos, militantes y pagos a CSV. Toda "
                 "importación muestra una vista previa y crea un respaldo "
                 "automático antes de escribir.",
            font=Fuentes.NORMAL, text_color=Colores.TEXT_SECONDARY,
            wraplength=720, justify="left", anchor="w",
        ).pack(fill="x", padx=24)

        ctk.CTkButton(
            card_datos, text="IMPORTAR / EXPORTAR DATOS",
            command=self._abrir_importar_exportar,
            height=44, width=340,
            font=Fuentes.NORMAL_BOLD,
            fg_color=Colores.ACCENT,
            hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(anchor="w", padx=24, pady=(18, 24))

        nota = ctk.CTkFrame(
            contenedor, fg_color=Colores.BG_CARD_ALT, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        nota.pack(fill="x")
        ctk.CTkLabel(
            nota,
            text="Otras opciones de configuración estarán disponibles "
                 "en próximas versiones.",
            font=Fuentes.PEQUENA, text_color=Colores.TEXT_SECONDARY,
            wraplength=720, justify="left", anchor="w",
        ).pack(fill="x", padx=20, pady=14)

    def _abrir_usuarios(self):
        from ui.dialogos.gestionar_usuarios import DialogoGestionarUsuarios
        DialogoGestionarUsuarios(self, self.usuario)

    def _abrir_importar_exportar(self):
        from ui.dialogos.importar_exportar import DialogoImportarExportar
        DialogoImportarExportar(self, self.usuario)
