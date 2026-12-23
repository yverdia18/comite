"""
ui/ventana_principal.py
Ventana principal con navegación por páginas (estilo SPA).
"""
import customtkinter as ctk

from ui.estilos import (
    Colores, Fuentes, Dim,
    modo_actual, cambiar_modo, refrescar_colores,
    iniciar_pantalla_completa,
)
from ui.widgets import ToolTip            
from core.roles import display_rol, tiene_permiso


class VentanaPrincipal(ctk.CTk):
    def __init__(self, usuario: dict):
        super().__init__()
        self.usuario = usuario
        self.cerrar_sesion_solicitado = False

        # Registro de páginas: {nombre_interno: clase}
        self.paginas_registradas = {}
        self.paginas_instanciadas = {}
        self.pagina_actual = None
        self.botones_nav = {}

        self.title(
            f"Sistema PCC - {usuario['nombre_completo']} ({display_rol(usuario['rol'])})"
        )

        self.configure(fg_color=Colores.BG_APP)

        self._centrar_ventana(1280, 800)
        self._registrar_paginas()
        self._construir_layout()
        self._cargar_pagina_inicial()
        iniciar_pantalla_completa(self, bloquear_atajos=True)
        
    # ----------------------------------------------------------
    def _centrar_ventana(self, ancho, alto):
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (ancho // 2)
        y = (self.winfo_screenheight() // 2) - (alto // 2)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")

    # ----------------------------------------------------------
    def _registrar_paginas(self):
        """Importa y registra todas las páginas disponibles."""
        from ui.paginas.inicio import PaginaInicio
        from ui.paginas.cotizacion import PaginaCotizacion
        from ui.paginas.militantes import PaginaMilitantes
        from ui.paginas.reportes import PaginaReportes
        from ui.paginas.configuracion import PaginaConfiguracion

        clases = [
            PaginaInicio, PaginaCotizacion, PaginaMilitantes,
            PaginaReportes, PaginaConfiguracion,
        ]
        for cls in clases:
            self.paginas_registradas[cls.NOMBRE] = cls

    # ----------------------------------------------------------
    def _construir_layout(self):
        # ============ HEADER SUPERIOR ============
        self.header = ctk.CTkFrame(
            self, fg_color=Colores.PRIMARY, corner_radius=0, height=70,
        )
        self.header.pack(fill="x", side="top")
        self.header.pack_propagate(False)

        ctk.CTkLabel(
            self.header,
            text="SISTEMA CONTABLE - COMITÉ PCC",
            font=Fuentes.SUBTITULO,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left", padx=25)

        # Botón cambio de tema
        self.btn_tema = ctk.CTkButton(
            self.header,
            text="Tema: Oscuro" if modo_actual() == "dark" else "Tema: Claro",
            command=self._cambiar_tema,
            width=120, height=36,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.ACCENT,
            hover_color=Colores.ACCENT_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_tema.pack(side="right", padx=5)
        ToolTip(self.btn_tema, "Cambiar tema (oscuro/claro)")

        # Botón salir (a la derecha)
        ctk.CTkButton(
            self.header,
            text="Salir",
            command=self._salir_app,
            width=80, height=36,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.DANGER,
            hover_color=Colores.DANGER_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="right", padx=(5, 20))

        # Botón cerrar sesión
        ctk.CTkButton(
            self.header,
            text="Cerrar sesión",
            command=self._cerrar_sesion,
            width=120, height=36,
            font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.WARNING,
            hover_color=Colores.WARNING_HOVER,
            corner_radius=Dim.RADIUS_SM,
        ).pack(side="right", padx=5)

        # Info del usuario
        ctk.CTkLabel(
            self.header,
            text=f"Usuario: {self.usuario['nombre_completo']}  |  {display_rol(self.usuario['rol'])}",
            font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_SECONDARY,
        ).pack(side="right", padx=20)

        # ============ BARRA DE NAVEGACIÓN ============
        self.nav_bar = ctk.CTkFrame(
            self, fg_color=Colores.BG_CARD, corner_radius=0, height=60,
            border_width=0,
        )
        self.nav_bar.pack(fill="x", side="top", padx=0, pady=(0, 0))
        self.nav_bar.pack_propagate(False)

        self.nav_inner = ctk.CTkFrame(self.nav_bar, fg_color="transparent")
        self.nav_inner.pack(side="left", padx=15, pady=10)

        self._construir_botones_nav()

        # ============ ÁREA DE CONTENIDO ============
        self.contenedor = ctk.CTkFrame(
            self, fg_color=Colores.BG_APP, corner_radius=0,
        )
        self.contenedor.pack(fill="both", expand=True)

    # ----------------------------------------------------------
    def _construir_botones_nav(self):
        """Crea un botón por cada página visible según permisos."""
        for nombre, cls in self.paginas_registradas.items():
            # Verificar permiso
            permiso = getattr(cls, "PERMISO", None)
            if permiso and not tiene_permiso(self.usuario["rol"], permiso):
                continue

            icono = getattr(cls, "ICONO", "")
            etiqueta = getattr(cls, "ETIQUETA", nombre.capitalize())
            texto_boton = f"  {etiqueta}  "
            if icono:
                texto_boton = f"  {icono}  {etiqueta}  "

            btn = ctk.CTkButton(
                self.nav_inner,
                text=texto_boton,
                command=lambda n=nombre: self._cambiar_pagina(n),
                width=150, height=38,
                font=Fuentes.NORMAL_BOLD,
                fg_color="transparent",
                hover_color=Colores.BG_HOVER,
                text_color=Colores.TEXT_PRIMARY,
                corner_radius=Dim.RADIUS_SM,
                border_width=1,
                border_color=Colores.BORDER,
            )
            btn.pack(side="left", padx=4)
            self.botones_nav[nombre] = btn

    # ----------------------------------------------------------
    def _cargar_pagina_inicial(self):
        """Carga la primera página disponible (idealmente 'inicio')."""
        if "inicio" in self.paginas_registradas:
            self._cambiar_pagina("inicio")
        else:
            # Cargar la primera disponible
            for nombre in self.paginas_registradas:
                self._cambiar_pagina(nombre)
                break

    # ----------------------------------------------------------
    def _cambiar_pagina(self, nombre: str):
        """Muestra la página indicada, ocultando la anterior."""
        if nombre not in self.paginas_registradas:
            return
        if self.pagina_actual == nombre:
            return

        # Ocultar página actual
        if self.pagina_actual and self.pagina_actual in self.paginas_instanciadas:
            pagina_vieja = self.paginas_instanciadas[self.pagina_actual]
            pagina_vieja.on_ocultar()
            pagina_vieja.pack_forget()

        # Instanciar si no existe
        if nombre not in self.paginas_instanciadas:
            cls = self.paginas_registradas[nombre]
            pagina = cls(self.contenedor, app=self, usuario=self.usuario)
            self.paginas_instanciadas[nombre] = pagina

        # Mostrar nueva
        pagina = self.paginas_instanciadas[nombre]
        pagina.pack(fill="both", expand=True)
        pagina.on_mostrar()

        # Actualizar estilos de botones
        self._resaltar_boton(nombre)

        self.pagina_actual = nombre

    # ----------------------------------------------------------
    def _resaltar_boton(self, nombre_activo: str):
        for nombre, btn in self.botones_nav.items():
            if nombre == nombre_activo:
                btn.configure(
                    fg_color=Colores.ACCENT,
                    hover_color=Colores.ACCENT_HOVER,
                    text_color=Colores.TEXT_ON_DARK,
                    border_color=Colores.ACCENT,
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=Colores.BG_HOVER,
                    text_color=Colores.TEXT_PRIMARY,
                    border_color=Colores.BORDER,
                )

    # ----------------------------------------------------------
    def _cambiar_tema(self):
        """Cambia entre tema claro y oscuro y reconstruye la UI en sitio."""
        nuevo = "light" if modo_actual() == "dark" else "dark"
        cambiar_modo(nuevo)
        refrescar_colores()
        # Reconstruir en el próximo ciclo para no destruir el botón
        # que está ejecutando este callback.
        self.after(0, self._reconstruir_ui)

    def _reconstruir_ui(self):
        """Recrea todos los widgets con la paleta de colores actual."""
        pagina = self.pagina_actual

        for widget in self.winfo_children():
            widget.destroy()

        self.paginas_instanciadas.clear()
        self.botones_nav.clear()
        self.pagina_actual = None

        self.configure(fg_color=Colores.BG_APP)
        self._construir_layout()

        if pagina and pagina in self.paginas_registradas:
            self._cambiar_pagina(pagina)
        else:
            self._cargar_pagina_inicial()

    # ----------------------------------------------------------
    def _cerrar_sesion(self):
        from tkinter import messagebox
        if not messagebox.askyesno(
            "Cerrar sesión",
            f"¿Desea cerrar la sesión de {self.usuario['nombre_completo']}?",
            parent=self,
        ):
            return
        self.cerrar_sesion_solicitado = True
        self.destroy()

    def _salir_app(self):
        from tkinter import messagebox
        if not messagebox.askyesno(
            "Salir de la aplicación",
            "¿Desea salir completamente de la aplicación?",
            parent=self,
        ):
            return
        self.cerrar_sesion_solicitado = False
        self.destroy()

    