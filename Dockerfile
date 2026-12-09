FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Solo lo necesario para ejecutar la API
COPY src/app.py src/app.py
COPY models/ models/
COPY data/viviendas_limpio.csv data/viviendas_limpio.csv
EXPOSE 5000
CMD ["python", "src/app.py"]
