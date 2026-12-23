"""
main.py
Punto de entrada de la aplicación.

Maneja el ciclo de vida de la app:
  - Abre el login.
  - Si login es exitoso, abre la ventana principal.
  - Si la ventana principal se cierra por "cerrar sesión", vuelve al login.
  - Si el usuario cierra la app desde el login, termina.
"""
import sys

from core.database import init_db
from core.auth import crear_usuario, listar_usuarios
from core.roles import ADMIN
from ui.estilos import configurar_tema_inicial

configurar_tema_inicial("dark")

ADMIN_DEFAULT = {
    "username": "admin",
    "nombre_completo": "Administrador del Sistema",
    "password": "ASDasd11",
    "rol": ADMIN,
    "email_corporativo": "",
}


def asegurar_admin():
    usuarios = listar_usuarios()
    if not usuarios:
        print("[*] Primer arranque: creando admin por defecto...")
        ok, msg = crear_usuario(**ADMIN_DEFAULT)
        if ok:
            print(f"[OK] Admin creado: {ADMIN_DEFAULT['username']} "
                  "(cambie la contraseña inicial).")
        else:
            print(f"[!] No se pudo crear admin: {msg}")
        return

    admins = [u for u in usuarios if u["rol"] == ADMIN and u["activo"]]
    if not admins:
        print("[!] ADVERTENCIA: No hay ningún Administrador activo.")
    else:
        print(f"[OK] Sistema listo. {len(usuarios)} usuario(s), {len(admins)} admin(s).")


def main():
    init_db()
    print("[OK] Base de datos inicializada.")
    asegurar_admin()

    from ui.login import VentanaLogin
    from ui.ventana_principal import VentanaPrincipal

    # Bucle de sesiones: login → ventana principal → (cerrar sesión) → login
    while True:
        login = VentanaLogin()
        usuario = login.iniciar()  # Devuelve dict o None

        if not usuario:
            print("[!] Login cancelado. Cerrando aplicación.")
            break

        print(f"[OK] Bienvenido, {usuario['nombre_completo']} ({usuario['rol']})")

        app = VentanaPrincipal(usuario)
        app.mainloop()

        # Al salir de mainloop, verificar si fue por "cerrar sesión"
        if getattr(app, "cerrar_sesion_solicitado", False):
            print("[i] Cerrando sesión. Volviendo al login...")
            continue
        else:
            print("[i] Aplicación cerrada por el usuario.")
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[!] Cerrando por interrupción del usuario.")
        sys.exit(0)