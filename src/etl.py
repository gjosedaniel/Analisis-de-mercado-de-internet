"""ETL del mercado de internet en Argentina (fuente: ENACOM).

Lee data/raw/Internet.xlsx, limpia cada hoja, valida el resultado y recién
entonces escribe data/processed/*.csv.

Uso, desde la raíz del repositorio:  python -m src.etl
"""

from pathlib import Path

import pandas as pd

from src.validaciones import validar

RAIZ = Path(__file__).resolve().parent.parent
EXCEL = RAIZ / "data" / "raw" / "Internet.xlsx"
SALIDA = RAIZ / "data" / "processed"

# hoja del Excel -> nombre de la tabla de salida
HOJAS = {
    "Accesos Por Tecnología": "accesos_tecnologia",
    "Totales Accesos Por Tecnología": "accesos_tecnologia_total",
    "Accesos por rangos": "accesos_rango",
    "Totales Accesos por rango": "accesos_rango_total",
    "Dial-BAf": "tipo_conexion",
    "Totales Dial-BAf": "tipo_conexion_total",
    "Penetracion-hogares": "penetracion_hogares",
    "Penetración-poblacion": "penetracion_poblacion",
    "Penetracion-totales": "penetracion_total",
    "Velocidad % por prov": "velocidad_provincia",
    "Totales VMD": "velocidad_total",
    "Velocidad_sin_Rangos": "accesos_velocidad",
    "Acc_vel_loc_sinrangos": "localidad_velocidad",
    "Accesos_tecnologia_localidad": "localidad_tecnologia",
    "Ingresos ": "ingresos",
}

TECNOLOGIAS = ["ADSL", "Cablemodem", "Fibra óptica", "Wireless", "Otros"]

# Las hojas por localidad (y 2024 T2 de Velocidad_sin_Rangos) usan mayúsculas sin tildes.
PROVINCIAS = {
    "BUENOS AIRES": "Buenos Aires",
    "CABA": "Capital Federal",
    "CATAMARCA": "Catamarca",
    "CHACO": "Chaco",
    "CHUBUT": "Chubut",
    "CORDOBA": "Córdoba",
    "CORRIENTES": "Corrientes",
    "ENTRE RIOS": "Entre Ríos",
    "FORMOSA": "Formosa",
    "JUJUY": "Jujuy",
    "LA PAMPA": "La Pampa",
    "LA RIOJA": "La Rioja",
    "MENDOZA": "Mendoza",
    "MISIONES": "Misiones",
    "NEUQUEN": "Neuquén",
    "RIO NEGRO": "Río Negro",
    "SALTA": "Salta",
    "SAN JUAN": "San Juan",
    "SAN LUIS": "San Luis",
    "SANTA CRUZ": "Santa Cruz",
    "SANTA FE": "Santa Fe",
    "SANTIAGO DEL ESTERO": "Santiago Del Estero",
    "TIERRA DEL FUEGO": "Tierra Del Fuego",
    "TUCUMAN": "Tucumán",
}

# En el Excel, 2022 T3 y 2023 T2 de esta hoja son una copia de las filas de 2024 T1.
TRIMESTRES_COPIADOS = [(2022, 3), (2023, 2)]


def limpiar_comun(df: pd.DataFrame) -> pd.DataFrame:
    """Pasos que valen para todas las hojas."""
    df = df.copy()
    if "Año" in df.columns:
        # Las notas al pie ("* Los datos provinciales...") no tienen un año numérico.
        for col in ("Año", "Trimestre"):
            texto = df[col].astype(str).str.replace("*", "", regex=False).str.strip()
            df[col] = pd.to_numeric(texto, errors="coerce")
        df = df.dropna(subset=["Año", "Trimestre"])
        df = df.astype({"Año": int, "Trimestre": int})
    if "Provincia" in df.columns:
        df["Provincia"] = df["Provincia"].replace(PROVINCIAS)
    return df.drop_duplicates().reset_index(drop=True)


