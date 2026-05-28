"""
messages.py — Design premium das mensagens do Telegram
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Centraliza toda a formatação: cards de promoção, botões inline,
respostas do painel admin e mensagens de sistema.

Usa MarkdownV2 para os cards públicos e HTML para o painel admin.
"""

import re
from datetime import datetime
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


# ══════════════════════════════════════════════════════════════════════════════
# UTILITÁRIOS MarkdownV2
# ══════════════════════════════════════════════════════════════════════════════

# Caracteres que precisam de escape no MarkdownV2
_MDV2_ESCAPE = r"\_*[]()~`>#+-=|{}.!"


def esc(text: str) -> str:
    """Escapa uma string para uso seguro em MarkdownV2."""
    if not text:
        return ""
    for ch in _MDV2_ESCAPE:
        text = text.replace(ch, f"\\{ch}")
    return text


def bold(text: str) -> str:
    return f"*{esc(text)}*"


def italic(text: str) -> str:
    return f"_{esc(text)}_"


def code(text: str) -> str:
    return f"`{esc(text)}`"


def strike(text: str) -> str:
    return f"~{esc(text)}~"


def link(text: str, url: str) -> str:
    """Link clicável — URL não precisa de escape completo, apenas parênteses."""
    safe_url = url.replace(")", "\\)")
    return f"[{esc(text)}]({safe_url})"


def spoiler(text: str) -> str:
    return f"||{esc(text)}||"


# ══════════════════════════════════════════════════════════════════════════════
# CARD PÚBLICO DE PROMOÇÃO  (MarkdownV2 — vai para o canal)
# ══════════════════════════════════════════════════════════════════════════════

# Separadores visuais disponíveis
_SEP_THIN  = esc("▱▱▱▱▱▱▱▱▱▱▱▱▱▱▱▱▱▱▱▱")
_SEP_THICK = esc("━━━━━━━━━━━━━━━━━━━━━━")
_SEP_DOT   = esc("· · · · · · · · · · · ·")


def build_promo_card(promo: dict) -> tuple[str, InlineKeyboardMarkup | None]:
    """
    Monta o card de promoção no estilo Talk PC Ofertas (MarkdownV2).
    Formato:
        ✅ Link do produto: 👇
        ➡️ URL

        🔥 Título

        Descrição

        💰 Preço
        🏷️ Cupom: CODIGO  ← se houver

        ✅ Link do produto: 👇
        ➡️ URL

        (ANUNCIO)

    Retorna (texto, teclado_inline).
    """
    title       = promo.get("title", "")
    description = promo.get("description", "")
    price       = promo.get("price", "")
    original    = promo.get("original_price", "")   # campo extra opcional
    discount    = promo.get("discount", "")          # ex: "50% OFF"
    link_url    = promo.get("link", "")
    store       = promo.get("store", "")             # ex: "Amazon", "Mercado Livre"
    coupon      = promo.get("coupon", "")            # código de cupom

    # URL escapada para MarkdownV2 (chars especiais ficam invisíveis ao usuário)
    safe_url = esc(link_url) if link_url else ""

    lines: list[str] = []

    # ── Link no topo ──────────────────────────────────────────────────────────
    if link_url:
        lines.append(esc("✅ Link do produto: 👇"))
        lines.append(f"➡️ {safe_url}")
        lines.append("")

    # ── Badge de desconto (se informado) ──────────────────────────────────────
    if discount:
        lines.append(f"🏷️ {bold(discount)}")
        lines.append("")

    # ── Título ────────────────────────────────────────────────────────────────
    if title:
        lines.append(f"🔥 {bold(title)}")
        lines.append("")

    # ── Descrição ─────────────────────────────────────────────────────────────
    if description:
        lines.append(esc(description))
        lines.append("")

    # ── Preço ─────────────────────────────────────────────────────────────────
    if original and price:
        lines.append(f"💸 {strike(original)}  ➜  💰 {bold(price)}")
    elif price:
        lines.append(f"💰 {bold(price)}")

    # ── Loja ──────────────────────────────────────────────────────────────────
    if store:
        lines.append(f"🏪 {esc('Loja:')} {bold(store)}")

    # ── Cupom ─────────────────────────────────────────────────────────────────
    if coupon:
        lines.append(f"🏷️ {esc('Cupom:')} {code(coupon)}")

    lines.append("")

    # ── Link no rodapé ────────────────────────────────────────────────────────
    if link_url:
        lines.append(esc("✅ Link do produto: 👇"))
        lines.append(f"➡️ {safe_url}")
        lines.append("")

    # ── Marcação de anúncio ───────────────────────────────────────────────────
    lines.append(esc("(ANUNCIO)"))

    text = "\n".join(lines)

    # ── Teclado inline (botão de compra) ──────────────────────────────────────
    keyboard = None
    if link_url:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🛍️  Comprar Agora  🛍️", url=link_url)],
        ])

    return text, keyboard


