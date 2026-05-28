"""
Agendador automático de postagens
Roda em background e posta promoções nos horários configurados
"""

import logging
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from telegram import Bot
from telegram.error import TelegramError

from config import AUTO_POST_TIMES, TIMEZONE, DEFAULT_CHANNEL
from database import Database
from messages import build_promo_card
from affiliate_scraper import AffiliateScraperManager

# Intervalo entre execuções do scraper de afiliados (horas)
SCRAPER_INTERVAL_HOURS = 1  # Era 6 — reduzido para buscar mais rápido

# Intervalo mínimo entre posts automáticos (minutos)
POST_INTERVAL_MINUTES = 10  # Era 1 hora — agora posta a cada 10 min se houver promo

logger = logging.getLogger(__name__)


class PromoScheduler:
    def __init__(self, bot: Bot, db: Database):
        self.bot = bot
        self.db = db
        self._task: asyncio.Task | None = None
        self._tz = ZoneInfo(TIMEZONE)
        # Força execução imediata na primeira rodada
        self._last_scrape   = datetime.now(self._tz) - timedelta(hours=SCRAPER_INTERVAL_HOURS)
        self._last_autopost = datetime.now(self._tz) - timedelta(minutes=POST_INTERVAL_MINUTES)

    async def start(self) -> None:
        self._task = asyncio.create_task(self._loop())
        logger.info("⏰ Scheduler iniciado | Fuso: %s", TIMEZONE)

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("⏰ Scheduler encerrado.")

    # ── Loop principal ────────────────────────────────────────────────────────
    async def _loop(self) -> None:
        while True:
            try:
                # 1. Posta promos com horário agendado que já venceu
                await self._send_scheduled()

                # 2. Roda o scraper se já passou o intervalo
                new_promos_count = await self._run_affiliate_scraper_if_due()

                # 3. Se o scraper achou promos novas, posta imediatamente
                if new_promos_count > 0:
                    logger.info("🚀 %d promos novas encontradas — postando agora!", new_promos_count)
                    await self._post_all_pending()
                else:
                    # Senão, posta uma se já passou o intervalo mínimo
                    await self._auto_post_if_due()

            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Erro no scheduler: %s", exc)

            await asyncio.sleep(60 - datetime.now().second)

    async def _send_scheduled(self) -> None:
        for promo in self.db.get_pending_scheduled():
            await self.send_promotion(dict(promo))

    async def _auto_post_if_due(self) -> None:
        """Posta uma promoção da fila a cada POST_INTERVAL_MINUTES minutos."""
        now = datetime.now(self._tz)
        elapsed_min = (now - self._last_autopost).total_seconds() / 60
        if elapsed_min < POST_INTERVAL_MINUTES:
            return
        promos = self.db.get_approved_unscheduled()
        if not promos:
            logger.info("📭 Fila vazia — nenhum post no momento.")
            return
        self._last_autopost = now
        await self.send_promotion(dict(promos[0]))

    async def _post_all_pending(self) -> None:
        """Posta todas as promos aprovadas pendentes de uma vez (chamado após scraper)."""
        promos = self.db.get_approved_unscheduled()
        if not promos:
            logger.info("📭 Nenhuma promo para postar.")
            return
        logger.info("📤 Postando %d promos novas...", len(promos))
        for promo in promos:
            await self.send_promotion(dict(promo))
            await asyncio.sleep(2)  # Pequena pausa entre posts para não spammar
        self._last_autopost = datetime.now(self._tz)

    # ── Scraper de afiliados ──────────────────────────────────────────────────
    async def _run_affiliate_scraper_if_due(self) -> int:
        """Roda o scraper se já passou o intervalo. Retorna quantidade de promos novas salvas."""
        now = datetime.now(self._tz)
        elapsed = (now - self._last_scrape).total_seconds() / 3600
        if elapsed < SCRAPER_INTERVAL_HOURS:
            return 0
        self._last_scrape = now
        logger.info("🔍 Iniciando scraper de afiliados...")
        try:
            manager = AffiliateScraperManager(self.db)
            stats = await manager.run()
            logger.info(
                "🔍 Scraper concluído — salvas: %d | duplicatas: %d | desconto insuf.: %d",
                stats["saved"], stats["skipped_duplicate"], stats["skipped_discount"],
            )
            return stats["saved"]  # Retorna quantas foram salvas agora
        except Exception as exc:
            logger.error("❌ Erro no scraper de afiliados: %s", exc, exc_info=True)
            return 0

    # ── Envia em todos os canais ──────────────────────────────────────────────
    async def send_promotion(self, promo: dict) -> bool:
        channels = self.db.list_channels(active_only=True)
        if not channels:
            channels_list = [{"channel_id": DEFAULT_CHANNEL}]
            logger.warning("Nenhum canal cadastrado, usando DEFAULT_CHANNEL: %s", DEFAULT_CHANNEL)
        else:
            channels_list = [dict(c) for c in channels]

        caption, keyboard = build_promo_card(promo)
        success_any = False

        for ch in channels_list:
            cid = ch["channel_id"]
            try:
                if promo.get("image_id"):
                    msg = await self.bot.send_photo(
                        chat_id=cid,
                        photo=promo["image_id"],
                        caption=caption,
                        parse_mode="MarkdownV2",
                        reply_markup=keyboard,
                    )
                else:
                    msg = await self.bot.send_message(
                        chat_id=cid,
                        text=caption,
                        parse_mode="MarkdownV2",
                        reply_markup=keyboard,
                        disable_web_page_preview=True,
                    )

                self.db.log_post(promo["id"], cid, msg.message_id, True)
                success_any = True
                logger.info("✅ Promo #%d → %s (msg %d)", promo["id"], cid, msg.message_id)

            except TelegramError as exc:
                self.db.log_post(promo["id"], cid, None, False, str(exc))
                logger.error("❌ Falha promo #%d → %s: %s", promo["id"], cid, exc)

            await asyncio.sleep(0.5)

        if success_any:
            self.db.mark_sent(promo["id"])

        return success_any