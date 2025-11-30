from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI
from src.redis_client import redis_client

app = FastAPI()

# 對，static 的路徑你已經 mount 好了
app.mount("/static", StaticFiles(directory="src/static"), name="static")


@app.get("/", response_class=HTMLResponse)
def home():
    with open("src/static/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/api/rates")
def get_rates():
    banks = ["MangoBank", "BananaBank", "AppleBank", "PeachBank", "CoconutBank", "TWBank"]
    currencies = ["USD", "EUR", "JPY", "HKD", "GBP"]

    result = {}

    for curr in currencies:
        result[curr] = []

        for b in banks:
            if b == "TWBank":  
                key = f"fx:{curr}"
            else:
                key = f"fx:{b}:{curr}"

            data = redis_client.hgetall(key)

            if data:
                result[curr].append({
                    "bank": b,
                    "buy": float(data.get("buy", 0)),
                    "sell": float(data.get("sell", 0))
                })

        result[curr].sort(key=lambda x: x["sell"])

    return result
