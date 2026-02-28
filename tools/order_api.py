# tools/order_api.py
import random
from datetime import datetime, timedelta

class OrderAPI:
    """模拟订单API"""
    
    def __init__(self):
        self.orders_db = {}
        self._init_sample_orders()
    
    def _init_sample_orders(self):
        """初始化示例订单"""
        sample_orders = [
            {
                "order_id": "ORD123456",
                "status": "shipped",
                "tracking": "DHL123456789",
                "estimated_delivery": (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
            },
            {
                "order_id": "ORD789012",
                "status": "processing",
                "estimated_delivery": (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")
            },
            {
                "order_id": "ORD345678",
                "status": "delivered",
                "tracking": "FEDEX987654321",
                "delivered_date": (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
            }
        ]
        
        for order in sample_orders:
            self.orders_db[order["order_id"]] = order
    
    def get_order(self, order_id: str) -> dict:
        """查询订单信息"""
        # 模拟API调用延迟
        import asyncio
        asyncio.sleep(0.5)
        
        if order_id in self.orders_db:
            return self.orders_db[order_id]
        
        # 随机生成新订单
        if random.random() > 0.3:  # 70%概率找到订单
            return {
                "order_id": order_id,
                "status": random.choice(["processing", "shipped", "delivered"]),
                "tracking": f"SF{random.randint(100000000, 999999999)}",
                "estimated_delivery": (datetime.now() + timedelta(days=random.randint(2, 7))).strftime("%Y-%m-%d")
            }
        else:
            return {"error": "Order not found"}