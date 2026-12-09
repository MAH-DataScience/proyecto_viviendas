"""Extracción: lee el CSV original y valida que se pueda abrir."""
import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger("etl.extract")


def extract(ruta_csv):
    """Devuelve el DataFrame crudo. Lanza FileNotFoundError o ValueError si hay problemas."""
    ruta = Path(ruta_csv)
    if not ruta.is_file():
        raise FileNotFoundError(f"No existe el archivo de entrada: {ruta}")
    try:
        df = pd.read_csv(ruta)
    except Exception as e:  # archivo corrupto, codificación errónea, etc.
        raise ValueError(f"No se pudo leer el CSV {ruta}: {e}") from e
    if df.empty:
        raise ValueError("El CSV está vacío")

    log.info("CSV leído: %d filas, %d columnas", *df.shape)
    log.info("Tipos de datos: %s", {c: str(t) for c, t in df.dtypes.items()})
    return df
