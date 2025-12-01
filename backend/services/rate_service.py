"""匯率業務邏輯服務"""
import json
from typing import Dict, List, Tuple
from models import RateUpdate, BankRate, CurrencyRates, SummaryStats
from redis_client import redis_client
from config import config

class RateService:
    """匯率資料服務"""
    
    @staticmethod
    def _get_keys(currency: str, bank: str) -> Dict[str, str]:
        """取得 Redis 鍵名"""
        return {
            "hash": f"fx:FR:{currency}:{bank}",
            "buy": f"rates:{currency}:buy",
            "sell": f"rates:{currency}:sell",
            "stream": f"fx_stream:{currency}"
        }
    
    async def save_rate(self, bank: str, currency: str, buy: float, sell: float) -> RateUpdate:
        """儲存匯率資料並計算趨勢"""
        keys = self._get_keys(currency, bank)
        
        # 取得舊資料
        old_data = await redis_client.hgetall(keys["hash"])
        
        prev_buy = float(old_data.get("buy", buy))
        prev_sell = float(old_data.get("sell", sell))
        prev_trend_buy = old_data.get("trend_buy", "same")
        prev_trend_sell = old_data.get("trend_sell", "same")
        
        # 計算買入趨勢（對客戶有利：上升）
        if buy > prev_buy:
            trend_buy = "up"
        elif buy < prev_buy:
            trend_buy = "down"
        else:
            trend_buy = prev_trend_buy
        
        # 計算賣出趨勢（對客戶有利：下降）
        if sell < prev_sell:
            trend_sell = "up"
        elif sell > prev_sell:
            trend_sell = "down"
        else:
            trend_sell = prev_trend_sell
        
        # 儲存到 Hash
        await redis_client.hset(keys["hash"], mapping={
            "buy": buy,
            "sell": sell,
            "trend_buy": trend_buy,
            "trend_sell": trend_sell
        })
        
        # 儲存到 Sorted Set（用於排行）
        await redis_client.zadd(keys["buy"], {bank: buy})
        await redis_client.zadd(keys["sell"], {bank: sell})
        
        # 儲存到 Stream（用於歷史記錄）
        await redis_client.xadd(keys["stream"], {
            "bank": bank,
            "buy": buy,
            "sell": sell
        })
        
        # 發布更新
        update = RateUpdate(
            bank=bank,
            currency=currency,
            buy=buy,
            sell=sell,
            trend_buy=trend_buy,
            trend_sell=trend_sell
        )
        
        await redis_client.publish("fx_updates", update.json())
        
        return update
    
    async def get_rates(self, currency: str) -> CurrencyRates:
        """取得特定幣種的所有匯率"""
        buy_key = f"rates:{currency}:buy"
        sell_key = f"rates:{currency}:sell"
        
        # 取得排序後的資料
        buy_data = await redis_client.zrevrange(buy_key, 0, -1, withscores=True)
        sell_data = await redis_client.zrange(sell_key, 0, -1, withscores=True)
        
        buy_rates = []
        sell_rates = []
        
        # 組裝買入資料
        for bank, rate in buy_data:
            hash_key = f"fx:FR:{currency}:{bank}"
            trend = await redis_client.hget(hash_key, "trend_buy") or "same"
            buy_rates.append(BankRate(bank=bank, rate=rate, trend=trend))
        
        # 組裝賣出資料
        for bank, rate in sell_data:
            hash_key = f"fx:FR:{currency}:{bank}"
            trend = await redis_client.hget(hash_key, "trend_sell") or "same"
            sell_rates.append(BankRate(bank=bank, rate=rate, trend=trend))
        
        return CurrencyRates(buy=buy_rates, sell=sell_rates)
    
    async def get_all_rates(self) -> Dict[str, CurrencyRates]:
        """取得所有幣種的匯率"""
        result = {}
        for currency in config.CURRENCIES.keys():
            result[currency] = await self.get_rates(currency)
        return result
    
    async def get_summary(self) -> Dict[str, Dict[str, SummaryStats]]:
        """取得統計摘要"""
        result = {}
        
        for currency in config.CURRENCIES.keys():
            buy_key = f"rates:{currency}:buy"
            sell_key = f"rates:{currency}:sell"
            
            buy_data = await redis_client.zrange(buy_key, 0, -1, withscores=True)
            sell_data = await redis_client.zrange(sell_key, 0, -1, withscores=True)
            
            buy_rates = [rate for _, rate in buy_data]
            sell_rates = [rate for _, rate in sell_data]
            
            result[currency] = {
                "buy": self._calculate_stats(buy_rates),
                "sell": self._calculate_stats(sell_rates)
            }
        
        return result
    
    @staticmethod
    def _calculate_stats(rates: List[float]) -> SummaryStats:
        """計算統計資料"""
        if not rates:
            return SummaryStats(min=0, max=0, avg=0)
        
        sorted_rates = sorted(rates)
        avg_low5 = sum(sorted_rates[:5]) / min(len(sorted_rates), 5)
        
        return SummaryStats(
            min=sorted_rates[0],
            max=sorted_rates[-1],
            avg=round(sum(rates) / len(rates), 5),
            avg_low5=round(avg_low5, 5)
        )

rate_service = RateService()

