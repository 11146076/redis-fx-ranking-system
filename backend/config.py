"""應用程式設定檔"""
from typing import Dict
import os

class Config:
    """應用設定"""
    # Redis 設定
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB = int(os.getenv("REDIS_DB", 0))
    
    # WebSocket 設定
    WS_HOST = "127.0.0.1"
    WS_PORT = 8000
    
    # 爬蟲設定
    CURRENCIES: Dict[str, str] = {
        'USD': 'https://www.findrate.tw/USD/',
        'JPY': 'https://www.findrate.tw/JPY/',
        'CNY': 'https://www.findrate.tw/CNY/',
        'EUR': 'https://www.findrate.tw/EUR/',
        'GBP': 'https://www.findrate.tw/GBP/',
    }
    
    CURRENCY_NAMES: Dict[str, str] = {
        'USD': '美金',
        'JPY': '日圓',
        'CNY': '人民幣',
        'EUR': '歐元',
        'GBP': '英鎊'
    }
    
    # 爬蟲間隔（秒）
    FETCH_INTERVAL = 60
    FETCH_DELAY_BETWEEN_CURRENCIES = 1
    
    # User Agents
    USER_AGENTS = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'
    ]

config = Config()
