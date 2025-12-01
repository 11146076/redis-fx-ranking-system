"""FastAPI 主應用"""
import json
import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse

from config import config
from redis_client import redis_client
from services.rate_service import rate_service
from services.fetcher_service import fetcher_service

# 消費者任務
async def consume_queue():
    print("🔄 佇列消費者啟動")
    
    while True:
        try:
            _, raw = await redis_client.brpop("fx_queue", timeout=0)
            data = json.loads(raw)
            await rate_service.save_rate(**data)
        
        except Exception as e:
            print(f"❌ 消費佇列錯誤: {e}")
            await asyncio.sleep(1)

@asynccontextmanager
async def lifespan(app: FastAPI):

    await redis_client.connect()
    print("✓ Redis 連線成功")
    
    asyncio.create_task(consume_queue())
    asyncio.create_task(fetcher_service.run_fetcher())
    
    yield
    
    await redis_client.close()
    print("✓ Redis 連線關閉")

app = FastAPI(
    title="外幣匯率監控系統",
    description="即時外幣匯率排行與分析",
    version="2.0.0",
    lifespan=lifespan
)

# 正確的 static 目錄
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
STATIC_DIR = os.path.join(ROOT_DIR, "static")

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ==================== API ====================

@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

@app.get("/api/rates")
async def get_rates():
    all_rates = await rate_service.get_all_rates()
    return {cur: all_rates[cur].model_dump() for cur in all_rates}

@app.get("/api/rates/{currency}")
async def get_currency_rates(currency: str):
    if currency not in config.CURRENCIES:
        return {"error": "不支援的幣別"}
    rates = await rate_service.get_rates(currency)
    return rates.model_dump()

@app.get("/api/summary")
async def get_summary():
    return await rate_service.get_summary()


@app.websocket("/ws/rates")
async def websocket_rates(websocket: WebSocket):
    await websocket.accept()

    pubsub = redis_client.pubsub()
    await pubsub.subscribe("fx_updates")

    try:
        print("✓ WebSocket 客戶端已連線")
        
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if msg and msg["data"]:
                await websocket.send_json(json.loads(msg["data"]))

    except WebSocketDisconnect:
        print("✓ WebSocket 客戶端已斷線")

    except Exception as e:
        print(f"❌ WebSocket 錯誤: {e}")

    finally:
        await pubsub.unsubscribe("fx_updates")
        await pubsub.close()


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "redis": "connected" if redis_client._client else "disconnected"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
