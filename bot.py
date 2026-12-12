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

from loja import ATRIBUTOS, CATALOGO, Loja, atualizar_status, perfil, usar_pocao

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


NOMES_ATRIBUTOS = {"forca": "💪 Força", "defesa": "🛡️ Defesa", "agilidade": "🏃 Agilidade",
                   "vida": "❤️ Vida", "mana": "🔮 Mana"}


def embed_perfil(usuario):
    """Ficha do jogador: status base + bônus dos itens."""
    embed = discord.Embed(title=f"📜 Ficha de {usuario.display_name}", color=discord.Color.gold())
    for atributo, (base, bonus, total) in perfil(loja, usuario.id).items():
        extra = f" ({base} + {bonus} dos itens)" if bonus else ""
        embed.add_field(name=NOMES_ATRIBUTOS[atributo], value=f"**{total}**{extra}", inline=True)
    embed.set_footer(text=f"Saldo: {loja.saldo(usuario.id)} moedas")
    return embed


@bot.tree.command(name="perfil", description="Mostra sua ficha de jogador")
async def perfil_slash(interaction: discord.Interaction):
    await interaction.response.send_message(embed=embed_perfil(interaction.user))


@bot.command(name="perfil")
async def perfil_prefixo(ctx):
    await ctx.send(embed=embed_perfil(ctx.author))


@bot.tree.command(name="update", description="Mestre: atualiza o status de um jogador (buff/debuff/nerf)")
@app_commands.describe(atributo="Atributo a atualizar", jogador="Jogador alvo", valor="Novo valor base")
@app_commands.choices(atributo=[app_commands.Choice(name=a, value=a) for a in ATRIBUTOS])
@app_commands.default_permissions(administrator=True)
async def update_status(interaction: discord.Interaction, atributo: app_commands.Choice[str],
                        jogador: discord.Member, valor: int):
    mensagem = atualizar_status(loja, jogador.id, atributo.value, valor)
    await interaction.response.send_message(f"{jogador.mention}: {mensagem}")


@bot.tree.command(name="usar", description="Usa uma poção do inventário")
@app_commands.describe(item="Poção a usar")
@app_commands.choices(item=[app_commands.Choice(name="Poção de Cura", value=2),
                            app_commands.Choice(name="Poção de Mana", value=5)])
async def usar(interaction: discord.Interaction, item: app_commands.Choice[int]):
    await interaction.response.send_message(usar_pocao(loja, interaction.user.id, item.value))


@bot.command(name="usar")
async def usar_prefixo(ctx, item_id: int):
    await ctx.send(usar_pocao(loja, ctx.author.id, item_id))


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN não configurado")
    bot.run(token)
