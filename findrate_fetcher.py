import asyncio
import requests
from bs4 import BeautifulSoup
import random
import json

# ---------------------------------------------------------
# Redis Client or Mock
# ---------------------------------------------------------
try:
    from src.redis_client import redis_client
except:
    class MockRedis:
        async def hset(self, *a, **k): print("[Mock] hset:", a, k)
        async def zadd(self, *a, **k): print("[Mock] zadd:", a, k)
        async def publish(self, *a, **k): print("[Mock] publish:", a, k)
        async def xadd(self, *a, **k): print("[Mock] xadd:", a, k)
        async def expire(self, *a, **k): pass
    redis_client = MockRedis()


# ---------------------------------------------------------
# Currency Sources
# ---------------------------------------------------------
currencies = {
    'USD': 'https://www.findrate.tw/USD/',
    'JPY': 'https://www.findrate.tw/JPY/',
    'CNY': 'https://www.findrate.tw/CNY/',
    'EUR': 'https://www.findrate.tw/EUR/',
    'GBP': 'https://www.findrate.tw/GBP/'
}

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Edge/120 Safari/537.36'
]

# ---------------------------------------------------------
# ⭐ Redis Save Function：含趨勢快取
# ---------------------------------------------------------
async def save_rate(bank, currency, buy, sell):
    key_hash = f"fx:FR:{currency}:{bank}"
    key_buy = f"rates:{currency}:buy"
    key_sell = f"rates:{currency}:sell"
    key_stream = f"fx_stream:{currency}"

    # 1️⃣ 先從 Redis 撈舊資料（包含舊匯率 & 舊趨勢）
    old = await redis_client.hgetall(key_hash)  # 可能是 {}（第一次）

    prev_buy = None
    prev_sell = None
    prev_trend_buy = old.get("trend_buy", "same")
    prev_trend_sell = old.get("trend_sell", "same")

    if "buy" in old:
        try:
            prev_buy = float(old["buy"])
        except:
            prev_buy = None

    if "sell" in old:
        try:
            prev_sell = float(old["sell"])
        except:
            prev_sell = None

    # 2️⃣ 計算這次的趨勢（漲/跌/沿用）
    # 買入匯率（銀行跟你買外幣，越高越好）
    if prev_buy is None:
        trend_buy = "same"   # 第一次沒有基準
    elif buy > prev_buy:
        trend_buy = "up"
    elif buy < prev_buy:
        trend_buy = "down"
    else:
        trend_buy = prev_trend_buy  # ⭐ 匯率沒變 → 保留上一個箭頭

    # 賣出匯率（銀行賣你外幣，越低越好）
    if prev_sell is None:
        trend_sell = "same"
    elif sell < prev_sell:
        trend_sell = "up"      # 對使用者來說「更低更好」，你可以反過來定義
    elif sell > prev_sell:
        trend_sell = "down"
    else:
        trend_sell = prev_trend_sell

    # 3️⃣ 寫回 Redis Hash（匯率 + 趨勢 一起存）
    await redis_client.hset(key_hash, mapping={
        "buy": buy,
        "sell": sell,
        "trend_buy": trend_buy,
        "trend_sell": trend_sell,
    })
    await redis_client.expire(key_hash, 300)

    # 4️⃣ 排行榜 Sorted Set（只存分數）
    await redis_client.zadd(key_buy, {bank: buy})
    await redis_client.zadd(key_sell, {bank: sell})

    # 5️⃣ 歷史資料 Streams
    await redis_client.xadd(key_stream, {
        "bank": bank,
        "buy": buy,
        "sell": sell
    })

    # 6️⃣ Pub/Sub 推播給前端（把趨勢一起丟出去）
    await redis_client.publish("fx_updates", json.dumps({
        "bank": bank,
        "currency": currency,
        "buy": buy,
        "sell": sell,
        "trend_buy": trend_buy,
        "trend_sell": trend_sell,
    }))

# ---------------------------------------------------------
# ⭐ 找「現鈔買入／現鈔賣出」表格（最穩定方式）
# ---------------------------------------------------------
def find_cash_table(soup):
    tables = soup.find_all("table")

    for t in tables:
        text = t.get_text()

        # 必須同時含有「現鈔買入」「現鈔賣出」
        if "現鈔買入" in text and "現鈔賣出" in text:
            return t
    
    return None  # 找不到就回頭處理


# ---------------------------------------------------------
# ⭐ Parse 現鈔匯率表格
# ---------------------------------------------------------
def extract_cash_rates(table):
    ths = table.find_all("th")
    headers = [th.get_text(strip=True) for th in ths]

    try:
        idx_bank = headers.index("銀行名稱")
        idx_buy = headers.index("現鈔買入")
        idx_sell = headers.index("現鈔賣出")
    except ValueError:
        print("⚠ 無法找到現鈔欄位：", headers)
        return []

    records = []

    for row in table.find_all("tr"):
        cols = row.find_all("td")
        if len(cols) <= idx_sell:
            continue

        bank = cols[idx_bank].get_text(strip=True)
        buy_str = cols[idx_buy].get_text(strip=True)
        sell_str = cols[idx_sell].get_text(strip=True)

        # 空資料跳過
        if "--" in buy_str or "--" in sell_str:
            continue

        try:
            buy = float(buy_str)
            sell = float(sell_str)
        except:
            continue

        records.append((bank, buy, sell))

    return records


# ---------------------------------------------------------
# ⭐ Fetch Currency (Main)
# ---------------------------------------------------------
async def fetch_currency(currency, url):
    print(f"📡 正在抓取 {currency}")

    # ✨ 每次爬之前，都把該幣別排行榜清空
    await redis_client.delete(f"rates:{currency}:buy")
    await redis_client.delete(f"rates:{currency}:sell")

    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Referer": "https://www.findrate.tw/",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.7"
    }

    response = requests.get(url, headers=headers, timeout=10)
    response.encoding = "utf-8"

    soup = BeautifulSoup(response.text, "html.parser")

    # 找正確的【現鈔匯率】表格
    table = find_cash_table(soup)
    if not table:
        print(f"❌ 找不到現鈔匯率表格（{currency}）")
        return

    # 取得資料
    records = extract_cash_rates(table)
    print(f"📈 {currency} 找到 {len(records)} 筆資料")

    # 寫入 Redis
    for bank, buy, sell in records:
        await save_rate(bank, currency, buy, sell)


# ---------------------------------------------------------
# ⭐ Loop Runner
# ---------------------------------------------------------
async def run_findrate():
    print("🚀 FindRate 爬蟲啟動（每 60 秒更新）")
    while True:
        for c, url in currencies.items():
            await fetch_currency(c, url)
            await asyncio.sleep(1)
        await asyncio.sleep(60)


# ---------------------------------------------------------
# Run Main
# ---------------------------------------------------------
if __name__ == "__main__":
    asyncio.run(run_findrate())
