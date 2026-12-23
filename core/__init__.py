# core/__init__.py
"""
Paquete core: lógica de negocio, acceso a datos, autenticación.
"""

from core.database import init_db, get_connection, fetch_one, fetch_all, execute
from core.auth import autenticar, crear_usuario, listar_usuarios

__all__ = [
    "init_db",
    "get_connection",
    "fetch_one",
    "fetch_all",
    "execute",
    "autenticar",
    "crear_usuario",
    "listar_usuarios",
]