"""Redis 客戶端管理"""
import redis.asyncio as redis
from config import config

class RedisClient:
    """Redis 連線管理"""
    def __init__(self):
        self._client = None
    
    async def connect(self):
        """建立 Redis 連線"""
        if not self._client:
            self._client = redis.Redis(
                host=config.REDIS_HOST,
                port=config.REDIS_PORT,
                db=config.REDIS_DB,
                decode_responses=True
            )
        return self._client
    
    async def close(self):
        """關閉 Redis 連線"""
        if self._client:
            await self._client.close()
    
    def __getattr__(self, name):
        """代理所有 Redis 方法"""
        if self._client:
            return getattr(self._client, name)
        raise RuntimeError("Redis client not connected")

redis_client = RedisClient()