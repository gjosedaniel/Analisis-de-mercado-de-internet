# Análisis del mercado de internet en Argentina

ETL validado y análisis exploratorio de los accesos a internet fijo en Argentina entre 2014 T1 y 2024 T2, con datos del ENACOM.

![Accesos por tecnología](docs/tecnologias.png)

## Resultados principales (2024 T2)

- **11,56 millones de accesos**, con un crecimiento interanual de 2,7%, contra 11,1% en 2022 T2.
- **Fibra sumó 706 mil accesos en un año y cablemódem perdió 130 mil.** Hoy tienen el 36,1% y el 50,8%.
- **Hay dos brechas distintas:** en el norte falta cobertura (Formosa, 39,7 accesos cada 100 hogares) y en parte del sur falta velocidad (Chubut y Tierra del Fuego, 22 Mbps contra 139 de media).

El detalle está en [`notebooks/eda.ipynb`](notebooks/eda.ipynb).

## Cómo ejecutarlo

Requiere Python 3.11.

```bash
git clone https://github.com/gjosedaniel/Analisis-de-mercado-de-internet.git
cd Analisis-de-mercado-de-internet
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

python -m src.etl               # genera data/processed/*.csv
pytest                          # valida los datos y las reglas
jupyter nbconvert --to notebook --execute --inplace notebooks/eda.ipynb
```

## Estructura

```
data/raw/Internet.xlsx     Fuente original, sin modificar
data/processed/*.csv       Salida del ETL
src/etl.py                 Limpieza y transformación
src/validaciones.py        Reglas de calidad que detienen el proceso
tests/                     Tests del ETL y de las reglas
notebooks/eda.ipynb        Análisis y conclusiones
dashboard/                 Informe de Power BI
```

## Calidad de datos

El ETL solo escribe los CSV si se cumplen estas reglas:

- 24 provincias por trimestre, sin trimestres salteados.
- Clave Año-Trimestre-Provincia sin repetidos.
- La suma provincial coincide con el total nacional (tolerancia de 0,1%).

**Problemas encontrados en el Excel y su tratamiento**

| Hoja | Problema | Tratamiento |
|---|---|---|
| `Accesos Por Tecnología` | Falta Buenos Aires en 2024 T1 | Se calcula como nacional menos resto y se marca en `Imputado`. Coincide con otras dos hojas |
| `Accesos por rangos` | 2023 T4 está rotulado como 2024 T4 | Se corrige el año. Los totales coinciden en las 24 provincias |
| `Dial-BAf` | 984 filas duplicadas | Se eliminan |
| `Acc_vel_loc_sinrangos` | Encabezados que no corresponden a los datos | Se renombran |
| `Velocidad_sin_Rangos` | 2022 T3 y 2023 T2 son copias de 2024 T1 | Se excluyen |
| Hojas por localidad | Provincias en mayúsculas y sin tildes | Se normalizan |

**Límites que no se pueden corregir**

- En 2014 T1, penetración y accesos por rango traen solo 16 provincias.
- El dato de dial-up se repite idéntico desde 2023 T3 y parece arrastrado.
- Santa Cruz crece 71,7% interanual. Casi todo el salto ocurre en 2023 T4 y no tiene explicación en la fuente.

## Dashboard

`dashboard/Dashboard_P2.pbix` todavía usa los datos anteriores, hasta 2024 T1, y sus consultas apuntan a rutas locales. Está pendiente conectarlo a `data/processed`.

## Fuente

[ENACOM](https://www.enacom.gob.ar/), Ente Nacional de Comunicaciones.
