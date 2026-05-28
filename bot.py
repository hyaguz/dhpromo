"""
Bot de Promoções para Telegram
Arquivo principal — inicia o bot e registra todos os handlers
"""

import logging
import asyncio
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ConversationHandler, CallbackQueryHandler, filters
)

from config import BOT_TOKEN, LOG_LEVEL
from database import Database
from handlers.admin import AdminHandlers
from handlers.promotion import PromotionHandlers
from scheduler import PromoScheduler

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# ── Estados do ConversationHandler ───────────────────────────────────────────
(
    AWAIT_TITLE,
    AWAIT_DESCRIPTION,
    AWAIT_PRICE,
    AWAIT_IMAGE,
    AWAIT_LINK,
    AWAIT_SCHEDULE,
    AWAIT_CHANNEL,
) = range(7)


def build_app() -> Application:
    db = Database()
    db.init_db()

    app = Application.builder().token(BOT_TOKEN).build()
    app.bot_data["db"] = db

    admin = AdminHandlers(db)
    promo = PromotionHandlers(db)

    # ── /start e /help ────────────────────────────────────────────────────────
    app.add_handler(CommandHandler("start", admin.cmd_start))
    app.add_handler(CommandHandler("help", admin.cmd_help))
    app.add_handler(CommandHandler("status", admin.cmd_status))
    app.add_handler(CommandHandler("listchannels", admin.cmd_list_channels))
    app.add_handler(CommandHandler("addchannel", admin.cmd_add_channel))
    app.add_handler(CommandHandler("removechannel", admin.cmd_remove_channel))
    app.add_handler(CommandHandler("listpromos", promo.cmd_list_promos))
    app.add_handler(CommandHandler("deletepromo", promo.cmd_delete_promo))
    app.add_handler(CommandHandler("sendnow", promo.cmd_send_now))
    app.add_handler(CommandHandler("stats", admin.cmd_stats))

    # ── Conversa: adicionar promoção ──────────────────────────────────────────
    conv = ConversationHandler(
        entry_points=[CommandHandler("addpromo", promo.conv_start)],
        states={
            AWAIT_TITLE:       [MessageHandler(filters.TEXT & ~filters.COMMAND, promo.conv_title)],
            AWAIT_DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, promo.conv_description)],
            AWAIT_PRICE:       [MessageHandler(filters.TEXT & ~filters.COMMAND, promo.conv_price)],
            AWAIT_IMAGE:       [
                MessageHandler(filters.PHOTO, promo.conv_image),
                MessageHandler(filters.TEXT & ~filters.COMMAND, promo.conv_image_skip),
            ],
            AWAIT_LINK:        [MessageHandler(filters.TEXT & ~filters.COMMAND, promo.conv_link)],
            AWAIT_SCHEDULE:    [MessageHandler(filters.TEXT & ~filters.COMMAND, promo.conv_schedule)],
        },
        fallbacks=[CommandHandler("cancel", promo.conv_cancel)],
        allow_reentry=True,
    )
    app.add_handler(conv)

    # ── Callbacks de botões inline ────────────────────────────────────────────
    app.add_handler(CallbackQueryHandler(promo.cb_approve, pattern=r"^approve:\d+$"))
    app.add_handler(CallbackQueryHandler(promo.cb_reject, pattern=r"^reject:\d+$"))
    app.add_handler(CallbackQueryHandler(promo.cb_send_now, pattern=r"^sendnow:\d+$"))

    return app


async def main() -> None:
    logger.info("🚀 Iniciando Bot de Promoções...")
    app = build_app()
    db: Database = app.bot_data["db"]

    scheduler = PromoScheduler(app.bot, db)

    async with app:
        await app.start()
        await scheduler.start()
        logger.info("✅ Bot online e aguardando mensagens.")
        await app.updater.start_polling(drop_pending_updates=True)

        # Mantém rodando indefinidamente
        stop_event = asyncio.Event()
        try:
            await stop_event.wait()
        except (KeyboardInterrupt, SystemExit):
            logger.info("🛑 Encerrando bot...")
        finally:
            await scheduler.stop()
            await app.updater.stop()
            await app.stop()


if __name__ == "__main__":
    asyncio.run(main())
