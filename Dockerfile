FROM python:3.12-slim

WORKDIR /app

# Usuario sin privilegios para correr la aplicación
RUN useradd --create-home appuser

# Copiamos las dependencias e instalamos desde el lockfile (requirements.lock.txt):
# fija también las dependencias transitivas, no solo las directas, así el
# build es reproducible aunque una librería de una librería saque versión
# nueva entre un build y otro (Factor II - Dependencies).
COPY --chown=appuser:appuser requirements.txt requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt

# Copiamos el código del microservicio
COPY --chown=appuser:appuser . .

# Exponemos el puerto de FastAPI
EXPOSE 8000

# A partir de acá se corre como usuario no root
USER appuser

# Comando para arrancar el orquestador
CMD ["uvicorn", "orchestrator_service.main:app", "--host", "0.0.0.0", "--port", "8000"]
