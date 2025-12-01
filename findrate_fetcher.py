import asyncio
import requests
from bs4 import BeautifulSoup
import random
import json

try:
    from src.redis_client import redis_client
except:
    class MockRedis:
        async def hset(self, *a, **k): print("[Mock] hset:", a, k)
        async def zadd(self, *a, **k): print("[Mock] zadd:", a, k)
        async def publish(self, *a, **k): print("[Mock] publish:", a, k)
        async def xadd(self, *a, **k): print("[Mock] xadd:", a, k)
        async def expire(self, *a, **k): pass
        async def get(self, *a, **k): return None
        async def set(self, *a, **k): pass
    redis_client = MockRedis()

currencies = {
    'USD': 'https://www.findrate.tw/USD/',
    'JPY': 'https://www.findrate.tw/JPY/',
    'CNY': 'https://www.findrate.tw/CNY/',
    'EUR': 'https://www.findrate.tw/EUR/',
    'GBP': 'https://www.findrate.tw/GBP/'
}

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
]


# ---------------------------------------------------------
# ⭐ 儲存一筆匯率 + 計算買入/賣出各自的漲跌
# ---------------------------------------------------------
async def save_rate(bank, currency, buy, sell):
    # Hash：存這家銀行的最新現鈔買入/賣出
    key_hash = f"fx:FR:{currency}:{bank}"
    await redis_client.hset(key_hash, mapping={
        "buy": buy,
        "sell": sell,
    })
    await redis_client.expire(key_hash, 300)  # 5 分鐘自動過期

    # 排行榜 Sorted Set
    key_buy = f"rates:{currency}:buy"
    key_sell = f"rates:{currency}:sell"
    await redis_client.zadd(key_buy, {bank: buy})   # 買入：高到低
    await redis_client.zadd(key_sell, {bank: sell}) # 賣出：低到高

    # ---- 漲跌比較（買入） ----
    latest_buy_key = f"fx:latest_buy:{currency}:{bank}"
    prev_buy_key   = f"fx:prev_buy:{currency}:{bank}"

    prev_buy_val = await redis_client.get(latest_buy_key)
    trend_buy = "same"

    if prev_buy_val is not None:
        try:
            prev_buy = float(prev_buy_val)
            if buy > prev_buy:
                trend_buy = "up"
            elif buy < prev_buy:
                trend_buy = "down"
        except:
            pass

        # 把舊的 latest 存成 prev
        await redis_client.set(prev_buy_key, prev_buy_val)

    # 更新最新買入
    await redis_client.set(latest_buy_key, buy)

    # ---- 漲跌比較（賣出） ----
    latest_sell_key = f"fx:latest_sell:{currency}:{bank}"
    prev_sell_key   = f"fx:prev_sell:{currency}:{bank}"

    prev_sell_val = await redis_client.get(latest_sell_key)
    trend_sell = "same"

    if prev_sell_val is not None:
        try:
            prev_sell = float(prev_sell_val)
            if sell > prev_sell:
                trend_sell = "up"
            elif sell < prev_sell:
                trend_sell = "down"
        except:
            pass

        await redis_client.set(prev_sell_key, prev_sell_val)

    await redis_client.set(latest_sell_key, sell)

    # Pub/Sub：把漲跌一起推給前端
    await redis_client.publish("fx_updates", json.dumps({
        "bank": bank,
        "currency": currency,
        "buy": buy,
        "sell": sell,
        "trend_buy": trend_buy,
        "trend_sell": trend_sell
    }))


# ---------------------------------------------------------
# ⭐ 爬蟲核心
# ---------------------------------------------------------
async def fetch_currency(currency_code, url):
    print(f"📡 正在抓取 {currency_code}")

    headers = {
        "User-Agent": random.choice(USER_AGENTS)
    }

    response = requests.get(url, headers=headers, timeout=10)
    response.encoding = "utf-8"
    soup = BeautifulSoup(response.text, "html.parser")

    # 找出真正的匯率表格
    tables = soup.find_all("table")
    target_table = None

    for t in tables:
        header_text = t.get_text()
        if "銀行名稱" in header_text and "現鈔買入" in header_text:
            target_table = t
            break

    if not target_table:
        print(f"❌ 找不到匯率表格（{currency_code}）")
        return

    # 自動偵測欄位 index
    ths = target_table.find_all("th")
    header_names = [th.get_text(strip=True) for th in ths]

    try:
        idx_bank = next(i for i, h in enumerate(header_names) if "銀行" in h)
        idx_buy  = next(i for i, h in enumerate(header_names) if "現鈔買入" in h)
        idx_sell = next(i for i, h in enumerate(header_names) if "現鈔賣出" in h)
    except StopIteration:
        print(f"⚠ 找不到欄位 index（{currency_code}）→ {header_names}")
        return

    # 逐列解析
    rows = target_table.find_all("tr")
    count = 0

    for row in rows:
        cols = row.find_all("td")
        if len(cols) < idx_sell + 1:
            continue

        bank = cols[idx_bank].get_text(strip=True)
        buy_str = cols[idx_buy].get_text(strip=True)
        sell_str = cols[idx_sell].get_text(strip=True)

        if "--" in buy_str or "--" in sell_str:
            continue

        try:
            buy = float(buy_str)
            sell = float(sell_str)
        except:
            continue

        await save_rate(bank, currency_code, buy, sell)
        count += 1

    print(f"✅ {currency_code} 完成（抓到 {count} 家銀行）")


async def run_findrate():
    print("🚀 FindRate 爬蟲啟動（每 60 秒更新）")
    while True:
        for code, url in currencies.items():
            await fetch_currency(code, url)
            await asyncio.sleep(1)
        await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(run_findrate())
