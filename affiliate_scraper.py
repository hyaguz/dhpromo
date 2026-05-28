"""
affiliate_scraper.py — monitora grupos de promo do Telegram e injeta links de afiliado ML
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import Optional

from telethon import TelegramClient
from telethon.sessions import StringSession

from config import (
    ML_PUBLISHER_ID,
    AMAZON_ACCESS_KEY,
    AMAZON_SECRET_KEY,
    AMAZON_PARTNER_TAG,
    MIN_DISCOUNT_PCT,
)
from database import Database

logger = logging.getLogger(__name__)

import os
TELEGRAM_API_ID   = int(os.getenv("TELEGRAM_API_ID", "0"))
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")
TELEGRAM_PHONE    = os.getenv("TELEGRAM_PHONE", "")
TELEGRAM_SESSION  = os.getenv("TELEGRAM_SESSION", "")  # StringSession salva após 1º login

# IDs dos grupos monitorados
SOURCE_GROUPS = [
    -1001124239751,
    -1002409481087,
    -1001581806733,
    -1002063152651,
    -1001987091586,
    -1002813128283,
    -1003040988767,
    -1002247642516,
    -1001825680721,
]

# Quantas mensagens recentes buscar por grupo a cada rodada
MESSAGES_PER_GROUP = 30


@dataclass
class RawPromo:
    title:        str
    description:  str
    price_fmt:    str
    original_fmt: str
    discount_pct: float
    link:         str
    image_url:    str
    coupon:       str
    source:       str
    extra:        dict = field(default_factory=dict)


# ── Regex para capturar URLs nas mensagens ────────────────────────────────────
URL_RE = re.compile(r'https?://[^\s\)\]\>\"]+')

# Domínios de lojas conhecidas
STORE_DOMAINS = [
    "mercadolivre.com", "mercadolibre.com", "ml.com", "shopee.com.br",
    "amazon.com.br", "amzn.to", "aliexpress.com", "americanas.com.br",
    "submarino.com.br", "magazineluiza.com.br", "magalu.com.br",
    "casasbahia.com.br", "extra.com.br", "pontofrio.com.br",
    "kabum.com.br", "terabyteshop.com.br", "fastshop.com.br",
]

# Regex para extrair preços do texto
PRICE_RE = re.compile(r'R\$\s*[\d.,]+')


def _is_store_link(url: str) -> bool:
    return any(domain in url for domain in STORE_DOMAINS)


def _is_ml_link(url: str) -> bool:
    return any(d in url for d in ["mercadolivre.com", "mercadolibre.com", "ml.com", "produto.mercadolivre"])


def _inject_ml_affiliate(url: str, publisher_id: str) -> str:
    """Injeta parâmetros de afiliado ML no link."""
    if not publisher_id or not _is_ml_link(url):
        return url
    # Remove parâmetros matt_ existentes para não duplicar
    url = re.sub(r'[&?]matt_[^&]+', '', url)
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}matt_tool={publisher_id}&matt_word=&matt_source=bot"


def _extract_prices(text: str) -> tuple[float, float]:
    """Tenta extrair preço atual e original do texto. Retorna (price, original)."""
    prices = []
    for m in PRICE_RE.finditer(text):
        raw = m.group().replace("R$", "").replace(".", "").replace(",", ".").strip()
        try:
            prices.append(float(raw))
        except ValueError:
            pass
    prices = sorted(set(prices))
    if len(prices) >= 2:
        return prices[0], prices[-1]   # menor = atual, maior = original
    if len(prices) == 1:
        return prices[0], 0.0
    return 0.0, 0.0


def _brl(value: float) -> str:
    if value <= 0:
        return ""
    s = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def _calc_discount(price: float, original: float) -> float:
    if original > price > 0:
        return ((original - price) / original) * 100
    return 0.0


def _parse_message(text: str, group_name: str) -> Optional[RawPromo]:
    """Transforma uma mensagem de grupo em RawPromo."""
    if not text:
        return None

    urls = URL_RE.findall(text)
    store_urls = [u for u in urls if _is_store_link(u)]
    if not store_urls:
        return None

    link = store_urls[0]

    # Injeta afiliado ML se for link ML
    if _is_ml_link(link) and ML_PUBLISHER_ID:
        link = _inject_ml_affiliate(link, ML_PUBLISHER_ID)

    price, original = _extract_prices(text)
    discount = _calc_discount(price, original)

    # Título = primeira linha não vazia
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    title = lines[0][:200] if lines else "Promoção"

    # Descrição = demais linhas sem URLs
    desc_lines = [l for l in lines[1:] if not URL_RE.search(l)]
    description = " ".join(desc_lines[:3]) if desc_lines else f"Promoção de {group_name}"

    return RawPromo(
        title        = title,
        description  = description,
        price_fmt    = _brl(price),
        original_fmt = _brl(original),
        discount_pct = discount,
        link         = link,
        image_url    = "",
        coupon       = "",
        source       = group_name,
    )


# ══════════════════════════════════════════════════════════════════════════════
# SCRAPER PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class TelegramGroupScraper:
    name = "telegram_groups"

    async def fetch(self, db: Database, min_discount: float) -> dict:
        stats = {
            "found": 0, "saved": 0,
            "skipped_discount": 0, "skipped_duplicate": 0, "errors": 0,
        }

        if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
            logger.error("[TG] TELEGRAM_API_ID ou TELEGRAM_API_HASH não configurados no .env!")
            return stats

        session = StringSession(TELEGRAM_SESSION) if TELEGRAM_SESSION else StringSession()

        async with TelegramClient(session, TELEGRAM_API_ID, TELEGRAM_API_HASH) as client:

            # Salva sessão para não pedir código toda vez
            if not TELEGRAM_SESSION:
                session_str = client.session.save()
                logger.info("[TG] Salve esta string no .env como TELEGRAM_SESSION=%s", session_str)

            for group_id in SOURCE_GROUPS:
                try:
                    entity = await client.get_entity(group_id)
                    group_name = getattr(entity, "title", str(group_id))
                    logger.info("[TG] Lendo grupo: %s", group_name)

                    async for message in client.iter_messages(entity, limit=MESSAGES_PER_GROUP):
                        text = message.text or ""
                        promo = _parse_message(text, group_name)
                        if not promo:
                            continue

                        stats["found"] += 1

                        # Filtra desconto mínimo só se conseguiu extrair preços
                        if promo.discount_pct > 0 and promo.discount_pct < min_discount:
                            stats["skipped_discount"] += 1
                            continue

                        if db.link_exists(promo.link):
                            stats["skipped_duplicate"] += 1
                            continue

                        desc_parts = [promo.description]
                        if promo.original_fmt:
                            desc_parts.append(f"De {promo.original_fmt} por {promo.price_fmt}")
                        if promo.image_url:
                            desc_parts.append(f"[img]{promo.image_url}")

                        db.add_promotion(
                            title       = promo.title,
                            description = "\n".join(desc_parts),
                            price       = promo.price_fmt,
                            link        = promo.link,
                        )
                        stats["saved"] += 1
                        logger.debug("[TG] ✅ Salvo: %s", promo.title[:60])

                except Exception as e:
                    stats["errors"] += 1
                    logger.error("[TG] Erro no grupo %s: %s", group_id, e)

        logger.info(
            "Scraper TG concluído — encontradas: %d | salvas: %d | "
            "desconto insuf.: %d | duplicatas: %d | erros: %d",
            stats["found"], stats["saved"],
            stats["skipped_discount"], stats["skipped_duplicate"], stats["errors"],
        )
        return stats


# ══════════════════════════════════════════════════════════════════════════════
# MANAGER (interface usada pelo scheduler)
# ══════════════════════════════════════════════════════════════════════════════

class AffiliateScraperManager:
    def __init__(self, db: Database, min_discount: float = MIN_DISCOUNT_PCT):
        self.db           = db
        self.min_discount = min_discount
        self.scraper      = TelegramGroupScraper()

    async def run(self) -> dict:
        return await self.scraper.fetch(self.db, self.min_discount)


def run_scraper(db: Database, min_discount: float = MIN_DISCOUNT_PCT) -> dict:
    manager = AffiliateScraperManager(db, min_discount=min_discount)
    return asyncio.run(manager.run())


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )
    from dotenv import load_dotenv
    load_dotenv()
    db = Database()
    db.init_db()
    print("\n🔍 Iniciando scraper de grupos do Telegram...\n")
    stats = run_scraper(db)
    print(f"\n📊 Resultado:")
    print(f"   Encontradas     : {stats['found']}")
    print(f"   Salvas          : {stats['saved']}")
    print(f"   Desconto insuf. : {stats['skipped_discount']}")
    print(f"   Duplicatas      : {stats['skipped_duplicate']}")
    if stats["errors"]:
        print(f"   ⚠️  Erros       : {stats['errors']}")
    print()