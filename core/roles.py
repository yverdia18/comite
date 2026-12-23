"""
core/roles.py
Definición central de roles, permisos y nombres para mostrar.
"""

# Roles internos (sin tildes, para la BD)
ADMIN = "Administrador"
SECRETARIO_NUCLEO = "Secretario_Nucleo"
COORDINADOR_COTIZACION = "Coordinador_Cotizacion"
COORDINADOR_ACTAS = "Coordinador_Actas"
COORDINADOR_POLITICO = "Coordinador_Politico"
SECRETARIO_COMITE = "Secretario_Comite"

ROLES_VALIDOS = (
    ADMIN,
    SECRETARIO_NUCLEO,
    COORDINADOR_COTIZACION,
    COORDINADOR_ACTAS,
    COORDINADOR_POLITICO,
    SECRETARIO_COMITE,
)

# Nombres con tildes/ñ para mostrar en la UI
ROLES_DISPLAY = {
    ADMIN: "Administrador",
    SECRETARIO_NUCLEO: "Secretario de Núcleo",
    COORDINADOR_COTIZACION: "Coordinador de Cotización",
    COORDINADOR_ACTAS: "Coordinador de Actas",
    COORDINADOR_POLITICO: "Coordinador Político",
    SECRETARIO_COMITE: "Secretario de Comité",
}

# Permisos por rol (los iremos ampliando según crezcan los módulos)
PERMISOS = {
    ADMIN: {
        "gestionar_usuarios": True,
        "gestionar_militantes": True,
        "registrar_pagos": True,
        "exportar": True,
        "importar": True,
        "ver_auditoria": True,
        "generar_reportes": True,
    },
    COORDINADOR_COTIZACION: {
        "gestionar_usuarios": False,
        "gestionar_militantes": True,
        "registrar_pagos": True,
        "exportar": True,
        "importar": True,
        "ver_auditoria": True,
        "generar_reportes": True,
    },
    SECRETARIO_COMITE: {
        "gestionar_usuarios": False,
        "gestionar_militantes": True,
        "registrar_pagos": True,
        "exportar": True,
        "importar": False,
        "ver_auditoria": False,
        "generar_reportes": True,
    },
    SECRETARIO_NUCLEO: {
        "gestionar_usuarios": False,
        "gestionar_militantes": False,
        "registrar_pagos": True,
        "exportar": True,
        "importar": False,
        "ver_auditoria": False,
        "generar_reportes": True,
    },
    COORDINADOR_ACTAS: {
        "gestionar_usuarios": False,
        "gestionar_militantes": False,
        "registrar_pagos": False,
        "exportar": False,
        "importar": False,
        "ver_auditoria": False,
        "generar_reportes": False,
    },
    COORDINADOR_POLITICO: {
        "gestionar_usuarios": False,
        "gestionar_militantes": False,
        "registrar_pagos": False,
        "exportar": False,
        "importar": False,
        "ver_auditoria": False,
        "generar_reportes": False,
    },
}


def tiene_permiso(rol: str, permiso: str) -> bool:
    return PERMISOS.get(rol, {}).get(permiso, False)


def display_rol(rol: str) -> str:
    return ROLES_DISPLAY.get(rol, rol)