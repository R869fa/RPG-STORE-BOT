# Discord RPG Store Bot

A Discord bot that simulates an RPG item shop for playing with friends:
browse the catalog, buy and sell items, and keep a persistent balance
and inventory per player.

This project was started as a learning exercise, paused, and later
resumed and finished — the shop logic now lives in its own module with
SQLite persistence and automated tests.

## Commands

| Command | Description |
| --- | --- |
| `!loja` | Show the item catalog |
| `!comprar ID` | Buy an item by its catalog number |
| `!vender ID` | Sell an item from your inventory (half price) |
| `!inventario` | Show your items |
| `!saldo` | Show your coin balance |
| `!ping` | Check if the bot is alive |

New players start with 200 coins.

## Architecture

- `bot.py` — Discord commands only (discord.py).
- `loja.py` — shop logic and SQLite persistence (`jogadores` and
  `inventario` tables), independent from Discord.
- `test_loja.py` — unit tests for the shop logic, using an in-memory
  database.

## Running

```bash
pip install -r requirements.txt
DISCORD_TOKEN=your-token python bot.py
```

## Tests

```bash
python -m unittest test_loja
```

## Technology

- Python
- discord.py
- SQLite
