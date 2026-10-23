import asyncio
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi

from src.config import MONGO_URI

class Database:
    def __init__(self):
        uri = MONGO_URI
        self.client = MongoClient(uri, server_api=ServerApi('1'))
        self.db = self.client['discord_bot_db']
        self.collection = self.db['channel_mappings']
        self.sticky_collection = self.db['sticky_messages']
        self.ping_whitelist_collection = self.db['ping_whitelists']
        
        try:
            self.client.admin.command('ping')
            print("✅ MongoDB Connected!")
        except Exception as e:
            print(f"❌ MongoDB Connection Failed: {e}")

    async def get_source_by_discord_id(self, discord_id):
        doc = await asyncio.to_thread(self.collection.find_one, {"discord_id": discord_id})
        return doc['source_key'] if doc else None

    async def get_discord_channels_by_tele_id(self, tele_id):
        cursor = self.collection.find({"tele_id": tele_id})
        docs = await asyncio.to_thread(lambda: list(cursor))
        return [doc['discord_id'] for doc in docs]

    async def set_mapping(self, discord_id, source_key, tele_id):
        data = {
            "discord_id": discord_id,
            "source_key": source_key,
            "tele_id": tele_id
        }
        await asyncio.to_thread(
            self.collection.update_one,
            {"discord_id": discord_id},
            {"$set": data},
            upsert=True
        )

    async def remove_mapping(self, discord_id):
            result = await asyncio.to_thread(self.collection.delete_one, {"discord_id": discord_id})
            return result.deleted_count > 0

    async def get_sticky_message(self, channel_id):
        return await asyncio.to_thread(
            self.sticky_collection.find_one,
            {"channel_id": channel_id}
        )

    async def set_sticky_message(self, channel_id, message_id, message_type, content=None, embed=None):
        data = {
            "channel_id": channel_id,
            "message_id": message_id,
            "message_type": message_type,
            "content": content,
            "embed": embed
        }
        await asyncio.to_thread(
            self.sticky_collection.update_one,
            {"channel_id": channel_id},
            {"$set": data},
            upsert=True
        )

    async def remove_sticky_message(self, channel_id):
        result = await asyncio.to_thread(
            self.sticky_collection.delete_one,
            {"channel_id": channel_id}
        )
        return result.deleted_count > 0

    async def is_ping_whitelisted(self, server_id, user_id):
        document = await asyncio.to_thread(
            self.ping_whitelist_collection.find_one,
            {"server_id": server_id, "user_ids": user_id}
        )
        return document is not None

    async def get_ping_whitelist(self, server_id):
        document = await asyncio.to_thread(
            self.ping_whitelist_collection.find_one,
            {"server_id": server_id},
            {"_id": 0, "user_ids": 1}
        )
        return document.get("user_ids", []) if document else []

    async def add_ping_whitelist(self, server_id, user_id):
        await asyncio.to_thread(
            self.ping_whitelist_collection.update_one,
            {"server_id": server_id},
            {"$addToSet": {"user_ids": user_id}},
            upsert=True
        )

    async def remove_ping_whitelist(self, server_id, user_id):
        await asyncio.to_thread(
            self.ping_whitelist_collection.update_one,
            {"server_id": server_id},
            {"$pull": {"user_ids": user_id}},
        )

db = Database()