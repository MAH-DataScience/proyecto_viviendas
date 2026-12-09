"""Pruebas automatizadas.  Ejecutar desde proyecto_viviendas/:  python -m pytest tests -q
(requieren haber ejecutado antes src/main.py y src/train_model.py)"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "src"))

from transform import transform  # noqa: E402

VIVIENDA = {"zona": "Piantini", "tipo_propiedad": "Apartamento", "habitaciones": 3, "banos": 2,
            "metros_cuadrados": 120, "antiguedad_anios": 5, "parqueos": 1, "estado_propiedad": "Bueno"}


def crudo_minimo():
    return pd.DataFrame([
        [1, "Gazcue", "Casa", 2, 1, 100, 10, 1, "Bueno", 5_000_000, "2025-01-01"],
        [1, "Gazcue", "Casa", 2, 1, 100, 10, 1, "Bueno", 5_000_000, "2025-01-01"],   # duplicado
        [2, "Gazcue", "Casa", None, 1, 120, 10, 1, "Bueno", 6_000_000, "2025-02-01"],  # habitaciones nula
        [3, "Gazcue", "Casa", 3, 1, 140, 10, 1, "Bueno", None, "2025-03-01"],          # precio nulo
        [4, "Gazcue", "Casa", 3, 1, -5, 10, 1, "Bueno", 7_000_000, "2025-04-01"],      # metros inválidos
    ], columns=["id_vivienda", "zona", "tipo_propiedad", "habitaciones", "banos", "metros_cuadrados",
                "antiguedad_anios", "parqueos", "estado_propiedad", "precio_dop", "fecha_publicacion"])


def test_transform_limpia_y_reporta():
    df, r = transform(crudo_minimo())
    assert r["duplicados_eliminados"] == 1
    assert r["filas_eliminadas_sin_precio"] == 1
    assert r["valores_invalidos"] == {"metros_cuadrados": 1}
    assert len(df) == 3 and not df.isna().any().any()
    assert (df["precio_dop"] > 0).all() and (df["metros_cuadrados"] > 0).all()
    assert df.loc[0, "precio_por_m2"] == 50_000


def test_csv_limpio_y_sqlite_coinciden():
    csv = pd.read_csv(BASE / "data" / "viviendas_limpio.csv")
    with sqlite3.connect(BASE / "database" / "viviendas.db") as con:
        n = con.execute("SELECT COUNT(*) FROM viviendas_limpias").fetchone()[0]
    assert n == len(csv) == 279
    assert not csv.isna().any().any() and not csv["id_vivienda"].duplicated().any()


@pytest.fixture
def cliente():
    from app import app
    return app.test_client()


def test_health(cliente):
    r = cliente.get("/health")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_predict_ok(cliente):
    r = cliente.post("/predict", json=VIVIENDA)
    assert r.status_code == 200 and r.get_json()["precio_estimado"] > 0


def test_predict_campos_faltantes_y_valores_malos(cliente):
    r = cliente.post("/predict", json={"zona": "Piantini"})
    assert r.status_code == 400 and any("Falta" in e for e in r.get_json()["detalles"])
    malo = dict(VIVIENDA, metros_cuadrados=-3, zona="Marte")
    r = cliente.post("/predict", json=malo)
    assert r.status_code == 400 and len(r.get_json()["detalles"]) == 2
    assert cliente.post("/predict", data="no es json").status_code == 400


def test_summary(cliente):
    d = cliente.get("/summary").get_json()
    assert d["cantidad_viviendas"] == 279 and d["precio_minimo"] < d["precio_promedio"] < d["precio_maximo"]
