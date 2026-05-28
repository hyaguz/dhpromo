# 🤖 Bot de Promoções para Telegram

Sistema completo de postagem automática de promoções no Telegram com SQLite, agendamento e painel admin via comandos.

---

## 📁 Estrutura do Projeto

```
telegram_promo_bot/
├── bot.py              ← Arquivo principal (entry point)
├── config.py           ← Todas as configurações
├── database.py         ← Camada SQLite (CRUD completo)
├── scheduler.py        ← Agendador automático de posts
├── handlers/
│   ├── admin.py        ← Comandos de administração
│   └── promotion.py    ← Conversa de cadastro + gerência
├── .env.example        ← Template de configuração
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

---

## ⚙️ Configuração Inicial

### 1. Criar o bot no Telegram

1. Abra o [@BotFather](https://t.me/BotFather) no Telegram
2. Envie `/newbot` e siga as instruções
3. Copie o **token** gerado

### 2. Descobrir seu user_id

- Envie uma mensagem para [@userinfobot](https://t.me/userinfobot)
- Copie o número exibido em "Id"

### 3. Criar o canal e adicionar o bot

1. Crie um canal no Telegram
2. Adicione seu bot como **administrador** com permissão de postar mensagens
3. Copie o @username do canal

### 4. Configurar o `.env`

```bash
cp .env.example .env
```

Edite o `.env` com seus dados:

```env
BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ
ADMIN_IDS=123456789
DEFAULT_CHANNEL=@meu_canal_de_promos
AUTO_POST_TIMES=09:00,12:00,18:00,21:00
TIMEZONE=America/Sao_Paulo
```

---

## 🚀 Rodando Localmente (VS Code)

### Requisitos
- Python 3.11+
- pip

### Instalação

```bash
# Clone ou abra a pasta no VS Code
cd telegram_promo_bot

# Crie o ambiente virtual (recomendado)
python -m venv venv

# Ative no Windows:
venv\Scripts\activate
# Ative no Linux/Mac:
source venv/bin/activate

# Instale as dependências
pip install -r requirements.txt

# Rode o bot
python bot.py
```

---

## 📋 Comandos Disponíveis

| Comando | Descrição |
|---|---|
| `/start` | Inicia o bot e mostra boas-vindas |
| `/help` | Lista todos os comandos |
| `/addpromo` | Adiciona nova promoção (passo a passo) |
| `/listpromos` | Lista todas as promoções |
| `/listpromos pending` | Lista somente as pendentes |
| `/deletepromo <id>` | Remove uma promoção |
| `/sendnow <id>` | Envia uma promoção imediatamente |
| `/addchannel @canal` | Adiciona canal de postagem |
| `/removechannel @canal` | Remove canal |
| `/listchannels` | Lista canais cadastrados |
| `/status` | Status do bot |
| `/stats` | Estatísticas gerais |
| `/cancel` | Cancela operação em andamento |

---

## 🗄️ Banco de Dados (SQLite)

O banco `promos.db` é criado automaticamente com 4 tabelas:

| Tabela | Descrição |
|---|---|
| `promotions` | Promoções cadastradas |
| `channels` | Canais de postagem |
| `post_log` | Histórico de posts enviados |
| `admins` | Admins do bot |

---

## ⏰ Agendamento Automático

O scheduler roda em background e verifica a cada **1 minuto**:

1. **Posts agendados** — promoções com `scheduled_at <= agora` são enviadas automaticamente
2. **Posts automáticos** — nos horários definidos em `AUTO_POST_TIMES`, pega a próxima promoção da fila e posta

### Modos de agendamento ao criar uma promoção:

| Entrada | Comportamento |
|---|---|
| `agora` | Envia imediatamente |
| `09:30` | Agenda para hoje às 09:30 |
| `25/12 18:00` | Agenda para data e hora específica |
| `-` | Entra na fila automática |

---

## 🐳 Hospedagem com Docker

```bash
# Build e inicialização
docker compose up -d

# Ver logs em tempo real
docker compose logs -f

# Parar o bot
docker compose down
```

### Hospedagens gratuitas recomendadas

| Plataforma | Notas |
|---|---|
| **Railway** | Suporte a Docker, fácil de configurar |
| **Fly.io** | Excelente para bots 24h |
| **Oracle Cloud Free** | VM gratuita para sempre |
| **VPS própria** | Maior controle |

---

## 🔒 Segurança

- **Nunca** suba o `.env` para o Git — adicione ao `.gitignore`
- O `ADMIN_IDS` restringe todos os comandos de gerência
- Sem ADMIN_IDS configurado, qualquer usuário vira admin — configure antes de subir!

---

## 📝 .gitignore recomendado

```
.env
*.db
venv/
__pycache__/
*.pyc
bot.log
data/
```
