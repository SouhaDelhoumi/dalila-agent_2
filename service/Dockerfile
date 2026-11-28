FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1
EXPOSE 8010
# 1 worker : l'index sémantique et l'ontologie vivent en mémoire ; pour plusieurs workers,
# lancer l'apprentissage via l'API (qui recharge) et redémarrer en rolling.
CMD ["uvicorn", "dalila.main:app", "--host", "0.0.0.0", "--port", "8010"]
