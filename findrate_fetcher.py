import asyncio
import requests
from bs4 import BeautifulSoup
import random
import json

try:
    from src.redis_client import redis_client
except:
    class MockRedis:
        async def lpush(self, *a, **k): print("[Mock] lpush:", a, k)
    redis_client = MockRedis()

currencies = {
    'USD': 'https://www.findrate.tw/USD/',
    'JPY': 'https://www.findrate.tw/JPY/',
    'CNY': 'https://www.findrate.tw/CNY/',
    'EUR': 'https://www.findrate.tw/EUR/',
    'GBP': 'https://www.findrate.tw/GBP/'
}

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36',
    'Mozilla/5.0 (Mac OS X 10_15_7) Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Edge/120'
]

# ================================
# ⭐ Producer：資料推進 Redis Queue
# ================================
async def enqueue_rate(bank, currency, buy, sell):
    await redis_client.lpush(
        "fx_queue",
        json.dumps({
            "bank": bank,
            "currency": currency,
            "buy": buy,
            "sell": sell
        })
    )

# ================================
# ⭐ 取得現鈔匯率表格
# ================================
def find_cash_table(soup):
    tables = soup.find_all("table")
    for t in tables:
        txt = t.get_text()
        if "現鈔買入" in txt and "現鈔賣出" in txt:
            return t
    return None

def extract_cash_rates(table):
    ths = table.find_all("th")
    headers = [th.get_text(strip=True) for th in ths]

    try:
        idx_bank = headers.index("銀行名稱")
        idx_buy = headers.index("現鈔買入")
        idx_sell = headers.index("現鈔賣出")
    except:
        return []

    results = []
    for row in table.find_all("tr"):
        tds = row.find_all("td")
        if len(tds) <= idx_sell:
            continue

        bank = tds[idx_bank].get_text(strip=True)
        buy = tds[idx_buy].get_text(strip=True)
        sell = tds[idx_sell].get_text(strip=True)

        if "--" in buy or "--" in sell:
            continue

        try:
            results.append((bank, float(buy), float(sell)))
        except:
            continue

    return results

# ================================
# ⭐ 主爬蟲
# ================================
async def fetch_currency(currency, url):
    print(f"📡 正在抓取 {currency}")

    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Referer": "https://www.findrate.tw/"
    }

    res = requests.get(url, headers=headers, timeout=10)
    res.encoding = "utf-8"
    soup = BeautifulSoup(res.text, "html.parser")

    table = find_cash_table(soup)
    if not table:
        print(f"❌ 找不到現鈔表格（{currency}）")
        return

    rows = extract_cash_rates(table)
    print(f"📈 {currency} 找到 {len(rows)} 筆資料")

    for bank, buy, sell in rows:
        await enqueue_rate(bank, currency, buy, sell)

# ================================
# ⭐ Runner
# ================================
async def run_findrate():
    print("🚀 FindRate 爬蟲啟動（每 60 秒更新）")
    while True:
        for curr, url in currencies.items():
            await fetch_currency(curr, url)
            await asyncio.sleep(1)
        await asyncio.sleep(60)

if __name__ == "__main__":
    asyncio.run(run_findrate())
