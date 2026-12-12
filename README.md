# Discord RPG Store Dice Bot

A Discord bot for tabletop RPG sessions with friends: an interactive
item shop, dice rolls that scale with character attributes, a player
status sheet, and master controls to update attributes during the game.

This project was started as a learning exercise, paused, and later
resumed and expanded — the game logic lives in its own module with
SQLite persistence and automated tests.

## Menu

`/menu` opens the main menu with buttons:

- **Loja** — interactive shop menu with buy buttons
- **Rolamento de Dados** — dice buttons from 1d4 to 1d100
- **Perfil** — your character sheet (status + item bonuses)
- **Zerar saldo** — reset your coins to zero to start a fresh session
- **Atualizar atributo** — master only (server administrator)

## Commands

| Command | Description |
| --- | --- |
| `/menu` | Open the main menu |
| `/loja` | Interactive shop with buy buttons |
| `/rolar 1d20` | Roll dice (`1d20`, `2d6+3`, `1d8-1`) |
| `/rolar 1d20 forca` | Roll adding your attribute total (base + item bonuses) |
| `/perfil` | Character sheet: forca, defesa, agilidade, vida, mana |
| `/usar` | Use a healing or mana potion from your inventory |
| `/zerar` | Reset your balance to zero (with confirmation) |
| `/update atributo @jogador valor` | Master only: set a player's base attribute (buff, debuff or nerf) |

Prefix commands (`!loja`, `!comprar ID`, `!vender ID`, `!inventario`,
`!saldo`, `!perfil`, `!rolar`, `!usar ID`, `!zerar`, `!ping`) also work.

New players start with 200 coins (configurable with the
`SALDO_INICIAL` environment variable).

Want to start a session from zero? Use `/zerar` or the **Zerar saldo**
button in the main menu to reset your balance to 0 coins (it asks for
confirmation first).

Items grant attribute bonuses
while owned: sword +5 forca, shield +4 defesa, bow +4 agilidade and
+2 forca, leather chestplate +6 defesa. Potions are consumables that
restore 10 vida or mana.

## Architecture

- `bot.py` — Discord interface only (discord.py): slash commands,
  buttons, embeds and modals.
- `loja.py` — game logic and SQLite persistence (`jogadores`,
  `inventario` and `status` tables), independent from Discord.
- `test_loja.py` — unit tests for the game logic, using an in-memory
  database.
- `images/` — pixel-art item icons shown on purchase.

The `loja.db` database is created automatically on first run and is
not versioned — each server keeps its own players and balances.

## Running

```bash
pip install -r requirements.txt
DISCORD_TOKEN=your-token python bot.py
```

Enable the **Message Content** and **Server Members** privileged
intents in the Discord Developer Portal.

## Tests

```bash
python -m unittest
```

## Technology

- Python
- discord.py
- SQLite
