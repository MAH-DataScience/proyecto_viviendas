"""Carga: guarda el CSV limpio y la tabla SQLite, y demuestra la lectura con una consulta SQL."""
import logging
import sqlite3
from pathlib import Path

import pandas as pd

log = logging.getLogger("etl.load")

TABLA = "viviendas_limpias"
CONSULTA_DEMO = f"SELECT zona, COUNT(*) AS viviendas, ROUND(AVG(precio_dop)) AS precio_promedio FROM {TABLA} GROUP BY zona ORDER BY precio_promedio DESC"


def load(df, ruta_csv, ruta_db):
    ruta_csv, ruta_db = Path(ruta_csv), Path(ruta_db)
    ruta_csv.parent.mkdir(parents=True, exist_ok=True)
    ruta_db.parent.mkdir(parents=True, exist_ok=True)

    salida = df.copy()
    salida["fecha_publicacion"] = salida["fecha_publicacion"].dt.strftime("%Y-%m-%d")  # SQLite guarda fechas como texto ISO
    salida.to_csv(ruta_csv, index=False)
    log.info("CSV limpio guardado en %s (%d filas)", ruta_csv, len(salida))

    try:
        with sqlite3.connect(ruta_db) as con:
            salida.to_sql(TABLA, con, if_exists="replace", index=False)  # replace: el ETL se puede repetir sin duplicar
            en_tabla = con.execute(f"SELECT COUNT(*) FROM {TABLA}").fetchone()[0]
            demo = pd.read_sql_query(CONSULTA_DEMO, con)
    except sqlite3.Error as e:
        raise RuntimeError(f"Error al escribir en SQLite: {e}") from e

    if en_tabla != len(salida):
        raise RuntimeError(f"La tabla tiene {en_tabla} filas y se esperaban {len(salida)}")
    log.info("SQLite OK: %d filas en la tabla '%s'. Consulta de verificación:\n%s", en_tabla, TABLA, demo.to_string(index=False))
    return en_tabla
