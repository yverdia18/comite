"""
core/auth.py
Autenticación y gestión de usuarios con sqlite3 puro + bcrypt.
"""
from datetime import datetime
from typing import Optional
import bcrypt

from core.database import fetch_one, fetch_all, execute, get_connection
from core.utils import ahora_str, a_json
from core.roles import ROLES_VALIDOS, SECRETARIO_NUCLEO, ADMIN 

# ============================================================
# HASH
# ============================================================

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _validar_password(password: str) -> Optional[str]:
    """Devuelve un mensaje de error si la contraseña no cumple la política."""
    if not password or len(password) < 6:
        return "La contraseña debe tener al menos 6 caracteres."
    return None


# ============================================================
# LOGIN
# ============================================================

def autenticar(username: str, password: str, ip_cliente: str = None):
    """
    Verifica credenciales.
    Devuelve (usuario_dict | None, mensaje).
    """
    row = fetch_one("SELECT * FROM usuarios WHERE username = ?", (username,))

    if not row:
        return None, "Usuario o contraseña incorrectos."

    if not row["activo"]:
        return None, "Este usuario está desactivado."

    if not verificar_password(password, row["password_hash"]):
        _registrar_auditoria(
            None, username, "LOGIN_FALLIDO",
            datos_nuevos={"username": username}, ip_cliente=ip_cliente
        )
        return None, "Usuario o contraseña incorrectos."

    # Actualizar último login
    execute(
        "UPDATE usuarios SET ultimo_login = ? WHERE id = ?",
        (ahora_str(), row["id"])
    )

    usuario = dict(row)
    _registrar_auditoria(usuario["id"], usuario["username"], "LOGIN", ip_cliente=ip_cliente)
    # No conservar el hash en la sesión de la aplicación
    usuario.pop("password_hash", None)
    return usuario, "OK"


# ============================================================
# CRUD USUARIOS
# ============================================================


def crear_usuario(username: str, nombre_completo: str, password: str,
                  rol: str = SECRETARIO_NUCLEO, email_corporativo: str = "",
                  nucleo_dirige: str = ""):
    username = (username or "").strip()
    nombre_completo = (nombre_completo or "").strip()

    if rol not in ROLES_VALIDOS:
        return False, f"Rol inválido: {rol}"
    if not username or not nombre_completo:
        return False, "Usuario y nombre completo son obligatorios."

    error_pwd = _validar_password(password)
    if error_pwd:
        return False, error_pwd

    existe = fetch_one("SELECT id FROM usuarios WHERE username = ?", (username,))
    if existe:
        return False, "Ya existe un usuario con ese nombre."

    # Validación: si es Secretario_Nucleo, debe tener núcleo
    if rol == SECRETARIO_NUCLEO and not nucleo_dirige:
        return False, "Un Secretario de Núcleo debe tener un núcleo asignado."

    try:
        execute(
            """INSERT INTO usuarios
               (username, nombre_completo, password_hash, rol, activo,
                email_corporativo, nucleo_dirige)
               VALUES (?, ?, ?, ?, 1, ?, ?)""",
            (username, nombre_completo, hash_password(password), rol,
             email_corporativo, nucleo_dirige)
        )
        return True, "Usuario creado."
    except Exception as e:
        return False, f"Error: {e}"

def listar_usuarios() -> list[dict]:
    rows = fetch_all("SELECT * FROM usuarios ORDER BY username")
    return [dict(r) for r in rows]


def obtener_usuario(user_id: int) -> Optional[dict]:
    row = fetch_one("SELECT * FROM usuarios WHERE id = ?", (user_id,))
    return dict(row) if row else None


def cambiar_password(usuario_id: int, nueva_password: str):
    error_pwd = _validar_password(nueva_password)
    if error_pwd:
        return False, error_pwd

    try:
        execute(
            "UPDATE usuarios SET password_hash = ? WHERE id = ?",
            (hash_password(nueva_password), usuario_id)
        )
        return True, "Contraseña actualizada."
    except Exception as e:
        return False, f"Error: {e}"


def _hay_otro_admin_activo(usuario_id: int) -> bool:
    """Indica si existe otro Administrador activo distinto del indicado."""
    row = fetch_one(
        "SELECT COUNT(*) AS n FROM usuarios WHERE rol = ? AND activo = 1 AND id != ?",
        (ADMIN, usuario_id),
    )
    return bool(row and row["n"] > 0)


def actualizar_usuario(usuario_id: int, nombre_completo: str, rol: str,
                       email_corporativo: str = "", activo: int = 1,
                       nucleo_dirige: str = ""):
    if rol not in ROLES_VALIDOS:
        return False, "Rol inválido."

    if rol == SECRETARIO_NUCLEO and not nucleo_dirige:
        return False, "Un Secretario de Núcleo debe tener un núcleo asignado."

    objetivo = obtener_usuario(usuario_id)
    if not objetivo:
        return False, "Usuario no encontrado."

    # Proteger al último administrador activo del sistema
    if (objetivo["rol"] == ADMIN and objetivo["activo"] == 1
            and (rol != ADMIN or not activo)
            and not _hay_otro_admin_activo(usuario_id)):
        return False, ("No se puede desactivar o cambiar el rol del último "
                       "administrador activo.")

    try:
        execute(
            """UPDATE usuarios
               SET nombre_completo = ?, rol = ?, email_corporativo = ?,
                   activo = ?, nucleo_dirige = ?
               WHERE id = ?""",
            (nombre_completo, rol, email_corporativo, activo,
             nucleo_dirige if rol == SECRETARIO_NUCLEO else None,
             usuario_id)
        )
        return True, "Usuario actualizado."
    except Exception as e:
        return False, f"Error: {e}"

def desactivar_usuario(usuario_id: int):
    objetivo = obtener_usuario(usuario_id)
    if not objetivo:
        return False, "Usuario no encontrado."

    if (objetivo["rol"] == ADMIN and objetivo["activo"] == 1
            and not _hay_otro_admin_activo(usuario_id)):
        return False, "No se puede desactivar al último administrador activo."

    try:
        execute("UPDATE usuarios SET activo = 0 WHERE id = ?", (usuario_id,))
        return True, "Usuario desactivado."
    except Exception as e:
        return False, f"Error: {e}"


# ============================================================
# AUDITORÍA INTERNA
# ============================================================

def _registrar_auditoria(usuario_id, username, accion, tabla=None,
                         registro_id=None, registro_uuid=None,
                         datos_anteriores=None, datos_nuevos=None,
                         ip_cliente=None):
    try:
        execute(
            """INSERT INTO auditoria
               (usuario_id, username, accion, tabla_afectada, registro_id,
                registro_uuid, datos_anteriores, datos_nuevos, ip_cliente)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (usuario_id, username, accion, tabla, registro_id, registro_uuid,
             a_json(datos_anteriores), a_json(datos_nuevos), ip_cliente)
        )
    except Exception:
        pass  # La auditoría no debe romper la app