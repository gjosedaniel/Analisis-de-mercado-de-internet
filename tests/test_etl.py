import pandas as pd
import pytest

from src.etl import EXCEL, TECNOLOGIAS, transformar
from src.validaciones import ErrorDeCalidad, validar


@pytest.fixture(scope="module")
def tablas():
    return transformar(pd.read_excel(EXCEL, sheet_name=None))


def test_datos_procesados_cumplen_las_reglas(tablas):
    validar(tablas)


def test_buenos_aires_2024_t1_coincide_con_otras_hojas(tablas):
    """El residuo se contrasta con dos hojas que no intervienen en el cálculo."""

    def total(nombre):
        d = tablas[nombre]
        return d[(d["Año"] == 2024) & (d["Trimestre"] == 1) & (d["Provincia"] == "Buenos Aires")][
            "Total"
        ].item()

    assert total("accesos_tecnologia") == total("accesos_rango") == total("tipo_conexion")
    imputadas = tablas["accesos_tecnologia"].query("Imputado")
    assert len(imputadas) == 1
    assert imputadas[TECNOLOGIAS].sum(axis=1).item() == imputadas["Total"].item()


def test_encabezados_de_localidad(tablas):
    df = tablas["localidad_velocidad"]
    assert df["Provincia"].nunique() == 24
    assert df["Accesos"].sum() == tablas["accesos_tecnologia_total"]["Total"].iloc[-1]


@pytest.mark.parametrize(
    "romper, mensaje",
    [
        (lambda d: d[~((d["Año"] == 2024) & (d["Provincia"] == "Chaco"))], "23 provincias"),
        (lambda d: pd.concat([d, d.tail(1)]), "repiten"),
        (lambda d: d[d["Año"] != 2020], "falta 2020 T1"),
        (lambda d: d.assign(Total=d["Total"] * 1.01), "difiere"),
        (lambda d: d.replace({"Provincia": {"Chaco": "CHACO"}}).pipe(
            lambda x: pd.concat([x, d[d["Provincia"] == "Chaco"]])), "25 provincias"),
    ],
)
def test_validar_detecta_datos_rotos(tablas, romper, mensaje):
    rotas = {**tablas, "accesos_tecnologia": romper(tablas["accesos_tecnologia"])}
    with pytest.raises(ErrorDeCalidad, match=mensaje):
        validar(rotas)
