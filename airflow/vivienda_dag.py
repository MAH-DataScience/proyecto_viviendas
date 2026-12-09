"""DAG básico de Airflow: extract >> transform >> load.

Para usarlo, copiar este archivo (y la carpeta `src/`) al directorio de DAGs de Airflow, o definir
la variable de entorno PROYECTO_VIVIENDAS con la ruta de `proyecto_viviendas/`.
No se ejecutó Airflow en el desarrollo del proyecto; el DAG solo se validó sintácticamente.
Las tareas se pasan los datos mediante archivos temporales en `data/` (XCom no es adecuado para DataFrames grandes).
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Airflow no está instalado en el entorno local (no corre nativamente en Windows): estas
# importaciones solo se resuelven dentro de una instalación de Airflow.
from airflow import DAG  # pyright: ignore[reportMissingImports]
from airflow.operators.python import PythonOperator  # pyright: ignore[reportMissingImports]

BASE = Path(os.environ.get("PROYECTO_VIVIENDAS", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(BASE / "src"))

CRUDO_TMP = BASE / "data" / "_crudo_tmp.pkl"
LIMPIO_TMP = BASE / "data" / "_limpio_tmp.pkl"


def tarea_extraer():
    from extract import extract  # pyright: ignore[reportMissingImports]  (se resuelve con sys.path -> src/)
    extract(BASE / "data" / "viviendas_proyecto_ciencia_datos.csv").to_pickle(CRUDO_TMP)


def tarea_transformar():
    import pandas as pd
    from transform import transform  # pyright: ignore[reportMissingImports]  (se resuelve con sys.path -> src/)
    limpio, reporte = transform(pd.read_pickle(CRUDO_TMP))
    limpio.to_pickle(LIMPIO_TMP)
    (BASE / "logs" / "reporte_calidad.json").write_text(json.dumps(reporte, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def tarea_cargar():
    import pandas as pd
    from load import load  # pyright: ignore[reportMissingImports]  (se resuelve con sys.path -> src/)
    load(pd.read_pickle(LIMPIO_TMP), BASE / "data" / "viviendas_limpio.csv", BASE / "database" / "viviendas.db")


with DAG(
    dag_id="vivienda_etl",
    description="ETL de viviendas: CSV -> limpieza -> SQLite",
    start_date=datetime(2026, 1, 1),
    schedule=None,  # ejecución manual; cambiar a "@daily" para automatizar
    catchup=False,
    tags=["viviendas", "etl"],
) as dag:
    extraer = PythonOperator(task_id="extraer", python_callable=tarea_extraer)
    transformar = PythonOperator(task_id="transformar", python_callable=tarea_transformar)
    cargar = PythonOperator(task_id="cargar", python_callable=tarea_cargar)

    extraer >> transformar >> cargar
