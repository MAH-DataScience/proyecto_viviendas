"""Transformación: limpieza, validación e imputación. Devuelve el dataset limpio y un reporte con conteos."""
import logging

import pandas as pd

log = logging.getLogger("etl.transform")

COLUMNAS = ["id_vivienda", "zona", "tipo_propiedad", "habitaciones", "banos", "metros_cuadrados",
            "antiguedad_anios", "parqueos", "estado_propiedad", "precio_dop", "fecha_publicacion"]
NUMERICAS = ["habitaciones", "banos", "metros_cuadrados", "antiguedad_anios", "parqueos", "precio_dop"]
CATEGORICAS = ["zona", "tipo_propiedad", "estado_propiedad"]
TIPOS_VALIDOS = {"Apartamento", "Casa", "Penthouse", "Studio"}
ESTADOS_VALIDOS = {"Excelente", "Bueno", "Regular"}
# Valor mínimo permitido por columna numérica (precio y metros deben ser > 0)
MINIMOS = {"habitaciones": 1, "banos": 1, "metros_cuadrados": 0.01, "antiguedad_anios": 0,
           "parqueos": 0, "precio_dop": 0.01}


def transform(df_crudo):
    faltantes = set(COLUMNAS) - set(df_crudo.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas en el CSV: {sorted(faltantes)}")

    df = df_crudo[COLUMNAS].copy()
    r = {"filas_entrada": len(df)}

    # 1) Texto: quitar espacios sobrantes
    for c in CATEGORICAS:
        df[c] = df[c].astype("string").str.strip()

    # 2) Duplicados exactos: se elimina la repetición y se conserva la primera aparición
    dup = df.duplicated(keep="first")
    r["duplicados_eliminados"] = int(dup.sum())
    r["ids_duplicados_eliminados"] = df.loc[dup, "id_vivienda"].tolist()
    df = df[~dup]
    if df["id_vivienda"].duplicated().any():  # mismo id con datos distintos: no se puede decidir solo
        raise ValueError("Hay id_vivienda repetidos con datos diferentes")

    # 3) Nulos originales (antes de tocar nada)
    r["nulos_originales"] = {c: int(n) for c, n in df.isna().sum().items() if n}

    # 4) Tipos y valores inválidos (texto en columnas numéricas, negativos, ceros, categorías desconocidas)
    invalidos = {}
    for c in NUMERICAS:
        antes = df[c].isna()
        df[c] = pd.to_numeric(df[c], errors="coerce")
        malo = (df[c] < MINIMOS[c]) & ~antes
        malo |= df[c].isna() & ~antes  # no se pudo convertir a número
        if malo.any():
            invalidos[c] = int(malo.sum())
            df.loc[malo, c] = float("nan")
    for c, validos in (("tipo_propiedad", TIPOS_VALIDOS), ("estado_propiedad", ESTADOS_VALIDOS)):
        malo = ~df[c].isin(validos) & df[c].notna()
        if malo.any():
            invalidos[c] = int(malo.sum())
            df.loc[malo, c] = pd.NA
    r["valores_invalidos"] = invalidos  # {} significa que no se encontró ninguno

    # 5) Fechas: las que no se pueden convertir quedan como NaT
    df["fecha_publicacion"] = pd.to_datetime(df["fecha_publicacion"], errors="coerce")
    r["fechas_invalidas"] = int(df["fecha_publicacion"].isna().sum())

    # 6) Imputación. El precio es la variable objetivo: inventarlo contaminaría el modelo,
    #    así que esa fila se elimina. Las demás se imputan con la mediana de su tipo de propiedad.
    sin_precio = df["precio_dop"].isna()
    r["filas_eliminadas_sin_precio"] = int(sin_precio.sum())
    r["ids_sin_precio"] = df.loc[sin_precio, "id_vivienda"].tolist()
    df = df[~sin_precio]

    imputados = []
    for c in ["habitaciones", "banos", "metros_cuadrados", "antiguedad_anios", "parqueos"]:
        nulos = df[c].isna()
        if nulos.any():
            mediana = df.groupby("tipo_propiedad")[c].transform("median")
            if c != "metros_cuadrados":
                mediana = mediana.round()  # conteos enteros
            df.loc[nulos, c] = mediana[nulos]
            for i in df.index[nulos]:
                imputados.append({"id_vivienda": int(df.at[i, "id_vivienda"]), "columna": c,
                                  "valor": float(df.at[i, c]), "tipo": df.at[i, "tipo_propiedad"]})
    r["valores_imputados"] = imputados
    if df[[c for c in COLUMNAS if c != "id_vivienda"]].isna().any().any():
        raise ValueError("Quedaron nulos sin resolver tras la limpieza")

    # 7) Enteros donde corresponde y variable nueva
    for c in ["habitaciones", "banos", "metros_cuadrados", "antiguedad_anios", "parqueos", "precio_dop"]:
        df[c] = df[c].round().astype("int64")
    df["precio_por_m2"] = (df["precio_dop"] / df["metros_cuadrados"]).round(2)
    assert (df["precio_dop"] > 0).all() and (df["metros_cuadrados"] > 0).all()

    # 8) Revisión de rarezas: solo se reportan, no se eliminan (pueden ser casos reales)
    q1, q3 = df["precio_por_m2"].quantile([0.25, 0.75])
    iqr = q3 - q1
    r["atipicos_precio_m2_iqr"] = int(((df["precio_por_m2"] < q1 - 1.5 * iqr) | (df["precio_por_m2"] > q3 + 1.5 * iqr)).sum())
    r["banos_mayor_que_habitaciones"] = int((df["banos"] > df["habitaciones"]).sum())
    r["studios_mayores_150m2"] = int(((df["tipo_propiedad"] == "Studio") & (df["metros_cuadrados"] > 150)).sum())

    df = df.sort_values("id_vivienda").reset_index(drop=True)
    r["filas_salida"] = len(df)
    log.info("Reporte de calidad: %s", r)
    return df, r
