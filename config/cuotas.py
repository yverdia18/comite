"""
config/cuotas.py
Define los rangos de cuota según el salario neto.
Cada rango: (limite_inferior, limite_superior, tipo, valor)
  tipo = 'porcentaje' → valor es un decimal (0.01 = 1%)
  tipo = 'fijo'       → valor es el monto en pesos
El último rango puede tener limite_superior = None (sin tope).
"""

RANGOS_CUOTA = [
    # (desde, hasta, tipo, valor)
    (1,       1499.99,   "porcentaje", 0.010),   # 1.0 %
    (1500,    2999.99,   "porcentaje", 0.015),   # 1.5 %
    (3000,    15999.99,  "porcentaje", 0.020),   # 2.0 %
    (16000,   24999.99,  "fijo",       350.0),   # Cuota fija $350
    (25000,   None,      "fijo",       450.0),   # Cuota fija $450
]


def calcular_cuota(salario_neto: float) -> float:
    """
    Calcula la cuota según el salario neto.
    Devuelve el valor SIN redondear (el redondeo se hace en business_logic).
    """
    if salario_neto is None or salario_neto < 1:
        return 0.0

    for desde, hasta, tipo, valor in RANGOS_CUOTA:
        if hasta is None:
            if salario_neto >= desde:
                return salario_neto * valor if tipo == "porcentaje" else valor
        else:
            if desde <= salario_neto <= hasta:
                return salario_neto * valor if tipo == "porcentaje" else valor

    return 0.0