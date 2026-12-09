# Sistema inteligente de análisis y predicción de precios de viviendas

Proyecto final de **Programación IV, Ciencia de los Datos**.
Estudiante: Mauricio Aguasanta · Docente: Dirson José Bretón Pérez

## Descripción

Sistema de Ciencia de Datos que procesa un CSV de 281 viviendas de Santo Domingo, lo limpia con un ETL automatizado, lo guarda en SQLite, lo analiza con visualizaciones, entrena modelos de regresión para estimar el precio y ofrece las predicciones mediante una API REST (Flask) preparada para Docker.

Flujo: `CSV → ETL → SQLite → visualizaciones → Machine Learning → API Flask → Docker`

## Objetivos

- Automatizar un ETL (extract / transform / load) con logs y manejo de errores.
- Tratar duplicados, nulos y valores inválidos, y registrar cada decisión.
- Guardar el dataset limpio en SQLite y leerlo con una consulta SQL.
- Crear 6+ visualizaciones interpretadas (Matplotlib, Seaborn, Plotly).
- Entrenar Regresión Lineal y Random Forest y compararlos con MAE, RMSE y R².
- Exponer `/health`, `/predict` y `/summary` y ejecutarlos en Docker.

## Tecnologías

Python 3.12 · pandas · scikit-learn · joblib · SQLite · Matplotlib · Seaborn · Plotly · Flask · pytest · Docker / Docker Compose · Apache Airflow (solo el DAG, sin ejecutar).

## Requisitos previos

- Python 3.12 (o similar) y pip.
- Para el análisis exploratorio: dependencias de `requirements-dev.txt`. La exportación PNG de Plotly (kaleido) necesita Google Chrome instalado.
- Para Docker: Docker Desktop (opcional si solo se corre con Python).

## Estructura

```
proyecto_viviendas/
├── data/            viviendas_proyecto_ciencia_datos.csv (original) · viviendas_limpio.csv
├── src/             extract.py · transform.py · load.py · main.py · train_model.py · app.py
├── notebooks/       analisis_viviendas.ipynb
├── models/          modelo_viviendas.pkl · metadata.json · metricas.csv · importancia_rf.csv
├── visualizations/  gráficos exportados (01 a 09; el 06 incluye HTML interactivo)
├── logs/            etl.log · reporte_calidad.json
├── airflow/         vivienda_dag.py
├── tests/           test_proyecto.py
├── database/        viviendas.db
├── docs/            Informe_Tecnico_Proyecto_Viviendas.pdf · Presentacion_Proyecto_Viviendas.pptx
├── requirements.txt · requirements-dev.txt · Dockerfile · docker-compose.yml · .dockerignore
└── README.md
```

## Instalación

Desde la carpeta `proyecto_viviendas/`:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

(Solo para correr la API basta `requirements.txt`.) En Linux/macOS se activa con `source .venv/bin/activate`.

## Ejecución paso a paso

Todos los comandos se ejecutan desde `proyecto_viviendas/`. Las rutas son relativas al proyecto, no hace falta configurar variables de entorno.

### 1. ETL

```powershell
python src/main.py
```

Genera `data/viviendas_limpio.csv`, `database/viviendas.db` (tabla `viviendas_limpias`), `logs/etl.log` y `logs/reporte_calidad.json`. Resultado esperado: 281 filas de entrada → 279 limpias (1 duplicado y 1 fila sin precio eliminados; 2 valores imputados). Para ver los datos en SQLite:

```powershell
python -c "import sqlite3; con=sqlite3.connect('database/viviendas.db'); print(con.execute('SELECT * FROM viviendas_limpias LIMIT 5').fetchall())"
```

### 2. Análisis exploratorio

Abrir `notebooks/analisis_viviendas.ipynb` en Jupyter / VS Code y ejecutar todas las celdas (kernel con `requirements-dev.txt`). Los gráficos se guardan en `visualizations/`. Sin interfaz:

```powershell
cd notebooks
python -c "import nbformat; from nbclient import NotebookClient; nb=nbformat.read('analisis_viviendas.ipynb',4); NotebookClient(nb,timeout=300,resources={'metadata':{'path':'.'}}).execute(); nbformat.write(nb,'analisis_viviendas.ipynb')"
cd ..
```

### 3. Entrenamiento del modelo

```powershell
python src/train_model.py
```