def corregir_encabezados_localidad(df: pd.DataFrame) -> pd.DataFrame:
    """En Acc_vel_loc_sinrangos los encabezados no corresponden a los datos."""
    df = df.copy()
    df.columns = ["Provincia", "Partido", "Localidad", "Link Indec", "Velocidad (Mbps)", "Accesos"]
    return df


def corregir_periodo_rangos(df: pd.DataFrame) -> pd.DataFrame:
    """2023 T4 está rotulado como 2024 T4; los totales por provincia lo confirman."""
    df = df.copy()
    hay_2023_t4 = ((df["Año"] == 2023) & (df["Trimestre"] == 4)).any()
    if not hay_2023_t4:
        df.loc[(df["Año"] == 2024) & (df["Trimestre"] == 4), "Año"] = 2023
    return df


def completar_buenos_aires(prov: pd.DataFrame, total: pd.DataFrame) -> pd.DataFrame:
    """Agrega Buenos Aires 2024 T1, ausente en el Excel, como nacional - resto.

    La columna `Imputado` identifica la fila calculada.
    """
    prov = prov.assign(Imputado=False)
    clave = {"Año": 2024, "Trimestre": 1}
    en_trimestre = (prov["Año"] == 2024) & (prov["Trimestre"] == 1)
    if (prov.loc[en_trimestre, "Provincia"] == "Buenos Aires").any():
        return prov  # la fuente ya fue corregida

    columnas = TECNOLOGIAS + ["Total"]
    nacional = total[(total["Año"] == 2024) & (total["Trimestre"] == 1)].iloc[0]
    resto = prov.loc[en_trimestre, columnas].sum()
    fila = {**clave, "Provincia": "Buenos Aires", "Imputado": True}
    fila |= {c: float(nacional[c] - resto[c]) for c in columnas}
    return pd.concat([prov, pd.DataFrame([fila])], ignore_index=True)


def transformar(hojas: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    hojas = dict(hojas)
    hojas["Acc_vel_loc_sinrangos"] = corregir_encabezados_localidad(hojas["Acc_vel_loc_sinrangos"])

    t = {nombre: limpiar_comun(hojas[hoja]) for hoja, nombre in HOJAS.items()}

    t["accesos_tecnologia"] = completar_buenos_aires(
        t["accesos_tecnologia"], t["accesos_tecnologia_total"]
    )

    t["accesos_rango"] = corregir_periodo_rangos(t["accesos_rango"])

    # Banda ancha fija == Total en las dos filas sin dato: dial-up es 0.
    t["tipo_conexion"]["Dial up"] = t["tipo_conexion"]["Dial up"].fillna(
        t["tipo_conexion"]["Total"] - t["tipo_conexion"]["Banda ancha fija"]
    )

    vel = t["accesos_velocidad"]
    copiados = pd.MultiIndex.from_frame(vel[["Año", "Trimestre"]]).isin(TRIMESTRES_COPIADOS)
    t["accesos_velocidad"] = vel[~copiados]

    t["velocidad_total"] = t["velocidad_total"].rename(columns={"Trimestre.1": "Periodo"})
    tec = t["localidad_tecnologia"]["Tecnologia"].str.upper()
    t["localidad_tecnologia"]["Tecnologia"] = tec

    for nombre, df in t.items():
        orden = [c for c in ("Año", "Trimestre", "Provincia") if c in df.columns]
        t[nombre] = df.sort_values(orden, kind="stable").reset_index(drop=True)
    return t


def main() -> None:
    tablas = transformar(pd.read_excel(EXCEL, sheet_name=None))
    validar(tablas)  # si algo falla, no se escribe ningún archivo
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, df in tablas.items():
        df.to_csv(SALIDA / f"{nombre}.csv", index=False, encoding="utf-8")
        print(f"{nombre}.csv: {len(df)} filas")


if __name__ == "__main__":
    main()
