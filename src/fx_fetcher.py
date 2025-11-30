import time
import requests
from src.redis_client import redis_client

API_URL = "https://rate.bot.com.tw/xrt/flcsv/0/day"

def fetch_and_store_rates():
    while True:
        try:
            print("Fetching FX data...")

            # 台銀 CSV 需要 big5 解碼
            response = requests.get(API_URL)
            response.encoding = "big5"
            csv_data = response.text.splitlines()

            rows = csv_data[1:]  # 跳過欄位列

            target_currencies = ["USD", "EUR", "JPY", "HKD", "GBP"]

            for row in rows:
                cols = row.split(",")

                currency = cols[0]

                if currency in target_currencies:

                    buy_rate = float(cols[2])    # 即期買入
                    sell_rate = float(cols[12])  # 即期賣出

                    redis_client.hset(
                        f"fx:{currency}",
                        mapping={
                            "buy": buy_rate,
                            "sell": sell_rate,
                            "timestamp": time.time()
                        }
                    )

                    print(f"Updated {currency}: buy={buy_rate}, sell={sell_rate}")

            print("FX data updated!")

        except Exception as e:
            print("Error:", e)

        time.sleep(15)


if __name__ == "__main__":
    fetch_and_store_rates()
