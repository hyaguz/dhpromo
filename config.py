"""
Configurações do bot — edite este arquivo ou use variáveis de ambiente (.env)
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── Token do bot (obrigatório) ────────────────────────────────────────────────
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN não definido! Configure no arquivo .env")

# ── IDs dos admins (separados por vírgula no .env) ───────────────────────────
_raw_admins = os.getenv("ADMIN_IDS", "")
ADMIN_IDS: list[int] = [int(x.strip()) for x in _raw_admins.split(",") if x.strip()]

# ── Canal padrão onde as promos serão postadas ───────────────────────────────
DEFAULT_CHANNEL: str = os.getenv("DEFAULT_CHANNEL", "@seu_canal_aqui")

# ── Horários automáticos de postagem (HH:MM, fuso local) ─────────────────────
AUTO_POST_TIMES: list[str] = os.getenv(
    "AUTO_POST_TIMES", "09:00,12:00,18:00,21:00"
).split(",")

# ── Intervalo mínimo entre posts agendados (em horas) ────────────────────────
MIN_POST_INTERVAL_H: int = int(os.getenv("MIN_POST_INTERVAL_H", "2"))

# ── Fuso horário ─────────────────────────────────────────────────────────────
TIMEZONE: str = os.getenv("TIMEZONE", "America/Sao_Paulo")

# ── Banco de dados SQLite ─────────────────────────────────────────────────────
DB_PATH: str = os.getenv("DB_PATH", "promos.db")

# ── Nível de log ─────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

# ── Mercado Livre Afiliados ───────────────────────────────────────────────────
ML_APP_ID:        str = os.getenv("ML_APP_ID", "")
ML_CLIENT_SECRET: str = os.getenv("ML_CLIENT_SECRET", "")
ML_PUBLISHER_ID:  str = os.getenv("ML_PUBLISHER_ID", "")

# ── Amazon Associates BR (opcional) ──────────────────────────────────────────
AMAZON_ACCESS_KEY:  str = os.getenv("AMAZON_ACCESS_KEY", "")
AMAZON_SECRET_KEY:  str = os.getenv("AMAZON_SECRET_KEY", "")
AMAZON_PARTNER_TAG: str = os.getenv("AMAZON_PARTNER_TAG", "")

# ── Scraper ───────────────────────────────────────────────────────────────────
MIN_DISCOUNT_PCT: float = float(os.getenv("MIN_DISCOUNT_PCT", "20"))