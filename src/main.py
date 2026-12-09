"""Ejecuta el flujo ETL completo: extract -> transform -> load.  Uso: python src/main.py"""
import json
import logging
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "src"))

from extract import extract  # noqa: E402
from load import load  # noqa: E402
from transform import transform  # noqa: E402

CSV_ORIGINAL = BASE / "data" / "viviendas_proyecto_ciencia_datos.csv"
CSV_LIMPIO = BASE / "data" / "viviendas_limpio.csv"
DB = BASE / "database" / "viviendas.db"
REPORTE = BASE / "logs" / "reporte_calidad.json"


def configurar_logs():
    (BASE / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                        handlers=[logging.FileHandler(BASE / "logs" / "etl.log", encoding="utf-8"),
                                  logging.StreamHandler()])


def main():
    configurar_logs()
    log = logging.getLogger("etl.main")
    try:
        log.info("=== Inicio del ETL ===")
        crudo = extract(CSV_ORIGINAL)
        limpio, reporte = transform(crudo)
        load(limpio, CSV_LIMPIO, DB)
        REPORTE.write_text(json.dumps(reporte, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        log.info("=== ETL terminado: %d filas de entrada -> %d filas limpias ===", reporte["filas_entrada"], reporte["filas_salida"])
    except Exception:
        log.exception("El ETL falló")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
