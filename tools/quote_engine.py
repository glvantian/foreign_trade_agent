# tools/quote_engine.py
import random
from datetime import datetime, timedelta

class QuoteEngine:
    """报价引擎"""
    
    def __init__(self):
        self.shipping_rates = {
            "USA": 150.0,
            "UK": 180.0,
            "Germany": 200.0,
            "France": 190.0,
            "Japan": 250.0,
            "Australia": 300.0,
            "China": 50.0
        }
        
        self.tariff_rates = {
            "USA": 0.15,
            "UK": 0.20,
            "Germany": 0.20,
            "France": 0.20,
            "Japan": 0.10,
            "Australia": 0.18,
            "China": 0.0
        }
    
    def calculate(self, product_info: dict, quantity: int, destination: str) -> dict:
        """计算报价"""
        # 模拟计算延迟
        import asyncio
        asyncio.sleep(0.5)
        
        # 从产品信息中提取价格
        product_desc = product_info.get("description", "")
        metadata = product_info.get("metadata", {})
        
        # 随机生成基础价格（实际应从产品库获取）
        base_price = metadata.get("price", random.uniform(50, 500))
        
        # 计算各项费用
        subtotal = base_price * quantity
        
        # 运费
        shipping_rate = self.shipping_rates.get(destination, 220.0)
        shipping_cost = shipping_rate * (1 + 0.1 * (quantity // 10))  # 量大运费略增
        
        # 关税
        tariff_rate = self.tariff_rates.get(destination, 0.15)
        tariff = subtotal * tariff_rate
        
        # 总价
        total = subtotal + shipping_cost + tariff
        
        return {
            "product_name": product_desc[:50] + "..." if len(product_desc) > 50 else product_desc,
            "unit_price": round(base_price, 2),
            "quantity": quantity,
            "subtotal": round(subtotal, 2),
            "shipping_cost": round(shipping_cost, 2),
            "tariff": round(tariff, 2),
            "total_price": round(total, 2),
            "currency": "USD",
            "destination": destination,
            "valid_until": (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
        }