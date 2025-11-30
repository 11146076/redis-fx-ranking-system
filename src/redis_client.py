import redis

def get_redis_client():
    try:
        client = redis.Redis(
            host="localhost",
            port=6379,
            db=0,
            decode_responses=True
        )
        client.ping()  # 測試連線
        print("Redis connected!")
        return client
    except Exception as e:
        print("Redis connection failed:", e)
        raise

redis_client = get_redis_client()
