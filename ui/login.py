"""
ui/login.py
Ventana de autenticación.
"""
import customtkinter as ctk
from tkinter import messagebox
import socket

from ui.estilos import Colores, Fuentes, Dim
from core.auth import autenticar


class VentanaLogin(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Iniciar Sesión - PCC")
        self.configure(fg_color=Colores.BG_APP)
        self.usuario_autenticado = None

        # Pantalla completa SIN bloquear atajos (el login SÍ se puede cerrar)
        self.attributes("-fullscreen", True)
        # Bloquear F11 y Escape para que no salga de fullscreen
        self.bind("<F11>", lambda e: "break")
        self.bind("<Escape>", lambda e: "break")

        self._construir_ui()

    # ----------------------------------------------------------
    def _centrar_ventana(self, ancho, alto):
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw // 2) - (ancho // 2)
        y = (sh // 2) - (alto // 2)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")

    # ----------------------------------------------------------
    def _construir_ui(self):
        # Fondo general (ocupa toda la pantalla)
        self.configure(fg_color=Colores.BG_APP)

        # Contenedor central: usamos `place` con relx/rely para centrar
        contenedor_central = ctk.CTkFrame(
            self,
            fg_color=Colores.BG_CARD,
            corner_radius=12,
            width=460,
            height=560,
            border_width=1,
            border_color=Colores.BORDER,
        )
        contenedor_central.place(relx=0.5, rely=0.5, anchor="center")
        contenedor_central.pack_propagate(False)

        # --- Cabecera ---
        header = ctk.CTkFrame(
            contenedor_central,
            fg_color=Colores.PRIMARY,
            corner_radius=0,
            height=130,
        )
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header, text="PCC",
            font=Fuentes.LOGO,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(pady=(14, 0))

        ctk.CTkLabel(
            header, text="SISTEMA CONTABLE",
            font=Fuentes.TITULO,
            text_color=Colores.TEXT_ON_DARK,
        ).pack()

        ctk.CTkLabel(
            header, text="Comité PCC - OBE Provincial Camagüey",
            font=Fuentes.MINI, text_color=Colores.TEXT_ON_DARK,
        ).pack(pady=(0, 12))

        # --- Formulario ---
        frame_form = ctk.CTkFrame(contenedor_central, fg_color="transparent")
        frame_form.pack(fill="both", expand=True, padx=40, pady=25)

        ctk.CTkLabel(
            frame_form, text="Iniciar Sesión",
            font=Fuentes.SUBTITULO, text_color=Colores.TEXT_PRIMARY,
        ).pack(pady=(10, 20))

        # Usuario
        ctk.CTkLabel(
            frame_form, text="Usuario:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")

        self.entry_usuario = ctk.CTkEntry(
            frame_form, placeholder_text="Ingrese su usuario",
            height=42, font=Fuentes.NORMAL, corner_radius=Dim.RADIUS_SM,
        )
        self.entry_usuario.pack(fill="x", pady=(4, 15))

        # Contraseña
        ctk.CTkLabel(
            frame_form, text="Contraseña:",
            font=Fuentes.PEQUENA_BOLD, text_color=Colores.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x")

        self.entry_password = ctk.CTkEntry(
            frame_form, placeholder_text="Ingrese su contraseña",
            show="●", height=42, font=Fuentes.NORMAL, corner_radius=Dim.RADIUS_SM,
        )
        self.entry_password.pack(fill="x", pady=(4, 8))

        # Mostrar contraseña
        self.mostrar_pwd_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            frame_form, text="Mostrar contraseña",
            variable=self.mostrar_pwd_var,
            command=self._toggle_password,
            font=Fuentes.PEQUENA, text_color=Colores.TEXT_SECONDARY,
            fg_color=Colores.ACCENT, hover_color=Colores.ACCENT_HOVER,
        ).pack(anchor="w", pady=(0, 20))

        # Botón
        self.btn_login = ctk.CTkButton(
            frame_form, text="INGRESAR",
            command=self._intentar_login,
            height=46, font=Fuentes.NORMAL_BOLD,
            fg_color=Colores.SUCCESS, hover_color=Colores.SUCCESS_HOVER,
            corner_radius=Dim.RADIUS_SM,
        )
        self.btn_login.pack(fill="x")

        # Mensaje de error
        self.lbl_mensaje = ctk.CTkLabel(
            frame_form, text="", font=Fuentes.PEQUENA,
            text_color=Colores.DANGER,
        )
        self.lbl_mensaje.pack(pady=(12, 0))

        # Pie de página
        ctk.CTkLabel(
            contenedor_central,
            text="Versión 1.0.0  |  © 2026 Comité PCC",
            font=Fuentes.MINI, text_color=Colores.TEXT_SECONDARY,
        ).pack(side="bottom", pady=10)

        # Binds
        self.entry_usuario.bind("<Return>", lambda e: self.entry_password.focus_set())
        self.entry_password.bind("<Return>", lambda e: self._intentar_login())

        self.entry_usuario.focus_set()

    # ----------------------------------------------------------
    def _toggle_password(self):
        self.entry_password.configure(show="" if self.mostrar_pwd_var.get() else "●")

    # ----------------------------------------------------------
    def _intentar_login(self):
        username = self.entry_usuario.get().strip()
        password = self.entry_password.get()

        if not username or not password:
            self.lbl_mensaje.configure(text="Complete todos los campos.")
            return

        # IP local del cliente (para auditoría)
        try:
            ip_cliente = socket.gethostbyname(socket.gethostname())
        except Exception:
            ip_cliente = "desconocida"

        usuario, mensaje = autenticar(username, password, ip_cliente)

        if not usuario:
            self.lbl_mensaje.configure(text=mensaje)
            self.entry_password.delete(0, "end")
            self.entry_password.focus_set()
            return

        self.usuario_autenticado = usuario
        self.destroy()

    # ----------------------------------------------------------
    def iniciar(self):
        """Arranca el loop y devuelve el usuario autenticado (o None)."""
        self.mainloop()
        return self.usuario_autenticado