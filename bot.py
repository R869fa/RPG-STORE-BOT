"""RPG-STORE-BOT: loja de RPG para Discord.

Comandos:
    !loja        mostra o catálogo
    !comprar ID  compra um item pelo número
    !vender ID   vende um item do inventário
    !inventario  mostra seus itens
    !saldo       mostra suas moedas
    !ping        testa se o bot está vivo

A lógica de saldo/inventário mora em loja.py (SQLite); aqui ficam só
os comandos do Discord.
"""

import os

import discord
from discord.ext import commands

from loja import CATALOGO, Loja

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
loja = Loja()


@bot.event
async def on_ready():
    print(f"Conectado como {bot.user}")


@bot.command()
async def ping(ctx):
    await ctx.send("pong")


@bot.command(name="loja")
async def mostrar_loja(ctx):
    linhas = ["**Bem-vindo à loja!** Itens disponíveis:"]
    for item_id, (nome, preco, preco_venda, _imagem) in CATALOGO.items():
        linhas.append(f"{item_id}. {nome} — {preco} moedas (venda: {preco_venda})")
    linhas.append("Use !comprar ID, !vender ID, !inventario e !saldo.")
    await ctx.send("\n".join(linhas))


@bot.command()
async def comprar(ctx, item_id: int):
    sucesso, mensagem = loja.comprar(ctx.author.id, item_id)
    if sucesso and item_id in CATALOGO:
        # Manda a imagem do item junto com a confirmação da compra.
        imagem = CATALOGO[item_id][3]
        await ctx.send(mensagem, file=discord.File(imagem))
    else:
        await ctx.send(mensagem)


@bot.command()
async def vender(ctx, item_id: int):
    _, mensagem = loja.vender(ctx.author.id, item_id)
    await ctx.send(mensagem)


@bot.command()
async def inventario(ctx):
    itens = loja.inventario(ctx.author.id)
    if not itens:
        await ctx.send("Seu inventário está vazio. Passe na !loja!")
        return
    linhas = [f"**Inventário de {ctx.author.display_name}:**"]
    for item_id, quantidade in itens.items():
        linhas.append(f"- {CATALOGO[item_id][0]} x{quantidade}")
    await ctx.send("\n".join(linhas))


@bot.command()
async def saldo(ctx):
    await ctx.send(f"Você tem {loja.saldo(ctx.author.id)} moedas.")


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN não configurado")
    bot.run(token)
