"""
Camada de acesso ao SQLite — todas as operações de banco ficam aqui
"""

import sqlite3
import logging
from datetime import datetime
from typing import Optional
from contextlib import contextmanager

from config import DB_PATH

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, path: str = DB_PATH):
        self.path = path

    # ── Conexão ───────────────────────────────────────────────────────────────
    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ── Criação das tabelas ───────────────────────────────────────────────────
    def init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS promotions (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    title       TEXT    NOT NULL,
                    description TEXT,
                    price       TEXT,
                    image_id    TEXT,
                    link        TEXT,
                    status      TEXT    NOT NULL DEFAULT 'pending',
                    created_at  TEXT    NOT NULL,
                    scheduled_at TEXT,
                    sent_at     TEXT,
                    sent_count  INTEGER NOT NULL DEFAULT 0,
                    created_by  INTEGER
                );

                CREATE TABLE IF NOT EXISTS channels (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel_id TEXT    NOT NULL UNIQUE,
                    name       TEXT,
                    active     INTEGER NOT NULL DEFAULT 1,
                    added_at   TEXT    NOT NULL,
                    added_by   INTEGER
                );

                CREATE TABLE IF NOT EXISTS post_log (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    promo_id     INTEGER NOT NULL REFERENCES promotions(id),
                    channel_id   TEXT    NOT NULL,
                    message_id   INTEGER,
                    posted_at    TEXT    NOT NULL,
                    success      INTEGER NOT NULL DEFAULT 1,
                    error_msg    TEXT
                );

                CREATE TABLE IF NOT EXISTS admins (
                    user_id    INTEGER PRIMARY KEY,
                    username   TEXT,
                    added_at   TEXT NOT NULL
                );
            """)
        logger.info("✅ Banco de dados inicializado em '%s'", self.path)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # PROMOTIONS
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def add_promotion(
        self,
        title: str,
        description: str = "",
        price: str = "",
        image_id: str = "",
        link: str = "",
        scheduled_at: Optional[str] = None,
        created_by: Optional[int] = None,
    ) -> int:
        now = datetime.now().isoformat()
        with self._conn() as conn:
            cur = conn.execute(
                """INSERT INTO promotions
                   (title, description, price, image_id, link,
                    status, created_at, scheduled_at, created_by)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (title, description, price, image_id, link,
                 "approved", now, scheduled_at, created_by),
            )
            return cur.lastrowid

    def get_promotion(self, promo_id: int) -> Optional[sqlite3.Row]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM promotions WHERE id=?", (promo_id,)
            ).fetchone()

    def list_promotions(self, status: Optional[str] = None) -> list[sqlite3.Row]:
        with self._conn() as conn:
            if status:
                return conn.execute(
                    "SELECT * FROM promotions WHERE status=? ORDER BY created_at DESC",
                    (status,),
                ).fetchall()
            return conn.execute(
                "SELECT * FROM promotions ORDER BY created_at DESC"
            ).fetchall()

    def get_pending_scheduled(self) -> list[sqlite3.Row]:
        """Retorna promos aprovadas com scheduled_at <= agora."""
        now = datetime.now().isoformat()
        with self._conn() as conn:
            return conn.execute(
                """SELECT * FROM promotions
                   WHERE status='approved'
                     AND scheduled_at IS NOT NULL
                     AND scheduled_at <= ?
                   ORDER BY scheduled_at""",
                (now,),
            ).fetchall()

    def get_approved_unscheduled(self) -> list[sqlite3.Row]:
        """Retorna promos aprovadas sem horário agendado (para post automático)."""
        with self._conn() as conn:
            return conn.execute(
                """SELECT * FROM promotions
                   WHERE status='approved'
                     AND (scheduled_at IS NULL OR scheduled_at='')
                   ORDER BY created_at""",
            ).fetchall()

    def mark_sent(self, promo_id: int) -> None:
        now = datetime.now().isoformat()
        with self._conn() as conn:
            conn.execute(
                """UPDATE promotions
                   SET status='sent', sent_at=?, sent_count=sent_count+1
                   WHERE id=?""",
                (now, promo_id),
            )

    def delete_promotion(self, promo_id: int) -> bool:
        with self._conn() as conn:
            # Remove logs relacionados antes (evita FOREIGN KEY error)
            conn.execute("DELETE FROM post_log WHERE promo_id=?", (promo_id,))
            cur = conn.execute("DELETE FROM promotions WHERE id=?", (promo_id,))
            return cur.rowcount > 0

    def update_status(self, promo_id: int, status: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE promotions SET status=? WHERE id=?", (status, promo_id)
            )

    def link_exists(self, link: str) -> bool:
        """Verifica se um link já está cadastrado (evita duplicatas do scraper)."""
        if not link:
            return False
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM promotions WHERE link=? LIMIT 1", (link,)
            ).fetchone()
            return row is not None

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CHANNELS
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def add_channel(self, channel_id: str, name: str = "", added_by: int = None) -> bool:
        now = datetime.now().isoformat()
        with self._conn() as conn:
            try:
                conn.execute(
                    "INSERT INTO channels (channel_id, name, added_at, added_by) VALUES (?,?,?,?)",
                    (channel_id, name, now, added_by),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def remove_channel(self, channel_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE channels SET active=0 WHERE channel_id=?", (channel_id,)
            )
            return cur.rowcount > 0

    def list_channels(self, active_only: bool = True) -> list[sqlite3.Row]:
        with self._conn() as conn:
            if active_only:
                return conn.execute(
                    "SELECT * FROM channels WHERE active=1 ORDER BY added_at"
                ).fetchall()
            return conn.execute("SELECT * FROM channels ORDER BY added_at").fetchall()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # POST LOG
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def log_post(
        self,
        promo_id: int,
        channel_id: str,
        message_id: Optional[int],
        success: bool,
        error_msg: str = "",
    ) -> None:
        now = datetime.now().isoformat()
        with self._conn() as conn:
            conn.execute(
                """INSERT INTO post_log
                   (promo_id, channel_id, message_id, posted_at, success, error_msg)
                   VALUES (?,?,?,?,?,?)""",
                (promo_id, channel_id, message_id, now, int(success), error_msg),
            )

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # STATS
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_stats(self) -> dict:
        with self._conn() as conn:
            total = conn.execute("SELECT COUNT(*) FROM promotions").fetchone()[0]
            sent = conn.execute(
                "SELECT COUNT(*) FROM promotions WHERE status='sent'"
            ).fetchone()[0]
            pending = conn.execute(
                "SELECT COUNT(*) FROM promotions WHERE status='approved'"
            ).fetchone()[0]
            channels = conn.execute(
                "SELECT COUNT(*) FROM channels WHERE active=1"
            ).fetchone()[0]
            posts_today = conn.execute(
                """SELECT COUNT(*) FROM post_log
                   WHERE date(posted_at)=date('now') AND success=1"""
            ).fetchone()[0]
        return {
            "total": total,
            "sent": sent,
            "pending": pending,
            "channels": channels,
            "posts_today": posts_today,
        }