import discord
from discord import app_commands
from discord.ext import commands

from src.database import db
from src.config import TELEGRAM_SOURCES, ELLEN_AVATAR_URL
from src.utils import create_custom_embed

class Admin(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    ########################################
    ##### COMMANDS SECTION BEGINS HERE #####
    ########################################

    @commands.hybrid_command(name="setup-telegram", description="[Admin] Cấu hình kênh này nhận tin từ nguồn Telegram")
    @app_commands.describe(source_key="Mã nguồn (nens, hiragara, seele)")
    @commands.has_permissions(administrator=True)
    async def setup_channel(self, ctx, source_key: str = None):
        if not source_key:
            sources = ", ".join([f"`{k}`" for k in TELEGRAM_SOURCES.keys()])
            await ctx.send(f"⚠️ Vui lòng chọn nguồn. Các nguồn hiện có: {sources}")
            return

        source_info = TELEGRAM_SOURCES.get(source_key)
        if not source_info:
            await ctx.send("❌ Nguồn không tồn tại.")
            return

        if not source_info['tele_id']:
            await ctx.send("❌ Nguồn này chưa được cấu hình ID trong .env")
            return

        await db.set_mapping(ctx.channel.id, source_key, source_info['tele_id'])
        
        embed = create_custom_embed(
            title="✅ Setup Thành Công",
            description=f"Kênh này sẽ nhận tin từ: **{source_info['name']}**",
            color=0x00ff00, # green
            thumbnail=source_info['icon_url']
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="remove-telegram", description="[Admin] Hủy nhận tin tự động ở kênh hiện tại")
    @commands.has_permissions(administrator=True)
    async def remove_channel(self, ctx):
        is_deleted = await db.remove_mapping(ctx.channel.id)
        
        if is_deleted:
            embed = create_custom_embed(
                title="✅ Đã hủy đăng ký",
                description="Kênh này sẽ **không còn nhận tin nhắn** tự động nữa.",
                color=0xff0000, # red
                thumbnail=ELLEN_AVATAR_URL
            )
            await ctx.send(embed=embed)
        else:
            await ctx.send("⚠️ Kênh này chưa được setup nguồn nào cả.")

    @commands.hybrid_command(name="synctree", description="[Admin] Đồng bộ slash commands lên Discord")
    @commands.has_permissions(administrator=True)
    async def sync_tree(self, ctx):
        await ctx.defer()
        try:
            synced = await self.bot.tree.sync()
            embed = create_custom_embed(
                title="✅ Tree Sync Hoàn Tất",
                description=f"Đã đồng bộ **{len(synced)}** slash commands lên Discord.\n\nSlash commands sẽ xuất hiện sau vài giây.",
                color=0x00ff00
            )
            await ctx.send(embed=embed)
        except Exception as e:
            embed = create_custom_embed(
                title="❌ Lỗi Sync Tree",
                description=f"Không thể đồng bộ: {str(e)}",
                color=0xff0000
            )
            await ctx.send(embed=embed)

    @commands.hybrid_command(name="set-ping-whitelist", description="[Admin] Thêm người dùng vào whitelist ping")
    @app_commands.describe(user="Người dùng được phép ping")
    @commands.has_permissions(administrator=True)
    async def set_ping_whitelist(self, ctx, user: discord.Member):
        if not ctx.guild:
            await ctx.send("❌ Lệnh này chỉ có thể sử dụng trong server.")
            return

        await db.add_ping_whitelist(ctx.guild.id, user.id)
        await ctx.send(f"✅ Đã thêm {user.mention} vào whitelist ping của server.")

    @commands.hybrid_command(name="remove-ping-whitelist", description="[Admin] Xóa người dùng khỏi whitelist ping")
    @app_commands.describe(user="Người dùng bị xóa khỏi whitelist ping")
    @commands.has_permissions(administrator=True)
    async def remove_ping_whitelist(self, ctx, user: discord.Member):
        if not ctx.guild:
            await ctx.send("❌ Lệnh này chỉ có thể sử dụng trong server.")
            return

        await db.remove_ping_whitelist(ctx.guild.id, user.id)
        await ctx.send(f"✅ Đã xóa {user.mention} khỏi whitelist ping của server.")

async def setup(bot):
    await bot.add_cog(Admin(bot))