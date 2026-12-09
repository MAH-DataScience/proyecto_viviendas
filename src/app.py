"""API REST con Flask: /health, /predict y /summary.  Uso: python src/app.py  (puerto 5000 o variable PORT)"""
import json
import os
from pathlib import Path

import joblib
import pandas as pd
from flask import Flask, jsonify, request

BASE = Path(__file__).resolve().parents[1]
MODELO = BASE / "models" / "modelo_viviendas.pkl"
META = BASE / "models" / "metadata.json"
DATOS = BASE / "data" / "viviendas_limpio.csv"

app = Flask(__name__)
modelo = joblib.load(MODELO)  # Pipeline completo: preprocesamiento + modelo
meta = json.loads(META.read_text(encoding="utf-8"))
datos = pd.read_csv(DATOS)

NUMERICAS = meta["variables_numericas"]
CATEGORICAS = meta["variables_categoricas"]
# Mínimo aceptado por campo numérico
MINIMOS = {"habitaciones": 1, "banos": 1, "metros_cuadrados": 1, "antiguedad_anios": 0, "parqueos": 0}


def validar(entrada):
    """Devuelve (fila, errores). Acepta las categorías sin importar mayúsculas."""
    if not isinstance(entrada, dict):
        return None, ["El cuerpo debe ser un objeto JSON con las características de la vivienda"]
    errores, fila = [], {}
    for campo in NUMERICAS + CATEGORICAS:
        if campo not in entrada:
            errores.append(f"Falta el campo '{campo}'")
    for campo in NUMERICAS:
        if campo in entrada:
            v = entrada[campo]
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                errores.append(f"'{campo}' debe ser un número")
            elif v < MINIMOS[campo]:
                errores.append(f"'{campo}' debe ser mayor o igual a {MINIMOS[campo]}")
            else:
                fila[campo] = v
    for campo in CATEGORICAS:
        if campo in entrada:
            validos = {x.lower(): x for x in meta["valores_categoricos"][campo]}
            v = entrada[campo]
            if not isinstance(v, str) or v.strip().lower() not in validos:
                errores.append(f"'{campo}' no es válido; opciones: {sorted(validos.values())}")
            else:
                fila[campo] = validos[v.strip().lower()]
    return fila, errores


@app.get("/health")
def health():
    return jsonify(status="ok", modelo=meta["modelo"])


@app.post("/predict")
def predict():
    entrada = request.get_json(silent=True)  # None si el JSON es inválido
    if entrada is None:
        return jsonify(error="Se esperaba un JSON válido (Content-Type: application/json)"), 400
    fila, errores = validar(entrada)
    if errores:
        return jsonify(error="Datos inválidos", detalles=errores), 400
    precio = float(modelo.predict(pd.DataFrame([fila])[NUMERICAS + CATEGORICAS])[0])
    return jsonify(precio_estimado=round(precio), moneda="DOP")


@app.get("/summary")
def summary():
    p = datos["precio_dop"]
    return jsonify(
        cantidad_viviendas=len(datos),
        precio_promedio=round(p.mean()),
        precio_mediano=round(p.median()),
        precio_minimo=int(p.min()),
        precio_maximo=int(p.max()),
        metros_cuadrados_promedio=round(datos["metros_cuadrados"].mean(), 1),
        precio_por_m2_promedio=round(datos["precio_por_m2"].mean()),
        viviendas_por_zona=datos["zona"].value_counts().to_dict(),
        viviendas_por_tipo=datos["tipo_propiedad"].value_counts().to_dict(),
        precio_promedio_por_zona=datos.groupby("zona")["precio_dop"].mean().round().astype(int).to_dict(),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
