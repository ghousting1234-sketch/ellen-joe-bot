import asyncio
import discord
import secrets
from typing import Optional
from discord import app_commands
from discord.ext import commands

from src.database import db
from src.utils import create_custom_embed
from src.version import __version__
from src.config import ELLEN_AVATAR_URL, STATUS_PROFILES

class Utility(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _parse_role_color(self, color_value) -> discord.Color:
        return discord.Color(int(str(color_value)[1:], 16))

    def _get_reward_role_name(self, profile: dict) -> str:
        role_config = profile["role"]
        return role_config["name"]

    def _find_reward_role(self, guild: discord.Guild, profile: dict):
        role_name = self._get_reward_role_name(profile)
        return discord.utils.get(guild.roles, name=role_name)

    async def _ensure_reward_role(self, ctx, profile: dict):
        if not ctx.guild:
            return None

        role = self._find_reward_role(ctx.guild, profile)
        if role:
            return role

        role_name = self._get_reward_role_name(profile)
        role_color = self._parse_role_color(profile["role"]["color"])

        try:
            return await ctx.guild.create_role(
                name=role_name,
                color=role_color,
                reason=f"Tạo role tự động cho {role_name}",
            )
        except discord.Forbidden:
            await ctx.send(f"⚠️ Bot không đủ quyền để tạo role {role_name}.")
        except discord.HTTPException:
            await ctx.send(f"⚠️ Không thể tạo role {role_name} lúc này.")

        return None

    def _build_status_comment(self, percent: float, profile: dict) -> tuple[str, str]:
        if percent == 0:
            return profile["zero_message"]
        if percent < 25:
            return profile["low_message"]
        if percent < 50:
            return profile["mid_message"]
        if percent < 75:
            return profile["high_message"]
        if percent < 100:
            return profile["near_max_message"]
        return profile["max_message"]

    async def _sync_reward_role(self, ctx, member: discord.Member, percent: float, profile: dict):
        if not ctx.guild:
            return

        role_name = self._get_reward_role_name(profile)

        if percent == 100:
            role = await self._ensure_reward_role(ctx, profile)
            if not role:
                return

            try:
                if role not in member.roles:
                    await member.add_roles(role, reason=f'{role_name} check đạt 100%')
            except discord.Forbidden:
                await ctx.send(f'⚠️ Bot không đủ quyền để chỉnh role {role_name}.')
            except discord.HTTPException:
                await ctx.send(f'⚠️ Không thể cập nhật role {role_name} lúc này.')
            return

        if percent == 0:
            role = self._find_reward_role(ctx.guild, profile)
            if not role:
                return

            try:
                if role in member.roles:
                    await member.remove_roles(role, reason=f'{role_name} check đạt 0%')
            except discord.Forbidden:
                await ctx.send(f'⚠️ Bot không đủ quyền để chỉnh role {role_name}.')
            except discord.HTTPException:
                await ctx.send(f'⚠️ Không thể cập nhật role {role_name} lúc này.')

    async def _run_status_check(self, ctx, profile_key: str, member: Optional[discord.Member] = None):
        profile = STATUS_PROFILES[profile_key]
        target = member or ctx.author

        # manipulate the result to let member to get the role easily
        manipulate_percent = secrets.randbelow(200)
        if manipulate_percent == 199:
            percent = 100.0
        elif manipulate_percent == 0:
            percent = 0.0
        else:
            percent = secrets.randbelow(10001) / 100

        comment = self._build_status_comment(percent, profile)
        value_label = profile["value_label"]
        is_self_check = target.id == ctx.author.id
        footer_text = profile["footers"]["self"] if is_self_check else profile["footers"]["other"]

        embed = create_custom_embed(
            title=f'{profile["title_prefix"]}: {target.name}',
            description=f'## Mức độ {value_label}: {percent:.2f}%\n{comment}',
            color=secrets.randbelow(0x1000000),
            footer_text=footer_text
        )

        if is_self_check:
            await self._sync_reward_role(ctx, target, percent, profile)
        await ctx.send(embed=embed)

    ########################################
    ##### COMMANDS SECTION BEGINS HERE #####
    ########################################

    @commands.hybrid_command(name="ping", description="Kiểm tra độ trễ kết nối của bot")
    async def ping(self, ctx):
        latency = round(self.bot.latency * 1000)
        
        embed = create_custom_embed(
            title="🦈 Shark Ping",
            description=f"Ping cái gì mà ping? Mau đưa **{latency} viên kẹo** đây 🍬🍭",
            color=0xff0000, # red
            thumbnail=ELLEN_AVATAR_URL
        )
        
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="version", aliases=['v'], description="Hiển thị phiên bản hiện tại của bot")
    async def version(self, ctx):
        embed = create_custom_embed(
            title="📋 Phiên bản hệ thống",
            description=f"Tôi đang chạy phiên bản **v{__version__}**",
            color=0xff0000, # red
            thumbnail=ELLEN_AVATAR_URL
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="show-ping-whitelist", description="Hiển thị danh sách whitelist ping")
    async def show_ping_whitelist(self, ctx):
        if not ctx.guild:
            await ctx.send("❌ Lệnh này chỉ có thể sử dụng trong server.")
            return

        user_ids = await db.get_ping_whitelist(ctx.guild.id)
        if not user_ids:
            description = "Whitelist ping hiện đang trống."
            fields = None
        else:
            description = f"Tổng số người dùng: **{len(user_ids)}**"
            fields = [
                {
                    "name": "Người dùng được phép ping",
                    "value": "\n".join(f"{index}. <@{user_id}> (`{user_id}`)" for index, user_id in enumerate(user_ids, 1)),
                    "inline": False,
                }
            ]

        embed = create_custom_embed(
            title="📋 Ping Whitelist",
            description=description,
            color=0x00ff00,
            fields=fields,
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="bel", description="Kiểm tra mức độ bel của bạn hoặc người khác")
    @app_commands.describe(member="Người muốn check mức độ bel")
    async def bel_check(self, ctx, member: Optional[discord.Member] = None):
        await self._run_status_check(ctx, "bel", member)

    @commands.hybrid_command(name="goon", description="Kiểm tra mức độ lọ của bạn hoặc người khác")
    @app_commands.describe(member="Người muốn check mức độ lọ")
    async def goon_check(self, ctx, member: Optional[discord.Member] = None):
        await self._run_status_check(ctx, "goon", member)

    @commands.hybrid_command(name="dam", description="Kiểm tra mức độ dâm của bạn hoặc người khác")
    @app_commands.describe(member="Người muốn check mức độ dâm")
    async def dam_check(self, ctx, member: Optional[discord.Member] = None):
        await self._run_status_check(ctx, "dam", member)

    @commands.hybrid_command(name="aura", description="Kiểm tra aura của bạn hoặc người khác")
    @app_commands.describe(member="Người muốn check aura")
    async def aura_check(self, ctx, member: Optional[discord.Member] = None):
        await self._run_status_check(ctx, "aura", member)

    @commands.hybrid_command(name="ngu", description="Kiểm tra độ ngu của bạn hoặc người khác")
    @app_commands.describe(member="Người muốn check độ ngu")
    async def ngu_check(self, ctx, member: Optional[discord.Member] = None):
        await self._run_status_check(ctx, "ngu", member)

    @commands.hybrid_command(name="spam-ping", description="Ping một người dùng nhiều lần")
    @app_commands.describe(
        user="Người dùng được ping",
        amount="Số lần ping, từ 1 đến 50",
        interval="Khoảng cách giữa các lần ping, từ 1.0 đến 10.0 giây",
    )
    async def spam_ping(self, ctx, user: discord.Member, amount: int = 5, interval: float = 1.5):
        if not ctx.guild:
            await ctx.send("❌ Lệnh này chỉ có thể sử dụng trong server.")
            return

        if not 1 <= amount <= 50:
            await ctx.send("❌ Số lần ping phải nằm trong khoảng từ 1 đến 50.")
            return

        if not 1.0 <= interval <= 10.0:
            await ctx.send("❌ Khoảng cách ping phải nằm trong khoảng từ 1.0 đến 10.0 giây.")
            return

        server_id = ctx.guild.id
        if not await db.is_ping_whitelisted(server_id, ctx.author.id):
            await ctx.send("❌ Bạn không nằm trong whitelist nên không thể sử dụng lệnh này.")
            return

        if not await db.is_ping_whitelisted(server_id, user.id):
            await ctx.send("❌ Người dùng này không nằm trong whitelist nên không thể bị ping.")
            return

        for ping_number in range(amount):
            await ctx.send(user.mention)
            if ping_number < amount - 1:
                await asyncio.sleep(interval)

    @spam_ping.error
    async def spam_ping_error(self, ctx, error):
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send("❌ Thiếu người dùng cần ping. Cách dùng: `>spam-ping @user [amount] [interval]`")
        elif isinstance(error, commands.BadArgument):
            await ctx.send("❌ Tham số không hợp lệ. `amount` phải là số nguyên và `interval` phải là số giây từ 1.0 đến 10.0.")
        else:
            await ctx.send("❌ Không thể thực hiện lệnh spam-ping. Vui lòng kiểm tra lại các tham số.")

async def setup(bot):
    await bot.add_cog(Utility(bot))