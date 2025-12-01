from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from src.redis_client import redis_client
import json
import asyncio
import os

app = FastAPI()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "src", "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def root():
    return {"msg": "FX Ranking System running"}


# ---------------------------------------------------------
# ⭐ 首次資料 API：從 Redis Sorted Set 取得排行榜 + 漲跌
# ---------------------------------------------------------
@app.get("/api/rates")
async def api_rates():
    currencies = ["USD", "JPY", "CNY", "EUR", "GBP"]
    result = {}

    for curr in currencies:
        buy_key = f"rates:{curr}:buy"
        sell_key = f"rates:{curr}:sell"

        # 買入：高到低
        buy_data = await redis_client.zrevrange(buy_key, 0, -1, withscores=True)
        # 賣出：低到高
        sell_data = await redis_client.zrange(sell_key, 0, -1, withscores=True)

        buy_list = []
        for bank, rate in buy_data:
            prev_str = await redis_client.get(f"fx:prev_buy:{curr}:{bank}")
            trend = "same"
            if prev_str is not None:
                try:
                    prev_val = float(prev_str)
                    if rate > prev_val:
                        trend = "up"
                    elif rate < prev_val:
                        trend = "down"
                except:
                    pass

            buy_list.append({
                "bank": bank,
                "rate": rate,
                "trend": trend
            })

        sell_list = []
        for bank, rate in sell_data:
            prev_str = await redis_client.get(f"fx:prev_sell:{curr}:{bank}")
            trend = "same"
            if prev_str is not None:
                try:
                    prev_val = float(prev_str)
                    if rate > prev_val:
                        trend = "up"
                    elif rate < prev_val:
                        trend = "down"
                except:
                    pass

            sell_list.append({
                "bank": bank,
                "rate": rate,
                "trend": trend
            })

        result[curr] = {
            "buy": buy_list,
            "sell": sell_list
        }

    return result


# ---------------------------------------------------------
# ⭐ WebSocket：把 Redis Pub/Sub 的即時更新推給前端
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
