# PokeBot 🎴

A **polite personal restock monitor** for Pokémon products at **Target**, **Walmart**, and
**Pokémon Center (US)**. It watches the specific products you list and sends you a **Telegram**
alert the instant one flips to in-stock, with a direct link so *you* can buy it manually.

This is deliberately **not** a scalping/auto-checkout bot. See [Scope & ethics](#scope--ethics).

---

## What it does

- Polls public availability signals for the products in your watch list.
- Alerts **only on change** (out-of-stock → in-stock), never repeatedly while something stays in stock.
- Treats any block, timeout, or unparseable response as **UNKNOWN** — so you never get a false
  "in stock" alert, and the bot backs off politely instead of hammering.
- Runs as a single process from a single IP, with conservative, jittered intervals.

## Scope & ethics

PokeBot only reads the same public availability data your browser sees, at human-scale intervals.
It does **not**, and will not:

- automate checkout or race real buyers,
- defeat purchase limits (no multi-account / multi-address / multi-card),
- solve CAPTCHAs, spoof fingerprints, or rotate proxies to look like many shoppers.

Those are exactly the things that violate retailer Terms of Service and can cross legal lines.
If a retailer blocks polite polling, the honest fallback is checking manually — PokeBot degrades
gracefully, it does not escalate. Keep your poll intervals reasonable; don't turn a monitor into abuse.

> **Reality check on blocking:** Target, Walmart, and Pokémon Center all run aggressive anti-bot
> layers (Akamai / PerimeterX-HUMAN). Requests from datacenter/cloud IPs are usually rejected
> outright. Running from a **home network** gives polite polling a real chance. If a retailer keeps
> returning UNKNOWN (blocked), that retailer simply isn't monitorable from your setup without
> crossing the line this project won't cross.

---

## Install

Requires Python 3.9+.

```bash
cd PokeBot
python3 -m venv .venv
source .venv/bin/activate
pip install -e .            # installs deps and the `pokebot` command
# or: pip install -r requirements.txt  (then use `python -m pokebot`)
```

## Configure

**1. Telegram bot**

1. In Telegram, message **@BotFather** → `/newbot` → follow prompts → copy the **bot token**.
2. Copy secrets file and paste the token:
   ```bash
   cp .env.example .env
   # edit .env, set TELEGRAM_BOT_TOKEN
   ```
3. Send your new bot any message (e.g. "hi"), then discover your chat id:
   ```bash
   pokebot get-chat-id
   ```
   Put the printed `chat_id` into `.env` as `TELEGRAM_CHAT_ID`.
4. Verify end-to-end:
   ```bash
   pokebot test-alert      # a message should arrive in Telegram
   ```

**2. Watch list**

```bash
cp config.example.yaml config.yaml
# edit config.yaml
```

Each watch needs a `retailer`, an `id`, and a `label`:

| retailer        | `id` is…                                                        | example        |
|-----------------|-----------------------------------------------------------------|----------------|
| `target`        | the **tcin** (digits after `A-` in the URL)                     | `88099516`     |
| `walmart`       | the **item id** (digits in `/ip/<slug>/<id>`)                   | `5194960461`   |
| `pokemoncenter` | the **full product URL**                                        | `https://www.pokemoncenter.com/product/...` |

## Run

```bash
pokebot check        # one-shot: print current status of every watch (no alerts) — start here
pokebot run          # start the monitor loop (Ctrl-C to stop)
pokebot run -v       # verbose logging
```

`pokebot check` is the fastest way to see what's reachable from your network. If a retailer prints
`UNKNOWN ⚠️` with an HTTP 403/redirect note, it's blocking you (see the reality check above).

### Running it continuously

For a long-running watch, use a terminal multiplexer or a launchd/systemd service. On macOS:

```bash
caffeinate -i pokebot run     # keeps the Mac awake while monitoring
```

## Configuration reference

`config.yaml` `defaults:` (overridable per-watch):

| key               | default | meaning                                            |
|-------------------|---------|----------------------------------------------------|
| `interval_s`      | `90`    | seconds between polls of a product                 |
| `jitter_s`        | `20`    | ± random seconds added to each interval            |
| `alert_on_restock`| `true`  | alert on out-of-stock → in-stock                   |
| `alert_on_soldout`| `false` | also alert on in-stock → out-of-stock              |

Optional environment overrides (in `.env`):

- `TARGET_API_KEY` — RedSky public web key, if the built-in one starts returning 401/403.
- `TARGET_STORE_ID` — store id used for pricing/fulfillment context.

## Tests

```bash
pip install pytest
pytest
```

Parser tests run against recorded fixtures in `tests/fixtures/`, so they pass without network access.
If a retailer changes its response shape, update the corresponding fixture and parser together.

## How it works

```
config.yaml ─▶ Watch list
                 │
                 ▼
        Monitor (scheduler)  ──per watch, on its own timer──▶  Checker (target/walmart/pokemoncenter)
                 │                                                     │
                 │                                             StockStatus (in/out/unknown)
                 ▼                                                     │
        State.should_alert?  ◀───────────────────────────────────────┘
                 │  yes (a real transition)
                 ▼
        TelegramNotifier ──▶  📱 your phone
```

- **`pokebot/checkers/`** — one module per retailer; each is a pure-ish parser plus a fetch wrapper.
- **`pokebot/state.py`** — remembers last-known status; UNKNOWN never overwrites a real reading.
- **`pokebot/monitor.py`** — round-robin scheduler with jitter and exponential backoff on blocks.

## Maintenance

Retailer response shapes change over time. When a parser stops working:
1. `pokebot check -v` to see the note (blocked vs. shape changed).
2. Save the current response, update the matching fixture in `tests/fixtures/`, adjust the parser.

## License

MIT — see [LICENSE](LICENSE).