# ══════════════════════════════════════════════════════════════════════════════
# CARD DE PREVIEW  (HTML — exibido no painel admin antes de enviar)
# ══════════════════════════════════════════════════════════════════════════════

def build_preview_card(promo: dict, promo_id: int, scheduled_at: str | None) -> tuple[str, InlineKeyboardMarkup]:
    """Card de confirmação enviado ao admin após cadastrar a promoção."""
    title    = promo.get("title", "—")
    price    = promo.get("price", "")
    link_url = promo.get("link", "")
    image    = "✅ Sim" if promo.get("image_id") else "❌ Não"

    if scheduled_at:
        sched_display = f"📅 {scheduled_at}"
        sched_label   = "Agendada"
    else:
        sched_display = "🗂️ Fila automática"
        sched_label   = "Na fila"

    text = (
        f"✅ <b>Promoção #{promo_id} cadastrada!</b>\n"
        f"{'─'*30}\n"
        f"📌 <b>Título:</b> {title}\n"
        f"💰 <b>Preço:</b> {price or '—'}\n"
        f"🖼️ <b>Imagem:</b> {image}\n"
        f"🔗 <b>Link:</b> {'Sim' if link_url else 'Não'}\n"
        f"⏰ <b>Status:</b> {sched_label}\n"
        f"📆 <b>Quando:</b> {sched_display}\n"
        f"{'─'*30}"
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚡ Enviar Agora", callback_data=f"sendnow:{promo_id}"),
            InlineKeyboardButton("🗑️ Excluir",     callback_data=f"reject:{promo_id}"),
        ],
    ])

    return text, keyboard


# ══════════════════════════════════════════════════════════════════════════════
# MENSAGENS DO PAINEL ADMIN  (HTML)
# ══════════════════════════════════════════════════════════════════════════════

def msg_start(first_name: str, is_admin: bool) -> str:
    role  = "🔑 Administrador" if is_admin else "👤 Usuário"
    badge = "🟢" if is_admin else "🔵"
    return (
        f"{badge} <b>Bot de Promoções</b>\n"
        f"{'━'*28}\n\n"
        f"Olá, <b>{first_name}</b>! 👋\n"
        f"Perfil: {role}\n\n"
        f"Use /help para ver os comandos disponíveis."
    )


def msg_help(is_admin: bool) -> str:
    base = (
        "📖 <b>Comandos disponíveis</b>\n"
        f"{'━'*28}\n\n"
    )
    if not is_admin:
        return base + "<i>Nenhum comando disponível para usuários.</i>"

    return base + (
        "<b>📦 Promoções</b>\n"
        "┣ /addpromo — Cadastrar nova promoção\n"
        "┣ /listpromos — Listar todas\n"
        "┣ /listpromos pending — Somente pendentes\n"
        "┣ /deletepromo &lt;id&gt; — Remover\n"
        "┗ /sendnow &lt;id&gt; — Enviar imediatamente\n\n"
        "<b>📡 Canais</b>\n"
        "┣ /addchannel @canal — Adicionar canal\n"
        "┣ /removechannel @canal — Remover canal\n"
        "┗ /listchannels — Ver canais ativos\n\n"
        "<b>📊 Sistema</b>\n"
        "┣ /status — Status atual do bot\n"
        "┣ /stats — Estatísticas gerais\n"
        "┗ /cancel — Cancelar operação atual\n"
    )


def msg_status(now_str: str, channels: str, post_times: str, timezone: str) -> str:
    return (
        "⚙️ <b>Status do Bot</b>\n"
        f"{'━'*28}\n\n"
        f"🕐 <b>Hora atual:</b> <code>{now_str}</code>\n"
        f"📡 <b>Canais ativos:</b>\n"
        f"   <code>{channels}</code>\n\n"
        f"⏰ <b>Posts automáticos:</b>\n"
        f"   <code>{post_times}</code>\n\n"
        f"🌍 <b>Fuso horário:</b> <code>{timezone}</code>\n\n"
        "✅ <b>Bot online e funcionando!</b>"
    )


def msg_stats(s: dict) -> str:
    bar_sent    = _progress_bar(s["sent"],    s["total"] or 1)
    bar_pending = _progress_bar(s["pending"], s["total"] or 1)

    return (
        "📊 <b>Estatísticas</b>\n"
        f"{'━'*28}\n\n"
        f"📦 Total cadastrado:   <b>{s['total']}</b>\n"
        f"✅ Enviadas:           <b>{s['sent']}</b>  {bar_sent}\n"
        f"⏳ Na fila:           <b>{s['pending']}</b>  {bar_pending}\n"
        f"📡 Canais ativos:     <b>{s['channels']}</b>\n"
        f"📨 Posts hoje:        <b>{s['posts_today']}</b>\n"
        f"{'━'*28}"
    )


