# tools/logistics_api.py
import random
from datetime import datetime, timedelta

class LogisticsAPI:
    """模拟物流API"""
    
    def __init__(self):
        self.tracking_db = {}
        self._init_sample_tracking()
    
    def _init_sample_tracking(self):
        """初始化示例物流信息"""
        sample_tracking = [
            {
                "tracking_number": "DHL123456789",
                "status": "in_transit",
                "location": "Hong Kong",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "estimated_delivery": (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
            },
            {
                "tracking_number": "FEDEX987654321",
                "status": "delivered",
                "location": "New York",
                "timestamp": (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d %H:%M"),
                "delivered_date": (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
            },
            {
                "tracking_number": "SF123456789",
                "status": "customs",
                "location": "Guangzhou",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "estimated_delivery": (datetime.now() + timedelta(days=4)).strftime("%Y-%m-%d")
            }
        ]
        
        for track in sample_tracking:
            self.tracking_db[track["tracking_number"]] = track
    
    def track(self, tracking_number: str) -> dict:
        """查询物流信息"""
        # 模拟API调用延迟
        import asyncio
        asyncio.sleep(0.5)
        
        if tracking_number in self.tracking_db:
            return self.tracking_db[tracking_number]
        
        # 随机生成新物流信息
        if random.random() > 0.2:  # 80%概率找到
            statuses = ["in_transit", "processing", "customs", "out_for_delivery", "delivered"]
            locations = ["Shanghai", "Shenzhen", "Hong Kong", "Singapore", "Dubai", "Los Angeles"]
            
            return {
                "tracking_number": tracking_number,
                "status": random.choice(statuses),
                "location": random.choice(locations),
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "estimated_delivery": (datetime.now() + timedelta(days=random.randint(1, 5))).strftime("%Y-%m-%d")
            }
        else:
            return {"error": "Tracking number not found"}