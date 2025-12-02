import redis
import json

r = redis.Redis(host='localhost', port=6379, decode_responses=True)

data_export = {
    "hashes": {},
    "zsets": {},
    "streams": {}
}

# 1. 匯出所有 Hash (匯率詳細資料)
for key in r.keys("fx:FR:*"):
    data_export["hashes"][key] = r.hgetall(key)

# 2. 匯出所有 Sorted Set (排行榜)
for key in r.keys("rates:*:*"):  # 例如 rates:USD:buy
    # zrange 回傳的是 list，需要轉一下
    data_export["zsets"][key] = r.zrange(key, 0, -1, withscores=True)

# 3. 匯出 Stream (部分歷史紀錄, 這裡抓最後10筆示意)
for key in r.keys("fx_stream:*"):
    data_export["streams"][key] = r.xrange(key, count=10)

# 寫入檔案
filename = "redis_data_export.json"
with open(filename, "w", encoding="utf-8") as f:
    json.dump(data_export, f, ensure_ascii=False, indent=4)

print(f"✅ Redis 資料已匯出至 {filename}")