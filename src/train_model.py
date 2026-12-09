"""Entrena Regresión Lineal y Random Forest, compara MAE/RMSE/R2 y guarda el mejor en models/modelo_viviendas.pkl.
Uso: python src/train_model.py
"""
import json
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE = Path(__file__).resolve().parents[1]
CSV_LIMPIO = BASE / "data" / "viviendas_limpio.csv"
MODELO = BASE / "models" / "modelo_viviendas.pkl"

NUMERICAS = ["habitaciones", "banos", "metros_cuadrados", "antiguedad_anios", "parqueos"]
CATEGORICAS = ["zona", "tipo_propiedad", "estado_propiedad"]
OBJETIVO = "precio_dop"
# Nota: precio_por_m2 NO es predictora: se calcula con el precio, usarla sería fuga de información.
SEMILLA = 42


def construir(modelo):
    """Pipeline = preprocesamiento + modelo. Al guardar todo junto, la API aplica las mismas transformaciones."""
    pre = ColumnTransformer([
        ("num", Pipeline([("imputar", SimpleImputer(strategy="median")), ("escalar", StandardScaler())]), NUMERICAS),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAS),
    ])
    return Pipeline([("prep", pre), ("modelo", modelo)])


def main():
    df = pd.read_csv(CSV_LIMPIO)
    X, y = df[NUMERICAS + CATEGORICAS], df[OBJETIVO]
    # Primero se divide; el preprocesamiento se ajusta solo con entrenamiento (dentro del Pipeline)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=SEMILLA)

    modelos = {
        "Regresión Lineal": construir(LinearRegression()),
        "Random Forest": construir(RandomForestRegressor(n_estimators=300, random_state=SEMILLA)),
    }
    filas, predicciones = [], {}
    for nombre, pipe in modelos.items():
        pipe.fit(X_tr, y_tr)
        pred = pipe.predict(X_te)
        predicciones[nombre] = pred
        cv_r2 = cross_val_score(construir(pipe.named_steps["modelo"]), X_tr, y_tr, cv=5, scoring="r2").mean()
        filas.append({"modelo": nombre,
                      "MAE": mean_absolute_error(y_te, pred),
                      "RMSE": float(np.sqrt(mean_squared_error(y_te, pred))),
                      "R2": r2_score(y_te, pred),
                      "R2_validacion_cruzada_5": cv_r2})
    tabla = pd.DataFrame(filas)
    print(tabla.round(3).to_string(index=False))

    mejor = tabla.sort_values("RMSE").iloc[0]["modelo"]  # criterio: menor RMSE (penaliza errores grandes)
    print("Modelo seleccionado:", mejor)

    MODELO.parent.mkdir(exist_ok=True)
    joblib.dump(modelos[mejor], MODELO)
    tabla.to_csv(BASE / "models" / "metricas.csv", index=False)

    # Metadatos que usa la API para validar la entrada
    meta = {"modelo": mejor, "variables_numericas": NUMERICAS, "variables_categoricas": CATEGORICAS,
            "valores_categoricos": {c: sorted(df[c].unique().tolist()) for c in CATEGORICAS},
            "filas_entrenamiento": len(X_tr), "filas_prueba": len(X_te), "semilla": SEMILLA,
            "metricas": tabla.set_index("modelo").to_dict("index")}
    (BASE / "models" / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    # Gráficos de apoyo para el informe
    viz = BASE / "visualizations"
    viz.mkdir(exist_ok=True)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    for a, (nombre, pred) in zip(ax, predicciones.items()):
        a.scatter(y_te / 1e6, pred / 1e6, alpha=0.7)
        lim = [0, max(y_te.max(), pred.max()) / 1e6 * 1.05]
        a.plot(lim, lim, "r--", label="Predicción perfecta")
        a.set(title=nombre, xlabel="Precio real (millones DOP)")
        a.legend()
    ax[0].set_ylabel("Precio predicho (millones DOP)")
    fig.suptitle("Precio real vs. predicho en el conjunto de prueba")
    fig.tight_layout()
    fig.savefig(viz / "07_real_vs_predicho.png", dpi=150)
    plt.close(fig)

    rf = modelos["Random Forest"]
    nombres = rf.named_steps["prep"].get_feature_names_out()
    imp = pd.Series(rf.named_steps["modelo"].feature_importances_, index=nombres).sort_values().tail(10)
    fig, a = plt.subplots(figsize=(7, 4.5))
    imp.plot.barh(ax=a, color="#2a6f97")
    a.set(title="Random Forest: 10 variables más importantes", xlabel="Importancia")
    fig.tight_layout()
    fig.savefig(viz / "08_importancia_variables.png", dpi=150)
    plt.close(fig)
    imp.sort_values(ascending=False).to_csv(BASE / "models" / "importancia_rf.csv", header=["importancia"])

    # Comprobación: el archivo guardado se puede cargar y predice igual
    cargado = joblib.load(MODELO)
    assert np.allclose(cargado.predict(X_te), modelos[mejor].predict(X_te))
    print("Modelo guardado y recargado correctamente:", MODELO)


if __name__ == "__main__":
    main()
