"""資料模型"""
from typing import Optional, List
from pydantic import BaseModel

class RateUpdate(BaseModel):
    """匯率更新資料"""
    bank: str
    currency: str
    buy: float
    sell: float
    trend_buy: Optional[str] = "same"
    trend_sell: Optional[str] = "same"

class BankRate(BaseModel):
    """銀行匯率"""
    bank: str
    rate: float
    trend: str = "same"

class CurrencyRates(BaseModel):
    """幣種匯率集合"""
    buy: List[BankRate]
    sell: List[BankRate]

class SummaryStats(BaseModel):
    """統計摘要"""
    min: float
    max: float
    avg: float
    avg_low5: Optional[float] = None