def msg_channels_list(channels: list) -> str:
    if not channels:
        return (
            "📭 <b>Nenhum canal cadastrado</b>\n\n"
            "Use /addchannel @username para adicionar."
        )
    lines = [f"📡 <b>Canais cadastrados ({len(channels)})</b>\n{'━'*28}\n"]
    for i, ch in enumerate(channels, 1):
        name = ch["name"] or "—"
        lines.append(f"  {i}. <code>{ch['channel_id']}</code>\n     📝 {name}")
    return "\n".join(lines)


def msg_promos_list(promos: list) -> str:
    if not promos:
        return "📭 <b>Nenhuma promoção encontrada.</b>\n\nUse /addpromo para criar."

    ICONS = {"approved": "⏳", "sent": "✅", "rejected": "❌", "pending": "🔄"}
    lines = [f"📋 <b>Promoções</b>  <i>({len(promos)} encontradas)</i>\n{'━'*28}\n"]

    for p in promos[:20]:
        icon  = ICONS.get(p["status"], "❓")
        sched = p["scheduled_at"] or "fila auto"
        title = p["title"][:38] + ("…" if len(p["title"]) > 38 else "")
        lines.append(
            f"{icon} <b>#{p['id']}</b> — {title}\n"
            f"   <code>{p['status']}</code>  ·  ⏰ <code>{sched}</code>\n"
        )

    if len(promos) > 20:
        lines.append(f"<i>… e mais {len(promos) - 20} promoções.</i>\n")

    lines.append(f"{'━'*28}")
    lines.append("<i>/deletepromo &lt;id&gt; · /sendnow &lt;id&gt;</i>")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# MENSAGENS DA CONVERSA /addpromo  (HTML)
# ══════════════════════════════════════════════════════════════════════════════

_STEP_HEADER = (
    "➕ <b>Nova Promoção</b>  •  <i>Passo {step}/6</i>\n"
    f"{'─'*28}\n\n"
)


def conv_step(step: int, icon: str, title: str, body: str, tip: str = "") -> str:
    tip_line = f"\n\n💡 <i>{tip}</i>" if tip else ""
    return (
        _STEP_HEADER.format(step=step)
        + f"{icon} <b>{title}</b>\n\n"
        + body
        + tip_line
        + "\n\n<i>Use /cancel para cancelar.</i>"
    )


STEP_TITLE = conv_step(
    1, "📝", "Título da promoção",
    "Qual é o nome do produto ou oferta?",
    tip="Ex: Nike Air Max 90 — 50% OFF",
)

STEP_DESCRIPTION = conv_step(
    2, "📄", "Descrição",
    "Descreva a promoção em poucas palavras.\nEnvie <code>-</code> para pular.",
    tip="Ex: Tênis original, várias cores, frete grátis para todo Brasil.",
)

STEP_PRICE = conv_step(
    3, "💰", "Preço",
    "Qual é o preço promocional?\nEnvie <code>-</code> para pular.",
    tip="Ex: R$ 149,90  |  De R$ 300 por R$ 150",
)

STEP_IMAGE = conv_step(
    4, "🖼️", "Imagem",
    "Envie a foto do produto.\nOu envie <code>-</code> para postar só o texto.",
)

STEP_LINK = conv_step(
    5, "🔗", "Link da oferta",
    "Cole o link para compra.\nEnvie <code>-</code> para pular.",
    tip="Ex: https://amzn.to/exemplo",
)

STEP_SCHEDULE = (
    _STEP_HEADER.format(step=6)
    + "⏰ <b>Agendamento</b>\n\n"
    "Quando deseja postar esta promoção?\n\n"
    "┣ <code>agora</code> → envia imediatamente\n"
    "┣ <code>HH:MM</code> → hoje nesse horário\n"
    "┣ <code>DD/MM HH:MM</code> → data e hora exata\n"
    "┗ <code>-</code> → entra na fila automática\n\n"
    "<i>Use /cancel para cancelar.</i>"
)

MSG_CANCEL = (
    "❌ <b>Operação cancelada.</b>\n\n"
    "<i>Use /addpromo para começar de novo.</i>"
)

MSG_INVALID_SCHEDULE = (
    "⚠️ <b>Formato inválido.</b>\n\n"
    "Use um dos formatos:\n"
    "┣ <code>agora</code>\n"
    "┣ <code>HH:MM</code>\n"
    "┣ <code>DD/MM HH:MM</code>\n"
    "┗ <code>-</code>"
)


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS INTERNOS
# ══════════════════════════════════════════════════════════════════════════════

def _progress_bar(value: int, total: int, length: int = 8) -> str:
    """Barra de progresso simples com blocos Unicode."""
    if total == 0:
        return "░" * length
    filled = round((value / total) * length)
    return "█" * filled + "░" * (length - filled)
