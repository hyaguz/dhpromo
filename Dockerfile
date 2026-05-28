FROM python:3.12-slim

WORKDIR /app

# Instala dependências do sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copia e instala dependências Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código
COPY . .

# Volume para persistir o banco SQLite
VOLUME ["/app/data"]
ENV DB_PATH=/app/data/promos.db

# Roda o bot
CMD ["python", "bot.py"]
