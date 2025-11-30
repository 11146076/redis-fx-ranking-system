import time
import random
from src.redis_client import redis_client

banks = ["MangoBank", "BananaBank", "AppleBank", "PeachBank", "CoconutBank"]
currencies = ["USD", "EUR", "JPY", "HKD", "GBP"]

def generate_fake_rate(base):
    return round(base + random.uniform(-0.05, 0.05), 4)

def run_fake_generator():
    while True:
        for bank in banks:
            for curr in currencies:

                # 基礎匯率
                base_rate = {
                    "USD": 31,
                    "EUR": 36,
                    "JPY": 0.2,
                    "HKD": 4,
                    "GBP": 41
                }[curr]

                buy = generate_fake_rate(base_rate - 0.1)
                sell = generate_fake_rate(base_rate + 0.1)

                redis_client.hset(
                    f"fx:{bank}:{curr}",
                    mapping={
                        "buy": buy,
                        "sell": sell,
                        "timestamp": time.time()
                    }
                )

                print(f"{bank} {curr} → buy={buy}, sell={sell}")

        print("All fake rates updated!\n")
        time.sleep(30)

if __name__ == "__main__":
    run_fake_generator()
