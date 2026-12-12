"""RPG-STORE-BOT: loja de RPG para Discord.

Dois jeitos de usar:
    /loja        menu interativo com botões de compra (recomendado)
    !loja        catálogo em texto, com !comprar/!vender/!inventario/!saldo

A lógica de saldo/inventário mora em loja.py (SQLite); aqui ficam só
os comandos e a interface do Discord.
"""

import os

import discord
from discord import app_commands
from discord.ext import commands

from loja import CATALOGO, Loja

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
loja = Loja()


def embed_loja(jogador_id):
    """Cartão visual da loja: catálogo e saldo de quem abriu."""
    embed = discord.Embed(
        title="🏪 Loja do Reino",
        description="Clique num item para comprar. A loja recompra por metade do preço.",
        color=discord.Color.gold(),
    )
    for item_id, (nome, preco, preco_venda, _imagem) in CATALOGO.items():
        embed.add_field(
            name=f"{item_id}. {nome}",
            value=f"**{preco}** moedas · venda: {preco_venda}",
            inline=True,
        )
    embed.set_footer(text=f"Seu saldo: {loja.saldo(jogador_id)} moedas")
    return embed


class MenuLoja(discord.ui.View):
    """Botões de compra, um por item do catálogo."""

    def __init__(self):
        super().__init__(timeout=180)
        for item_id, (nome, preco, _venda, _imagem) in CATALOGO.items():
            botao = discord.ui.Button(
                label=f"{nome} · {preco}",
                style=discord.ButtonStyle.primary,
                custom_id=f"comprar_{item_id}",
            )
            botao.callback = self._criar_callback(item_id)
            self.add_item(botao)

    def _criar_callback(self, item_id):
        async def callback(interaction: discord.Interaction):
            sucesso, mensagem = loja.comprar(interaction.user.id, item_id)
            if sucesso:
                imagem = CATALOGO[item_id][3]
                await interaction.response.send_message(
                    mensagem, file=discord.File(imagem), ephemeral=True
                )
            else:
                await interaction.response.send_message(mensagem, ephemeral=True)

        return callback


@bot.event
async def on_ready():
    # Registra o comando /loja no Discord.
    await bot.tree.sync()
    print(f"Conectado como {bot.user}")


@bot.tree.command(name="loja", description="Abre o menu interativo da loja")
async def loja_interativa(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=embed_loja(interaction.user.id), view=MenuLoja()
    )


@bot.command()
async def ping(ctx):
    await ctx.send("pong")


@bot.command(name="loja")
async def mostrar_loja(ctx):
    await ctx.send(embed=embed_loja(ctx.author.id), view=MenuLoja())


@bot.command()
async def comprar(ctx, item_id: int):
    sucesso, mensagem = loja.comprar(ctx.author.id, item_id)
    if sucesso and item_id in CATALOGO:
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
    embed = discord.Embed(
        title=f"🎒 Inventário de {ctx.author.display_name}",
        color=discord.Color.blurple(),
    )
    if not itens:
        embed.description = "Seu inventário está vazio. Passe na /loja!"
    else:
        for item_id, quantidade in itens.items():
            embed.add_field(
                name=CATALOGO[item_id][0], value=f"x{quantidade}", inline=True
            )
    embed.set_footer(text=f"Saldo: {loja.saldo(ctx.author.id)} moedas")
    await ctx.send(embed=embed)


@bot.command()
async def saldo(ctx):
    await ctx.send(f"💰 Você tem **{loja.saldo(ctx.author.id)}** moedas.")


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN não configurado")
    bot.run(token)
