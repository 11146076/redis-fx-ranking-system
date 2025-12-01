"""爬蟲服務"""
import asyncio
import random
import json
from typing import List, Tuple, Optional
import requests
from bs4 import BeautifulSoup
from redis_client import redis_client
from config import config

class FetcherService:
    """匯率爬蟲服務"""
    
    async def enqueue_rate(self, bank: str, currency: str, buy: float, sell: float):
        """將匯率加入佇列"""
        data = {
            "bank": bank,
            "currency": currency,
            "buy": buy,
            "sell": sell
        }
        await redis_client.lpush("fx_queue", json.dumps(data))
    
    def find_cash_table(self, soup: BeautifulSoup) -> Optional[BeautifulSoup]:
        """尋找現鈔表格"""
        for table in soup.find_all("table"):
            text = table.get_text()
            if "現鈔買入" in text and "現鈔賣出" in text:
                return table
        return None
    
    def extract_cash_rates(self, table: BeautifulSoup) -> List[Tuple[str, float, float]]:
        """解析現鈔匯率表格"""
        headers = [th.get_text(strip=True) for th in table.find_all("th")]
        
        try:
            idx_bank = headers.index("銀行名稱")
            idx_buy = headers.index("現鈔買入")
            idx_sell = headers.index("現鈔賣出")
        except ValueError:
            return []
        
        results = []
        
        for row in table.find_all("tr"):
            tds = row.find_all("td")
            if len(tds) <= idx_sell:
                continue
            
            bank = tds[idx_bank].get_text(strip=True)
            buy_text = tds[idx_buy].get_text(strip=True)
            sell_text = tds[idx_sell].get_text(strip=True)
            
            # 跳過無效資料
            if "--" in buy_text or "--" in sell_text:
                continue
            
            try:
                buy = float(buy_text)
                sell = float(sell_text)
                results.append((bank, buy, sell))
            except ValueError:
                continue
        
        return results
    
    async def fetch_currency(self, currency: str, url: str):
        """爬取特定幣種匯率"""
        headers = {"User-Agent": random.choice(config.USER_AGENTS)}
        
        try:
            response = requests.get(url, headers=headers, timeout=10)
            response.encoding = "utf-8"
            soup = BeautifulSoup(response.text, "html.parser")
            
            table = self.find_cash_table(soup)
            if not table:
                print(f"找不到 {currency} 的現鈔表格")
                return
            
            rates = self.extract_cash_rates(table)
            
            for bank, buy, sell in rates:
                await self.enqueue_rate(bank, currency, buy, sell)
            
            print(f"✓ {currency}: 已爬取 {len(rates)} 筆資料")
            
        except Exception as e:
            print(f"✗ {currency} 爬取失敗: {e}")
    
    async def run_fetcher(self):
        """執行爬蟲主循環"""
        print("🚀 匯率爬蟲啟動")
        
        while True:
            try:
                print(f"\n📡 開始爬取匯率... ({len(config.CURRENCIES)} 種貨幣)")
                
                for currency, url in config.CURRENCIES.items():
                    await self.fetch_currency(currency, url)
                    await asyncio.sleep(config.FETCH_DELAY_BETWEEN_CURRENCIES)
                
                print(f"\n⏰ 等待 {config.FETCH_INTERVAL} 秒後繼續...")
                await asyncio.sleep(config.FETCH_INTERVAL)
                
            except Exception as e:
                print(f"❌ 爬蟲錯誤: {e}")
                await asyncio.sleep(10)

fetcher_service = FetcherService()
