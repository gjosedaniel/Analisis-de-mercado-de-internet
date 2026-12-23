"""Controles de calidad. Cualquier incumplimiento detiene el ETL."""

import pandas as pd

CLAVE = ["Año", "Trimestre", "Provincia"]

TABLAS_PROVINCIALES = [
    "accesos_tecnologia",
    "accesos_rango",
    "tipo_conexion",
    "penetracion_hogares",
    "penetracion_poblacion",
    "velocidad_provincia",
]

# Faltantes de la fuente que no se pueden reconstruir: 2014 T1 trae 16 provincias.
FALTANTES_CONOCIDOS = {
    "accesos_rango": {(2014, 1)},
    "penetracion_hogares": {(2014, 1)},
    "penetracion_poblacion": {(2014, 1)},
}

# tabla provincial -> tabla nacional con la que debe coincidir la columna Total
CONCILIACIONES = {
    "accesos_tecnologia": "accesos_tecnologia_total",
    "accesos_rango": "accesos_rango_total",
    "tipo_conexion": "tipo_conexion_total",
}
TOLERANCIA = 0.001  # 0,1 %


class ErrorDeCalidad(ValueError):
    """Los datos no cumplen una regla de calidad."""


def cobertura_provincial(df: pd.DataFrame, excepciones: set = frozenset()) -> list[str]:
    n = df.groupby(["Año", "Trimestre"])["Provincia"].nunique()
    return [
        f"{a} T{t}: {c} provincias, se esperaban 24"
        for (a, t), c in n.items()
        if c != 24 and (a, t) not in excepciones
    ]


def clave_unica(df: pd.DataFrame) -> list[str]:
    n = int(df.duplicated(CLAVE).sum())
    return [f"{n} filas repiten Año-Trimestre-Provincia"] if n else []


def trimestres_continuos(df: pd.DataFrame) -> list[str]:
    i = (df["Año"] * 4 + df["Trimestre"] - 1).drop_duplicates().sort_values()
    faltan = sorted(set(range(i.min(), i.max() + 1)) - set(i))
    return [f"falta {x // 4} T{x % 4 + 1}" for x in faltan]


def concilia_con_total(
    prov: pd.DataFrame, total: pd.DataFrame, excepciones: set = frozenset()
) -> list[str]:
    suma = prov.groupby(["Año", "Trimestre"])["Total"].sum()
    nacional = total.set_index(["Año", "Trimestre"])["Total"]
    # Unión de índices: un trimestre ausente en cualquiera de los lados también es error.
    dif = suma.sub(nacional).div(nacional)
    return [
        f"{a} T{t}: la suma provincial difiere {d:.2%} del total nacional"
        for (a, t), d in dif.items()
        if (a, t) not in excepciones and not abs(d) <= TOLERANCIA
    ]


def validar(tablas: dict[str, pd.DataFrame]) -> None:
    errores = []
    for nombre in TABLAS_PROVINCIALES:
        df = tablas[nombre]
        exc = FALTANTES_CONOCIDOS.get(nombre, set())
        fallas = clave_unica(df) + trimestres_continuos(df) + cobertura_provincial(df, exc)
        if nombre in CONCILIACIONES:
            fallas += concilia_con_total(df, tablas[CONCILIACIONES[nombre]], exc)
        errores += [f"{nombre}: {f}" for f in fallas]
    for nombre, df in tablas.items():
        if "Provincia" in df.columns and df["Provincia"].nunique() != 24:
            errores.append(f"{nombre}: {df['Provincia'].nunique()} provincias distintas")
    if errores:
        raise ErrorDeCalidad("\n".join(errores))
