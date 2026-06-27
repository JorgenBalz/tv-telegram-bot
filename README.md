# TradingView → Telegram Alert Bot

Motta TradingView-alerts når alle 4 indikatorer dine er aligned — direkte i Telegram.

## Hva den gjør

1. **TradingView** sender en webhook når dine 4 indikatorer er aligned
2. **Backenden** mottar, validerer og lagrer signalet
3. **Telegram-bot** sender deg en pen, formatert alert med alle detaljer

## Stack

- **FastAPI** — async web framework
- **SQLite** — database for alarm-logging (gratis, zero-config)
- **python-telegram-bot** — Telegram-integrasjon
- **Render** — gratis hosting (zero cost)

## Oppsett

### Steg 1: Opprette Telegram Bot

1. Åpne Telegram, søk etter **@BotFather**
2. Send `/newbot`
3. Følg instruksjonene (navn + brukernavn)
4. Kopier **token** du får (ser ut som: `123456789:ABCdef...`)
5. Finn din **chat ID**:
   - Message **@userinfobot** på Telegram
   - Den svarer med ditt bruker-ID-nummer

### Steg 2: Konfigurere miljøvariabler

```bash
# Kopier template
cp .env.example .env

# Rediger .env med dine verdier
WEBHOOK_SECRET=generer-en-tilfeldig-streng-her
TELEGRAM_BOT_TOKEN=din-token-fra-botfather
TELEGRAM_CHAT_ID=din-chat-id
```

### Steg 3: Lokal utvikling

```bash
# Opprett virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Installer avhengigheter
pip install -r requirements.txt

# Kjør server
uvicorn bot.main:app --reload --port 8000
```

Serveren starter på `http://localhost:8000`

- API-docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

### Steg 4: Teste med ngrok (gjør localhost tilgjengelig for TradingView)

```bash
# Installer ngrok:  https://ngrok.com/download
ngrok http 8000
```

Kopier HTTPS-URLen (f.eks. `https://abc123.ngrok.io`) — dette er din midlertidige webhook-URL.

### Steg 5: Konfigurere TradingView-alert

1. I TradingView, åpne Pine Script-editoren
2. Sørg for at dine 4 indikatorer er kombinert i **ett script** som kun fire når ALLE 4 er oppfylt
3. Opprett alert med denne meldingen (JSON-format):

```json
{
  "ticker": "{{ticker}}",
  "timeframe": "{{interval}}",
  "price": {{close}},
  "indicator_1_trend": "{{plot_0}}",
  "indicator_2_momentum": "{{plot_1}}",
  "indicator_3_volume": "{{plot_2}}",
  "indicator_4_support": "{{plot_3}}",
  "timestamp": "{{time}}",
  "message": "All 4 indicators aligned for {{ticker}}"
}
```

4. I **Webhook URL** feltet, skriv:
   ```
   https://din-ngrok-url.ngrok.io/webhook/tradingview
   ```
   (Bytt ut med din Render-URL etter deploy)

5. I **Webhook Headers**, legg til:
   ```
   X-Webhook-Secret: din-hemmelige-nøkkel-fra-.env
   ```

### Steg 6: Deploy til Render (gratis)

1. Push koden til **GitHub**
2. Gå til [render.com](https://render.com), lag gratis konto
3. Klikk **New → Web Service**
4. Koble til GitHub-repoet ditt
5. Fyll inn:
   - **Name**: `tv-telegram-bot` (eller valgfritt)
   - **Runtime**: `Docker`
   - **Branch**: `main`
   - **Root Directory**: (la stå)
6. Under **Environment Variables**, legg til alle fra `.env`-filen din
7. Klikk **Create Web Service**

Render bygger og deployer automatisk!

### Steg 7: Oppdater TradingView med produksjons-URL

Når Render er ferdig, kopier URL-en:
```
https://tv-telegram-bot.onrender.com/webhook/tradingview
```

Lim inn i TradingView-alerten din (steg 5).

### Steg 8: Hold botten awake (gratis triks)

Render sin gratis tier sovner etter 15 minutter uten trafikk. For å holde den awake:

1. Gå til [uptimerobot.com](https://uptimerobot.com) — lag gratis konto
2. Lag **New Monitor**:
   - Type: HTTP(s)
   - URL: `https://din-app.onrender.com/health`
   - Interval: Every 5 minutes

Nå pings botten hvert 5. minutt og holder seg awake 24/7 — helt gratis!

## Telegram-kommandoer

| Kommando | Hva den gjør |
|----------|-------------|
| `/start` | Velkomstmelding + instruksjoner |
| `/status` | Bot-status, uptime, antall alerts i dag |
| `/history 10` | Siste 10 alarms |
| `/stats` | Statistikk (totalt, i dag, siste) |
| `/mute` | Skru av varsler midlertidig |
| `/unmute` | Skru på varsler igjen |
| `/help` | Hjelp |

## Prosjektstruktur

```
app/
├── bot/
│   ├── __init__.py
│   ├── config.py           # Miljøvariabler og config
│   ├── database.py         # SQLAlchemy-modeller og CRUD
│   ├── main.py             # FastAPI-app entry point
│   ├── models.py           # Pydantic schemas (validering)
│   ├── telegram_client.py  # Telegram-send og kommandoer
│   └── handlers/
│       ├── __init__.py
│       └── webhook.py      # TradingView webhook + health API
├── .env.example            # Template for miljøvariabler
├── Dockerfile              # Container for Render
├── requirements.txt        # Python-avhengigheter
└── README.md               # Denne filen
```

## Sikkerhet

- Webhook-endpoint krever `X-Webhook-Secret` header (constant-time comparison)
- Telegram-token ligger kun i miljøvariabler, aldri i koden
- Alle payloads valideres med Pydantic før prosessering
- SQLite-database er lokal — ingen ekstern DB-server

## Utvidelse til auto-trading (fremtid)

Arkitekturen er klar for utvidelse:

| Fase | Hva som skal til |
|------|-----------------|
| **Phase 2** | Paper trading-flagg i `.env` (`PAPER_TRADING=true`) |
| **Phase 3** | Legg til CCXT-biblioteket + exchange API-nøkler |
| **Phase 4** | Bytt til PostgreSQL for multi-user |

## Feilsøking

**Får ikke webhook fra TradingView?**
- Sjekk at URL-en er offentlig tilgjengelig (ikke localhost)
- Verifiser at `X-Webhook-Secret` matcher mellom TradingView og `.env`
- Sjekk Render-logs: **Dashboard → Logs**

**Får ikke Telegram-melding?**
- Verifiser `TELEGRAM_BOT_TOKEN` og `TELEGRAM_CHAT_ID`
- Start en chat med botten din i Telegram først
- Sjekk at du ikke har `/mute` aktivert

**Bot sovner på Render?**
- Sett opp UptimeRobot (se steg 8)
- Eller oppgrader til Render Starter ($7/mnd) for 24/7

## Kostnad

| Tjeneste | Kostnad |
|----------|---------|
| Render Web Service (gratis tier) | **$0** |
| SQLite database | **$0** |
| Telegram Bot API | **$0** |
| UptimeRobot (gratis tier) | **$0** |
| **TOTALT** | **$0** |

---

Laget med 🐍 FastAPI + 🤖 python-telegram-bot + ☁️ Render
