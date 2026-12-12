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

from loja import ATRIBUTOS, CATALOGO, Loja, atualizar_status, perfil, rolar, usar_pocao, zerar_dinheiro

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
loja = Loja()


def embed_loja(jogador_id):
    """Cartão visual da loja: catálogo e saldo de quem abriu."""
    embed = discord.Embed(
        title="Loja do Reino",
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
        title=f"Inventário de {ctx.author.display_name}",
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
    await ctx.send(f"Você tem **{loja.saldo(ctx.author.id)}** moedas.")


NOMES_ATRIBUTOS = {"forca": "Força", "defesa": "Defesa", "agilidade": "Agilidade",
                   "vida": "Vida", "mana": "Mana"}


def embed_perfil(usuario):
    """Ficha do jogador: status base + bônus dos itens."""
    embed = discord.Embed(title=f"Ficha de {usuario.display_name}", color=discord.Color.gold())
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


@bot.tree.command(name="rolar", description="Rola dados, opcionalmente somando um atributo")
@app_commands.describe(expressao="Ex.: 1d20, 2d6+3", atributo="Atributo que soma no resultado")
@app_commands.choices(atributo=[app_commands.Choice(name=a, value=a) for a in ATRIBUTOS])
async def rolar_slash(interaction: discord.Interaction, expressao: str,
                      atributo: app_commands.Choice[str] = None):
    bonus = perfil(loja, interaction.user.id)[atributo.value][2] if atributo else 0
    _ok, mensagem = rolar(expressao, bonus, nome_bonus=atributo.value if atributo else 'atributo')
    await interaction.response.send_message(mensagem)


@bot.command(name="rolar")
async def rolar_prefixo(ctx, expressao: str, atributo: str = None):
    bonus = perfil(loja, ctx.author.id)[atributo][2] if atributo in ATRIBUTOS else 0
    _ok, mensagem = rolar(expressao, bonus, nome_bonus=atributo or 'atributo')
    await ctx.send(mensagem)


# --- Menu principal ------------------------------------------------------
class MenuDados(discord.ui.View):
    """Botões de rolagem: um por tipo de dado comum de RPG."""

    def __init__(self):
        super().__init__(timeout=180)
        for lados in (4, 6, 8, 10, 12, 20, 100):
            botao = discord.ui.Button(label=f"1d{lados}", style=discord.ButtonStyle.primary)
            botao.callback = self._criar_callback(lados)
            self.add_item(botao)

    def _criar_callback(self, lados):
        async def callback(interaction: discord.Interaction):
            _ok, mensagem = rolar(f"1d{lados}")
            await interaction.response.send_message(mensagem)
        return callback


class ModalAtualizar(discord.ui.Modal, title="Atualizar atributo"):
    """Formulário do mestre: atributo, ID do jogador e novo valor."""

    atributo = discord.ui.TextInput(label="Atributo (forca, defesa, agilidade, vida, mana)")
    jogador_id = discord.ui.TextInput(label="ID do jogador")
    valor = discord.ui.TextInput(label="Novo valor")

    async def on_submit(self, interaction: discord.Interaction):
        try:
            mensagem = atualizar_status(loja, int(self.jogador_id.value),
                                        self.atributo.value.strip().lower(), int(self.valor.value))
        except ValueError:
            mensagem = "ID do jogador e valor precisam ser números."
        await interaction.response.send_message(mensagem, ephemeral=True)


class MenuPrincipal(discord.ui.View):
    """Menu inicial do Store Dice Bot."""

    def __init__(self):
        super().__init__(timeout=180)

    @discord.ui.button(label="Loja", style=discord.ButtonStyle.success)
    async def botao_loja(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            embed=embed_loja(interaction.user.id), view=MenuLoja(), ephemeral=True)

    @discord.ui.button(label="Rolamento de Dados", style=discord.ButtonStyle.primary)
    async def botao_dados(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(title="Rolamento de Dados",
                              description="Escolha o dado. Para somar atributo, use /rolar 1d20 forca.")
        await interaction.response.send_message(embed=embed, view=MenuDados(), ephemeral=True)

    @discord.ui.button(label="Perfil", style=discord.ButtonStyle.secondary)
    async def botao_perfil(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(embed=embed_perfil(interaction.user), ephemeral=True)

    @discord.ui.button(label="Zerar saldo", style=discord.ButtonStyle.secondary)
    async def botao_zerar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            "Tem certeza? Seu saldo vai para 0 moedas.", view=ConfirmarZerar(), ephemeral=True)

    @discord.ui.button(label="Atualizar atributo", style=discord.ButtonStyle.danger)
    async def botao_atualizar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                "Só o mestre (administrador do servidor) pode atualizar atributos.", ephemeral=True)
            return
        await interaction.response.send_modal(ModalAtualizar())


def embed_menu():
    embed = discord.Embed(
        title="Store Dice Bot",
        description="Loja, dados e ficha de jogador em um só lugar. Escolha uma opção abaixo.")
    embed.add_field(name="Loja", value="Comprar itens com botões", inline=True)
    embed.add_field(name="Rolamento de Dados", value="1d4 até 1d100", inline=True)
    embed.add_field(name="Perfil", value="Sua ficha de status", inline=True)
    embed.add_field(name="Atualizar atributo", value="Somente o mestre", inline=True)
    return embed


@bot.tree.command(name="menu", description="Abre o menu principal do Store Dice Bot")
async def menu_slash(interaction: discord.Interaction):
    await interaction.response.send_message(embed=embed_menu(), view=MenuPrincipal())


@bot.command(name="menu")
async def menu_prefixo(ctx):
    await ctx.send(embed=embed_menu(), view=MenuPrincipal())


class ConfirmarZerar(discord.ui.View):
    """Confirmação antes de zerar o saldo, para não apagar sem querer."""

    def __init__(self):
        super().__init__(timeout=60)

    @discord.ui.button(label="Confirmar: zerar meu saldo", style=discord.ButtonStyle.danger)
    async def confirmar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            zerar_dinheiro(loja, interaction.user.id), ephemeral=True)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancelar(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Cancelado, saldo mantido.", ephemeral=True)


@bot.tree.command(name="zerar", description="Zera seu saldo para começar uma sessão do zero")
async def zerar_slash(interaction: discord.Interaction):
    await interaction.response.send_message(
        "Tem certeza? Seu saldo vai para 0 moedas.", view=ConfirmarZerar(), ephemeral=True)


@bot.command(name="zerar")
async def zerar_prefixo(ctx):
    await ctx.send("Tem certeza? Seu saldo vai para 0 moedas.", view=ConfirmarZerar())


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN não configurado")
    bot.run(token)
