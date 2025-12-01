from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from src.redis_client import redis_client
import json
import asyncio
import os

app = FastAPI()

# 正確計算 static 路徑
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "src", "static")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def root():
    return {"msg": "FX Ranking System running"}


# ---------------------------------------------------------
# ⭐ 首次資料 API：從 Redis Sorted Set 取得排行榜
# ---------------------------------------------------------
@app.get("/api/rates")
async def api_rates():
    currencies = ["USD", "JPY", "CNY", "EUR", "GBP"]
    result = {}

    latest_time = 0

    for curr in currencies:
        buy_key = f"rates:{curr}:buy"
        sell_key = f"rates:{curr}:sell"

        buy = await redis_client.zrevrange(buy_key, 0, -1, withscores=True)
        sell = await redis_client.zrange(sell_key, 0, -1, withscores=True)

        result[curr] = {
            "buy": [{"bank": b, "rate": r} for b, r in buy],
            "sell": [{"bank": b, "rate": r} for b, r in sell]
        }

        # ⭐ 找出每個 hash 的更新時間
        for bank, rate in buy:
            key = f"fx:FR:{curr}:{bank}"
            ts = await redis_client.hget(key, "last_updated")
            if ts:
                latest_time = max(latest_time, int(ts))

    return {
        "rates": result,
        "updated": latest_time
    }


# ---------------------------------------------------------
# ⭐ 歷史資料 API：從 Redis Streams 撈歷史紀錄
# ---------------------------------------------------------
@app.get("/api/history/{currency}")
async def api_history(currency: str):
    stream_key = f"fx_stream:{currency}"
    data = await redis_client.xrevrange(stream_key, count=100)

    history = []
    for entry_id, fields in data:
        history.append(fields)

    return {"currency": currency, "history": history}


# ---------------------------------------------------------
# ⭐ WebSocket：收到 Redis Pub/Sub 更新 → 推給前端
# ---------------------------------------------------------
@app.websocket("/ws/rates")
async def ws_rates(websocket: WebSocket):
    await websocket.accept()
    print("🔌 Client connected")

    pubsub = redis_client.pubsub()
    await pubsub.subscribe("fx_updates")

    try:
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
            if msg:
                await websocket.send_json(json.loads(msg["data"]))
            await asyncio.sleep(0.01)

    except WebSocketDisconnect:
        print("❌ WebSocket disconnected")

    finally:
        await pubsub.unsubscribe("fx_updates")
        await pubsub.close()