Imprime la tabla comparativa, guarda `models/modelo_viviendas.pkl` (Pipeline completo: preprocesamiento + modelo) y los metadatos que usa la API. Resultados obtenidos en la prueba (56 viviendas):

| Modelo | MAE | RMSE | R² |
|---|---|---|---|
| Regresión Lineal | 1.807.782 | 2.369.018 | 0,914 |
| Random Forest (seleccionado) | 1.596.460 | 2.097.785 | 0,933 |

### 4. API Flask

```powershell
python src/app.py
```

Queda en `http://localhost:5000` (cambiar el puerto con la variable `PORT`).

**GET /health**

```powershell
curl.exe http://localhost:5000/health
```
```json
{"modelo": "Random Forest", "status": "ok"}
```

**POST /predict** — campos obligatorios: `zona`, `tipo_propiedad`, `habitaciones`, `banos`, `metros_cuadrados`, `antiguedad_anios`, `parqueos`, `estado_propiedad`.

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:5000/predict -ContentType "application/json" -Body '{"zona":"Piantini","tipo_propiedad":"Apartamento","habitaciones":3,"banos":2,"metros_cuadrados":120,"antiguedad_anios":5,"parqueos":1,"estado_propiedad":"Bueno"}'
```
```json
{"moneda": "DOP", "precio_estimado": 14169331}
```

Datos incorrectos (HTTP 400):

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:5000/predict -ContentType "application/json" -Body '{"zona":"Marte","metros_cuadrados":-1}'
```
```json
{"error": "Datos inválidos", "detalles": ["Falta el campo 'habitaciones'", "...", "'metros_cuadrados' debe ser mayor o igual a 1", "'zona' no es válido; opciones: [...]"]}
```

**GET /summary**

```powershell
curl.exe http://localhost:5000/summary
```

Devuelve `cantidad_viviendas` (279), `precio_promedio`, `precio_mediano`, `precio_minimo`, `precio_maximo`, `metros_cuadrados_promedio`, `precio_por_m2_promedio` y conteos / precios promedio por zona y tipo.

### 5. Pruebas automatizadas

```powershell
python -m pytest tests -q
```

6 pruebas (ETL, coincidencia CSV–SQLite y los tres endpoints). Requieren haber ejecutado antes los pasos 1 y 3.

### 6. Docker

```powershell
docker build -t api-viviendas .
docker run -p 5000:5000 api-viviendas
```

Luego probar `curl.exe http://localhost:5000/health`.

### 7. Docker Compose

```powershell
docker compose up --build
```

Detener con `docker compose down`.

> **Verificado:** la imagen se construyó y se ejecutó con Docker Desktop (motor 29.10.1) en Windows 11. El contenedor queda en estado `healthy` y `/health`, `/predict` (incluido el error 400 con datos inválidos) y `/summary` responden igual que al ejecutar la API con Python. En Windows, Docker Desktop requiere WSL 2 y la virtualización activada.

### Airflow (opcional)

`airflow/vivienda_dag.py` define el DAG `vivienda_etl` (`extraer >> transformar >> cargar`). Para usarlo, instalar Apache Airflow, copiar el archivo a su carpeta `dags/` y definir `PROYECTO_VIVIENDAS` con la ruta de esta carpeta. No se ejecutó Airflow; solo se validó la sintaxis.

## Solución de errores frecuentes

| Problema | Solución |
|---|---|
| `FileNotFoundError` en el ETL | Ejecutar desde cualquier carpeta con `python src/main.py`, pero verificar que exista `data/viviendas_proyecto_ciencia_datos.csv`. |
| `FileNotFoundError: modelo_viviendas.pkl` al iniciar la API | Ejecutar antes `python src/main.py` y `python src/train_model.py`. |
| Advertencia o error al cargar el `.pkl` | La versión de scikit-learn no coincide: instalar `requirements.txt` o reentrenar con `python src/train_model.py`. |
| `pip` no funciona o está bloqueado | Usar `python -m pip install ...`. |
| Puerto 5000 ocupado | `$env:PORT=5001; python src/app.py` y usar el puerto 5001. |
| Plotly no exporta el PNG | Instalar Google Chrome (lo requiere kaleido); el HTML interactivo se genera igual. |
| `docker` no se reconoce | Instalar Docker Desktop y reiniciar la terminal. |
| Windows bloquea un archivo (política de control de aplicaciones) | Reintentar; si persiste, usar otro entorno virtual o pedir al administrador que lo permita. |
