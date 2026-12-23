"""
ui/dialogos/gestionar_usuarios.py
Editor de usuarios y roles. Solo accesible para Administrador.
"""
import customtkinter as ctk
from tkinter import messagebox

from core.auth import (
    listar_usuarios, crear_usuario, actualizar_usuario,
    cambiar_password, desactivar_usuario, obtener_usuario,
)
from core.roles import (
    ROLES_VALIDOS, ROLES_DISPLAY, ADMIN, display_rol,
)
from ui.estilos import Colores, Fuentes, Dim
from ui.widgets import ToolTip
from core.business_logic import listar_nucleos  
from core.roles import SECRETARIO_NUCLEO


class DialogoGestionarUsuarios(ctk.CTkToplevel):
    def __init__(self, master, usuario_actual: dict):
        super().__init__(master)
        self.usuario_actual = usuario_actual

        self.title("Gestión de Usuarios y Roles")
        ancho = min(1020, self.winfo_screenwidth() - 80)
        alto = min(680, self.winfo_screenheight() - 100)
        self.geometry(f"{ancho}x{alto}")
        self.resizable(False, False)
        self.configure(fg_color=Colores.BG_APP)
        self.transient(master)
        self.grab_set()

        self.usuario_seleccionado_id = None  # None = modo creación

        self._centrar(ancho, alto)
        self._construir_ui()
        self._cargar_usuarios()

    # ----------------------------------------------------------
    def _centrar(self, ancho, alto):
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw // 2) - (ancho // 2)
        y = (sh // 2) - (alto // 2)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")

    # ----------------------------------------------------------
    def _construir_ui(self):
        # --- Cabecera ---
        header = ctk.CTkFrame(self, fg_color=Colores.PRIMARY, corner_radius=0, height=60)
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(
            header,
            text="GESTIÓN DE USUARIOS Y ROLES",
            font=Fuentes.SUBTITULO,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="left", padx=20)

        ctk.CTkLabel(
            header,
            text=f"Admin: {self.usuario_actual['nombre_completo']}",
            font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_ON_DARK,
        ).pack(side="right", padx=20)

        # --- Contenedor principal ---
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=15, pady=15)

        # === Columna izquierda: lista de usuarios ===
        frame_lista = ctk.CTkFrame(
            main, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER,
        )
        frame_lista.pack(side="left", fill="both", expand=True, padx=(0, 10))

        ctk.CTkLabel(
            frame_lista,
            text="USUARIOS REGISTRADOS",
            font=Fuentes.ENCABEZADO,
            text_color=Colores.TEXT_PRIMARY,
        ).pack(pady=(15, 5))

        self.scroll_usuarios = ctk.CTkScrollableFrame(
            frame_lista, fg_color=Colores.BG_CARD_ALT, corner_radius=Dim.RADIUS_SM,
        )
        self.scroll_usuarios.pack(fill="both", expand=True, padx=15, pady=(5, 15))

        # === Columna derecha: formulario ===
        frame_form = ctk.CTkFrame(
            main, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
            border_width=1, border_color=Colores.BORDER, width=400,
        )
        frame_form.pack(side="right", fill="y")
        frame_form.pack_propagate(False)

        ctk.CTkButton(
            frame_form,
            text="CERRAR",
            command=self.destroy,
            height=34, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.DANGER,
            hover_color=Colores.DANGER_HOVER,
        ).pack(fill="x", padx=16, pady=(4, 10), side="bottom")

        self.form_scroll = ctk.CTkScrollableFrame(
            frame_form, fg_color="transparent",
            scrollbar_button_color=Colores.BORDER,
            scrollbar_button_hover_color=Colores.ACCENT,
        )
        self.form_scroll.pack(fill="both", expand=True, padx=(4, 0), pady=(4, 0))

        self.lbl_modo = ctk.CTkLabel(
            self.form_scroll,
            text="NUEVO USUARIO",
            font=Fuentes.ENCABEZADO,
            text_color=Colores.SUCCESS,
        )
        self.lbl_modo.pack(pady=(16, 12))

        # Username
        ctk.CTkLabel(self.form_scroll, text="Usuario:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=16)
        self.entry_username = ctk.CTkEntry(
            self.form_scroll, height=34, font=Fuentes.NORMAL,
            placeholder_text="Ej: jperez",
        )
        self.entry_username.pack(fill="x", padx=16, pady=(4, 10))

        # Nombre completo
        ctk.CTkLabel(self.form_scroll, text="Nombre completo:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=16)
        self.entry_nombre = ctk.CTkEntry(
            self.form_scroll, height=34, font=Fuentes.NORMAL,
            placeholder_text="Ej: Juan Pérez González",
        )
        self.entry_nombre.pack(fill="x", padx=16, pady=(4, 10))

        # Email corporativo
        ctk.CTkLabel(self.form_scroll, text="Correo corporativo:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=16)
        self.entry_email = ctk.CTkEntry(
            self.form_scroll, height=34, font=Fuentes.NORMAL,
            placeholder_text="Ej: jperez@empresa.cu",
        )
        self.entry_email.pack(fill="x", padx=16, pady=(4, 10))

        # Rol
        ctk.CTkLabel(self.form_scroll, text="Rol:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=16)
        self.combo_rol = ctk.CTkComboBox(
            self.form_scroll,
            values=[ROLES_DISPLAY[r] for r in ROLES_VALIDOS],
            height=34, font=Fuentes.NORMAL,
            state="readonly",
        )
        self.combo_rol.pack(fill="x", padx=16, pady=(4, 10))
        self.combo_rol.set(ROLES_DISPLAY[ROLES_VALIDOS[1]])

        # Bind: cuando cambia el rol, verificar si mostrar el combo de núcleos
        self.combo_rol.configure(command=self._on_rol_cambiado)

        # --- Combo de núcleos (solo visible si rol = Secretario_Nucleo) ---
        self.frame_nucleo = ctk.CTkFrame(self.form_scroll, fg_color="transparent")

        ctk.CTkLabel(
            self.frame_nucleo,
            text="Núcleo que dirige:",
            font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=16)

        nucleos = listar_nucleos()
        if not nucleos:
            nucleos = ["(Sin núcleos registrados)"]

        self.combo_nucleo = ctk.CTkComboBox(
            self.frame_nucleo,
            values=nucleos,
            height=34, font=Fuentes.NORMAL,
            state="readonly",
        )
        self.combo_nucleo.pack(fill="x", padx=16, pady=(4, 10))
        self.combo_nucleo.set(nucleos[0])

        # Inicialmente oculto (se muestra según el rol)
        # NO lo empaquetamos todavía; se hace en _on_rol_cambiado()


        # Contraseña (solo en modo creación)
        self.frame_pwd = ctk.CTkFrame(self.form_scroll, fg_color="transparent")
        self.frame_pwd.pack(fill="x")

        ctk.CTkLabel(self.frame_pwd, text="Contraseña:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=16)
        self.entry_password = ctk.CTkEntry(
            self.frame_pwd, height=34, font=Fuentes.NORMAL,
            placeholder_text="Mínimo 6 caracteres", show="●",
        )
        self.entry_password.pack(fill="x", padx=16, pady=(4, 10))

        # Estado (solo en modo edición)
        self.frame_estado = ctk.CTkFrame(self.form_scroll, fg_color="transparent")
        self.var_activo = ctk.BooleanVar(value=True)
        self.chk_activo = ctk.CTkCheckBox(
            self.frame_estado,
            text="Usuario activo",
            variable=self.var_activo,
            font=Fuentes.PEQUENA,
            text_color=Colores.TEXT_PRIMARY,
            fg_color=Colores.SUCCESS,
            hover_color=Colores.SUCCESS_HOVER,
        )
        self.chk_activo.pack(anchor="w", padx=16, pady=(0, 10))

        # Botones de acción
        self.btn_guardar = ctk.CTkButton(
            self.form_scroll,
            text="CREAR USUARIO",
            command=self._guardar,
            height=38, font=Fuentes.NORMAL_BOLD,
            fg_color=Colores.SUCCESS,
            hover_color=Colores.SUCCESS_HOVER,
        )
        self.btn_guardar.pack(fill="x", padx=16, pady=(8, 5))

        self.btn_cancelar = ctk.CTkButton(
            self.form_scroll,
            text="LIMPIAR FORMULARIO",
            command=self._reset_formulario,
            height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.MUTED,
            hover_color=Colores.MUTED_HOVER,
        )
        self.btn_cancelar.pack(fill="x", padx=16, pady=(0, 5))

        self.btn_cambiar_pwd = ctk.CTkButton(
            self.form_scroll,
            text="CAMBIAR CONTRASEÑA",
            command=self._cambiar_password,
            height=32, font=Fuentes.PEQUENA_BOLD,
            fg_color=Colores.WARNING,
            hover_color=Colores.WARNING_HOVER,
        )
        # Se empaqueta solo en modo edición

    # ----------------------------------------------------------
    def _cargar_usuarios(self):
        """Recarga la lista de usuarios en el scroll."""
        for w in self.scroll_usuarios.winfo_children():
            w.destroy()

        usuarios = listar_usuarios()
        if not usuarios:
            ctk.CTkLabel(
                self.scroll_usuarios,
                text="No hay usuarios registrados.",
                font=Fuentes.PEQUENA,
                text_color=Colores.TEXT_SECONDARY,
            ).pack(pady=20)
            return

        for u in usuarios:
            self._crear_tarjeta_usuario(u)
    def _on_rol_cambiado(self, rol_display: str):
        """Muestra u oculta el combo de núcleos según el rol seleccionado."""

        # Traducir display a interno
        rol_interno = None
        for k, v in ROLES_DISPLAY.items():
            if v == rol_display:
                rol_interno = k
                break

        if rol_interno == SECRETARIO_NUCLEO:
            # Mostrar combo de núcleos (antes del botón guardar)
            self.frame_nucleo.pack(fill="x", before=self.btn_guardar)
            self._recargar_nucleos()
        else:
            # Ocultar
            self.frame_nucleo.pack_forget()

    def _recargar_nucleos(self):
        """Refresca la lista de núcleos disponibles en el combo."""
        nucleos = listar_nucleos()
        if not nucleos:
            nucleos = ["(Sin núcleos registrados)"]
        self.combo_nucleo.configure(values=nucleos)
        if self.combo_nucleo.get() not in nucleos:
            self.combo_nucleo.set(nucleos[0])

    # ----------------------------------------------------------
    def _crear_tarjeta_usuario(self, u: dict):
        es_activo = u["activo"] == 1
        color_borde = Colores.SUCCESS if es_activo else Colores.MUTED

        card = ctk.CTkFrame(
            self.scroll_usuarios,
            fg_color=Colores.BG_CARD_ALT,
            border_color=color_borde,
            border_width=1,
            corner_radius=Dim.RADIUS_SM,
        )
        card.pack(fill="x", pady=4, padx=2)

        # Línea 1: nombre + rol
        linea1 = ctk.CTkFrame(card, fg_color="transparent")
        linea1.pack(fill="x", padx=10, pady=(8, 2))

        ctk.CTkLabel(
            linea1,
            text=u['nombre_completo'],
            font=Fuentes.PEQUENA_BOLD,
            text_color=Colores.TEXT_PRIMARY,
            anchor="w",
        ).pack(side="left")

        ctk.CTkLabel(
            linea1,
            text=f"  [{display_rol(u['rol'])}]",
            font=Fuentes.MINI,
            text_color=Colores.ACCENT,
        ).pack(side="left")

        # Línea 2: username + email
        linea2 = ctk.CTkFrame(card, fg_color="transparent")
        linea2.pack(fill="x", padx=10, pady=(0, 4))

        ctk.CTkLabel(
            linea2,
            text=f"Usuario: {u['username']}",
            font=Fuentes.MINI,
            text_color=Colores.TEXT_SECONDARY,
        ).pack(side="left")

        if u.get("nucleo_dirige"):
            ctk.CTkLabel(
                linea2,
                text=f"   Núcleo: {u['nucleo_dirige']}",
                font=Fuentes.MINI,
                text_color=Colores.TEXT_SECONDARY,
            ).pack(side="left")
            
        if u.get("email_corporativo"):
            ctk.CTkLabel(
                linea2,
                text=f"   Correo: {u['email_corporativo']}",
                font=Fuentes.MINI,
                text_color=Colores.TEXT_SECONDARY,
            ).pack(side="left")

        # Línea 3: botones de acción
        linea3 = ctk.CTkFrame(card, fg_color="transparent")
        linea3.pack(fill="x", padx=10, pady=(0, 8))

        estado_texto = "Activo" if es_activo else "Inactivo"
        ctk.CTkLabel(
            linea3,
            text=estado_texto,
            font=Fuentes.MINI,
            text_color=Colores.SUCCESS if es_activo else Colores.DANGER,
        ).pack(side="left")

        ctk.CTkButton(
            linea3,
            text="Editar",
            width=80, height=26, font=Fuentes.MINI,
            fg_color=Colores.ACCENT,
            hover_color=Colores.ACCENT_HOVER,
            command=lambda uid=u["id"]: self._editar_usuario(uid),
        ).pack(side="right", padx=2)

        if es_activo and u["username"] != self.usuario_actual["username"]:
            ctk.CTkButton(
                linea3,
                text="Desactivar",
                width=90, height=26, font=Fuentes.MINI,
                fg_color=Colores.DANGER,
                hover_color=Colores.DANGER_HOVER,
                command=lambda uid=u["id"], n=u["nombre_completo"]: self._desactivar(uid, n),
            ).pack(side="right", padx=2)

    # ----------------------------------------------------------
    def _editar_usuario(self, user_id: int):
        u = obtener_usuario(user_id)
        if not u:
            messagebox.showerror("Error", "Usuario no encontrado.", parent=self)
            return

        if u["rol"] == SECRETARIO_NUCLEO:
            self._recargar_nucleos()
            nucleo_actual = u.get("nucleo_dirige") or ""
            if nucleo_actual and nucleo_actual in self.combo_nucleo.cget("values"):
                self.combo_nucleo.set(nucleo_actual)
            self.frame_nucleo.pack(fill="x", before=self.btn_guardar)
        else:
            self.frame_nucleo.pack_forget()
            
        self.usuario_seleccionado_id = user_id
        self.lbl_modo.configure(text="EDITAR USUARIO", text_color=Colores.ACCENT)
        self.btn_guardar.configure(
            text="GUARDAR CAMBIOS",
            fg_color=Colores.ACCENT,
            hover_color=Colores.ACCENT_HOVER,
        )

        # Rellenar campos
        self.entry_username.delete(0, "end")
        self.entry_username.insert(0, u["username"])
        self.entry_username.configure(state="disabled")

        self.entry_nombre.delete(0, "end")
        self.entry_nombre.insert(0, u["nombre_completo"])

        self.entry_email.delete(0, "end")
        self.entry_email.insert(0, u.get("email_corporativo") or "")

        self.combo_rol.set(display_rol(u["rol"]))

        # Ocultar password, mostrar estado y botón cambiar contraseña
        self.frame_pwd.pack_forget()
        self.frame_estado.pack(fill="x", before=self.btn_guardar)
        self.var_activo.set(u["activo"] == 1)
        self.btn_cambiar_pwd.pack(fill="x", padx=16, pady=(0, 5), before=self.btn_cancelar)

    # ----------------------------------------------------------
    def _reset_formulario(self):
        self.usuario_seleccionado_id = None
        self.lbl_modo.configure(text="NUEVO USUARIO", text_color=Colores.SUCCESS)
        self.btn_guardar.configure(
            text="CREAR USUARIO",
            fg_color=Colores.SUCCESS,
            hover_color=Colores.SUCCESS_HOVER,
        )

        self.entry_username.configure(state="normal")
        self.entry_username.delete(0, "end")
        self.entry_nombre.delete(0, "end")
        self.entry_email.delete(0, "end")
        self.entry_password.delete(0, "end")
        self.combo_rol.set(ROLES_DISPLAY[ROLES_VALIDOS[1]])

        # Mostrar password, ocultar estado y botón cambiar contraseña
        self.frame_estado.pack_forget()
        self.btn_cambiar_pwd.pack_forget()
        self.frame_pwd.pack(fill="x", before=self.btn_guardar)

        self.frame_nucleo.pack_forget()
    # ----------------------------------------------------------
    def _guardar(self):

        username = self.entry_username.get().strip()
        nombre = self.entry_nombre.get().strip()
        email = self.entry_email.get().strip()
        rol_display = self.combo_rol.get()

        # Traducir rol de display a interno
        rol = None
        for k, v in ROLES_DISPLAY.items():
            if v == rol_display:
                rol = k
                break

        if not username or not nombre or not rol:
            messagebox.showwarning("Campos incompletos",
                                "Usuario, nombre y rol son obligatorios.", parent=self)
            return

        # Núcleo (solo si es Secretario_Nucleo)
        nucleo_dirige = ""
        if rol == SECRETARIO_NUCLEO:
            nucleo_dirige = self.combo_nucleo.get()
            if not nucleo_dirige or nucleo_dirige == "(Sin núcleos registrados)":
                messagebox.showwarning(
                    "Falta el núcleo",
                    "Un Secretario de Núcleo debe tener un núcleo asignado.\n\n"
                    "Si no hay núcleos disponibles, créelos primero desde Militantes.",
                    parent=self,
                )
                return

        if self.usuario_seleccionado_id is None:
            # --- CREACIÓN ---
            password = self.entry_password.get()
            if len(password) < 6:
                messagebox.showwarning("Contraseña débil",
                                    "La contraseña debe tener al menos 6 caracteres.", parent=self)
                return

            ok, msg = crear_usuario(username, nombre, password, rol, email, nucleo_dirige)
            if ok:
                messagebox.showinfo("Éxito", msg, parent=self)
                self._reset_formulario()
                self._cargar_usuarios()
            else:
                messagebox.showerror("Error", msg, parent=self)
        else:
            # --- EDICIÓN ---
            activo = 1 if self.var_activo.get() else 0
            ok, msg = actualizar_usuario(
                self.usuario_seleccionado_id, nombre, rol, email, activo, nucleo_dirige
            )
            if ok:
                messagebox.showinfo("Éxito", msg, parent=self)
                self._reset_formulario()
                self._cargar_usuarios()
            else:
                messagebox.showerror("Error", msg, parent=self)
                
    # ----------------------------------------------------------
    def _cambiar_password(self):
        if self.usuario_seleccionado_id is None:
            return

        dialogo = _DialogoCambiarPassword(self, self.usuario_seleccionado_id)
        self.wait_window(dialogo)
        if dialogo.cambiada:
            messagebox.showinfo("Éxito", "Contraseña actualizada.", parent=self)

    # ----------------------------------------------------------
    def _desactivar(self, user_id: int, nombre: str):
        if not messagebox.askyesno(
            "Confirmar",
            f"¿Desactivar al usuario '{nombre}'?\n\n"
            "El usuario no podrá iniciar sesión pero sus datos se conservan.",
            parent=self,
        ):
            return
        ok, msg = desactivar_usuario(user_id)
        if ok:
            self._cargar_usuarios()
        else:
            messagebox.showerror("Error", msg, parent=self)


# ============================================================
# Diálogo auxiliar para cambiar contraseña
# ============================================================

class _DialogoCambiarPassword(ctk.CTkToplevel):
    def __init__(self, master, user_id: int):
        super().__init__(master)
        self.user_id = user_id
        self.cambiada = False

        self.title("Cambiar Contraseña")
        self.geometry("400x300")
        self.resizable(False, False)
        self.configure(fg_color=Colores.BG_APP)
        self.transient(master)
        self.grab_set()

        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - 200
        y = (self.winfo_screenheight() // 2) - 150
        self.geometry(f"+{x}+{y}")

        frame = ctk.CTkFrame(self, fg_color=Colores.BG_CARD, corner_radius=Dim.RADIUS,
                             border_width=1, border_color=Colores.BORDER)
        frame.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(frame, text="NUEVA CONTRASEÑA",
                     font=Fuentes.ENCABEZADO,
                     text_color=Colores.TEXT_PRIMARY).pack(pady=(20, 15))

        ctk.CTkLabel(frame, text="Contraseña:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=30)
        self.entry_pwd = ctk.CTkEntry(frame, height=36, show="●",
                                      placeholder_text="Mínimo 6 caracteres")
        self.entry_pwd.pack(fill="x", padx=30, pady=(4, 12))

        ctk.CTkLabel(frame, text="Confirmar contraseña:", font=Fuentes.PEQUENA_BOLD,
                     text_color=Colores.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=30)
        self.entry_pwd2 = ctk.CTkEntry(frame, height=36, show="●",
                                       placeholder_text="Repita la contraseña")
        self.entry_pwd2.pack(fill="x", padx=30, pady=(4, 20))

        btns = ctk.CTkFrame(frame, fg_color="transparent")
        btns.pack(pady=5)

        ctk.CTkButton(btns, text="Guardar", command=self._guardar,
                      width=140, height=36, font=Fuentes.PEQUENA_BOLD,
                      fg_color=Colores.SUCCESS,
                      hover_color=Colores.SUCCESS_HOVER).pack(side="left", padx=5)
        ctk.CTkButton(btns, text="Cancelar", command=self.destroy,
                      width=140, height=36, font=Fuentes.PEQUENA_BOLD,
                      fg_color=Colores.DANGER,
                      hover_color=Colores.DANGER_HOVER).pack(side="left", padx=5)

        self.entry_pwd.focus_set()

    def _guardar(self):
        p1 = self.entry_pwd.get()
        p2 = self.entry_pwd2.get()

        if len(p1) < 6:
            messagebox.showwarning("Débil", "Mínimo 6 caracteres.", parent=self)
            return
        if p1 != p2:
            messagebox.showwarning("No coinciden",
                                   "Las contraseñas no coinciden.", parent=self)
            return

        ok, msg = cambiar_password(self.user_id, p1)
        if ok:
            self.cambiada = True
            self.destroy()
        else:
            messagebox.showerror("Error", msg, parent=self)