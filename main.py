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

# ================================
# ⭐ Consumer：從 Queue 消費資料
# ================================
async def save_rate(bank, currency, buy, sell):
    key_hash = f"fx:FR:{currency}:{bank}"
    key_buy = f"rates:{currency}:buy"
    key_sell = f"rates:{currency}:sell"
    key_stream = f"fx_stream:{currency}"

    old = await redis_client.hgetall(key_hash)

    # 舊資料
    prev_buy = float(old.get("buy", buy))
    prev_sell = float(old.get("sell", sell))
    prev_trend_buy = old.get("trend_buy", "same")
    prev_trend_sell = old.get("trend_sell", "same")

    # 趨勢（買入越大越好）
    if buy > prev_buy: trend_buy = "up"
    elif buy < prev_buy: trend_buy = "down"
    else: trend_buy = prev_trend_buy

    # 趨勢（賣出越小越好）
    if sell < prev_sell: trend_sell = "up"
    elif sell > prev_sell: trend_sell = "down"
    else: trend_sell = prev_trend_sell

    # Hash：存完整資料
    await redis_client.hset(key_hash, mapping={
        "buy": buy,
        "sell": sell,
        "trend_buy": trend_buy,
        "trend_sell": trend_sell
    })

    # 排行榜
    await redis_client.zadd(key_buy, {bank: buy})
    await redis_client.zadd(key_sell, {bank: sell})

    # Redis Stream（歷史）
    await redis_client.xadd(key_stream, {
        "bank": bank, "buy": buy, "sell": sell
    })

    # PubSub：推播前端
    await redis_client.publish("fx_updates", json.dumps({
        "bank": bank,
        "currency": currency,
        "buy": buy,
        "sell": sell,
        "trend_buy": trend_buy,
        "trend_sell": trend_sell
    }))

# 消費者：BRPOP queue
async def consume_queue():
    print("🎯 Queue Consumer 已啟動")
    while True:
        _, raw = await redis_client.brpop("fx_queue", timeout=0)
        data = json.loads(raw)
        await save_rate(**data)

asyncio.create_task(consume_queue())

# ================================
# 首次資料
# ================================
@app.get("/api/rates")
async def api_rates():
    currencies = ["USD", "JPY", "CNY", "EUR", "GBP"]
    result = {}

    for cur in currencies:
        buy = await redis_client.zrevrange(f"rates:{cur}:buy", 0, -1, withscores=True)
        sell = await redis_client.zrange(f"rates:{cur}:sell", 0, -1, withscores=True)

        buys = []
        sells = []
        for bank, rate in buy:
            h = f"fx:FR:{cur}:{bank}"
            trend = await redis_client.hget(h, "trend_buy") or "same"
            buys.append({"bank": bank, "rate": rate, "trend": trend})

        for bank, rate in sell:
            h = f"fx:FR:{cur}:{bank}"
            trend = await redis_client.hget(h, "trend_sell") or "same"
            sells.append({"bank": bank, "rate": rate, "trend": trend})

        result[cur] = {"buy": buys, "sell": sells}

    return result

# ================================
# Aggregation：總平均
# ================================
@app.get("/api/summary")
async def summary():
    currs = ["USD", "JPY", "CNY", "EUR", "GBP"]
    res = {}

    for c in currs:
        buy = await redis_client.zrange(f"rates:{c}:buy", 0, -1, withscores=True)
        sell = await redis_client.zrange(f"rates:{c}:sell", 0, -1, withscores=True)

        buys = [r for _, r in buy]
        sells = [r for _, r in sell]

        def calc(arr):
            if not arr: return {}

            arr_s = sorted(arr)
            return {
                "min": arr_s[0],
                "max": arr_s[-1],
                "avg": round(sum(arr) / len(arr), 5),
                "avg_low5": round(sum(arr_s[:5]) / min(len(arr_s), 5), 5)
            }

        res[c] = {
            "buy": calc(buys),
            "sell": calc(sells)
        }

    return res

# ================================
# WebSocket
# ================================
@app.websocket("/ws/rates")
async def ws_rates(ws: WebSocket):
    await ws.accept()
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("fx_updates")

    try:
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
            if msg:
                await ws.send_json(json.loads(msg["data"]))
    except:
        pass
