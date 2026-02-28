# monitoring/transfer_decision.py
import time
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict
import os

class TransferDecisionEngine:
    """转人工决策引擎 - 负责判断是否需要转人工，并监控各项指标"""
    
    def __init__(self, config_path: str = "./monitoring_config.json"):
        # 统计总量
        self.total_queries = 0
        self.transferred = 0
        self.successful_resolutions = 0  # 成功解决（未转人工且用户满意）
        
        # 按意图统计
        self.intent_stats = defaultdict(lambda: {"total": 0, "transferred": 0})
        
        # 按时间段统计（用于计算转人工率趋势）
        self.hourly_stats = []
        self.daily_stats = []
        
        # 会话跟踪
        self.active_sessions = {}  # session_id -> session_data
        
        # 加载配置
        self.config = self._load_config(config_path)
        
        # 初始化日志
        self.log_file = "./monitoring.log"
    
    def _load_config(self, config_path: str) -> dict:
        """加载配置（可调整决策阈值）"""
        default_config = {
            # 转人工决策权重
            "weights": {
                "low_confidence": 0.4,      # 低置信度
                "complex_intent": 0.3,       # 复杂意图
                "long_session": 0.2,          # 长对话
                "negative_sentiment": 0.1,    # 负面情绪
                "unresolved_repeat": 0.3,     # 重复未解决
                "out_of_domain": 0.5,         # 超出领域
            },
            # 阈值设置
            "thresholds": {
                "transfer_score": 0.5,        # 超过此分数转人工
                "confidence_low": 0.6,         # 置信度低于此值认为低置信度
                "sentiment_negative": 0.3,     # 情感分数低于此值为负面
                "max_session_turns": 10,       # 超过此轮数认为长对话
            },
            # 目标指标
            "targets": {
                "transfer_rate": 0.22,         # 目标转人工率22%
                "resolution_rate": 0.90,        # 目标解决率90%
            },
            # 意图复杂度映射
            "intent_complexity": {
                "order_query": 0.2,
                "product_inquiry": 0.3,
                "price_quote": 0.4,
                "logistics_tracking": 0.3,
                "return_request": 0.7,          # 退换货较复杂
                "complaint": 0.8,                # 投诉很复杂
                "technical_support": 0.6,
            }
        }
        
        try:
            if os.path.exists(config_path):
                with open(config_path, 'r') as f:
                    loaded_config = json.load(f)
                    # 合并配置
                    for key in default_config:
                        if key in loaded_config:
                            default_config[key].update(loaded_config[key])
        except Exception as e:
            print(f"加载配置失败，使用默认配置: {e}")
        
        return default_config
    
    def should_transfer(self, state: Dict[str, Any], session_id: str = None) -> bool:
        """
        判断当前对话是否需要转人工
        
        参数:
            state: 当前Agent状态，包含意图、置信度、消息等
            session_id: 会话ID，用于跟踪多轮对话
        
        返回:
            bool: True表示需要转人工
        """
        self.total_queries += 1
        
        # 获取或创建会话数据
        if session_id:
            if session_id not in self.active_sessions:
                self.active_sessions[session_id] = {
                    "turn_count": 0,
                    "previous_intents": [],
                    "unresolved_count": 0,
                    "start_time": time.time()
                }
            session = self.active_sessions[session_id]
            session["turn_count"] += 1
        else:
            session = {"turn_count": 1, "unresolved_count": 0}
        
        # 计算各项决策因子
        factors = self._calculate_factors(state, session)
        
        # 加权计算转人工分数
        weights = self.config["weights"]
        transfer_score = sum(
            weights.get(factor, 0) * value 
            for factor, value in factors.items()
        )
        
        # 判断是否转人工
        threshold = self.config["thresholds"]["transfer_score"]
        should_transfer = transfer_score > threshold
        
        # 记录意图统计
        intent = state.get("intent", "unknown")
        self.intent_stats[intent]["total"] += 1
        if should_transfer:
            self.intent_stats[intent]["transferred"] += 1
            self.transferred += 1
            
            # 更新会话未解决计数
            if session_id:
                session["unresolved_count"] += 1
        
        # 记录决策日志
        self._log_decision(state, factors, transfer_score, should_transfer, session_id)
        
        return should_transfer
    
    def _calculate_factors(self, state: Dict[str, Any], session: Dict) -> Dict[str, float]:
        """计算各项决策因子"""
        factors = {}
        thresholds = self.config["thresholds"]
        
        # 1. 置信度因子
        confidence = state.get("confidence", 1.0)
        factors["low_confidence"] = max(0, 1 - confidence / thresholds["confidence_low"])
        
        # 2. 意图复杂度因子
        intent = state.get("intent", "other")
        complexity_map = self.config["intent_complexity"]
        factors["complex_intent"] = complexity_map.get(intent, 0.3)
        
        # 3. 对话长度因子
        turn_count = session.get("turn_count", 1)
        max_turns = thresholds["max_session_turns"]
        factors["long_session"] = min(1.0, turn_count / max_turns)
        
        # 4. 情感分析因子
        sentiment = self._analyze_sentiment(state)
        factors["negative_sentiment"] = max(0, 1 - sentiment / thresholds["sentiment_negative"])
        
        # 5. 重复未解决因子
        unresolved_count = session.get("unresolved_count", 0)
        factors["unresolved_repeat"] = min(1.0, unresolved_count / 3)  # 重复3次就转人工
        
        # 6. 超出领域因子
        if intent == "other" and confidence < 0.5:
            factors["out_of_domain"] = 0.8
        
        return factors
    
    def _analyze_sentiment(self, state: Dict[str, Any]) -> float:
        """简单情感分析 (0-1, 越高越正面)"""
        # 获取最后一条用户消息
        messages = state.get("messages", [])
        if not messages:
            return 0.5
        
        last_msg = messages[-1]
        if hasattr(last_msg, 'content'):
            text = last_msg.content.lower()
        else:
            text = str(last_msg).lower()
        
        # 负面词库
        negative_words = [
            "angry", "disappointed", "bad", "投诉", "差评", "退款", 
            "complaint", "return", "refund", "annoyed", "frustrated",
            "糟糕", "太差", "骗子", "垃圾"
        ]
        
        # 正面词库
        positive_words = [
            "good", "great", "excellent", "满意", "感谢", "thanks",
            "perfect", "awesome", "开心", "喜欢"
        ]
        
        negative_count = sum(1 for word in negative_words if word in text)
        positive_count = sum(1 for word in positive_words if word in text)
        
        # 计算情感分数
        total = negative_count + positive_count
        if total == 0:
            return 0.5
        
        return positive_count / total
    
    def _log_decision(self, state: Dict, factors: Dict, score: float, 
                      should_transfer: bool, session_id: str = None):
        """记录决策日志，用于后续分析优化"""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "session_id": session_id,
            "intent": state.get("intent"),
            "confidence": state.get("confidence"),
            "factors": factors,
            "transfer_score": score,
            "should_transfer": should_transfer,
            "transferred": should_transfer
        }
        
        # 写入日志文件
        try:
            with open(self.log_file, 'a') as f:
                f.write(json.dumps(log_entry) + '\n')
        except:
            pass
    
    def record_resolution(self, session_id: str, resolved: bool = True):
        """记录会话是否成功解决（用于计算解决率）"""
        if resolved:
            self.successful_resolutions += 1
        
        if session_id and session_id in self.active_sessions:
            # 可以记录更多信息
            pass
    
    def get_metrics(self) -> Dict[str, Any]:
        """获取当前监控指标"""
        transfer_rate = self.transferred / self.total_queries if self.total_queries > 0 else 0
        resolution_rate = self.successful_resolutions / self.total_queries if self.total_queries > 0 else 0
        
        # 按意图计算转人工率
        intent_rates = {}
        for intent, stats in self.intent_stats.items():
            if stats["total"] > 0:
                intent_rates[intent] = stats["transferred"] / stats["total"]
        
        return {
            "total_queries": self.total_queries,
            "transferred": self.transferred,
            "transfer_rate": transfer_rate,
            "successful_resolutions": self.successful_resolutions,
            "resolution_rate": resolution_rate,
            "intent_transfer_rates": intent_rates,
            "target_transfer_rate": self.config["targets"]["transfer_rate"],
            "target_resolution_rate": self.config["targets"]["resolution_rate"],
            "gap_to_target": transfer_rate - self.config["targets"]["transfer_rate"]
        }
    
    def should_optimize(self) -> bool:
        """判断是否需要优化（转人工率是否偏离目标）"""
        metrics = self.get_metrics()
        transfer_rate = metrics["transfer_rate"]
        target = metrics["target_transfer_rate"]
        
        # 如果转人工率高于目标+5%，需要优化
        return transfer_rate > target + 0.05
    
    def get_optimization_suggestions(self) -> List[str]:
        """基于数据给出优化建议"""
        suggestions = []
        metrics = self.get_metrics()
        
        # 分析哪些意图转人工率高
        for intent, rate in metrics["intent_transfer_rates"].items():
            if rate > 0.3:  # 如果某个意图转人工率超过30%
                suggestions.append(f"意图 '{intent}' 转人工率 {rate:.1%} 偏高，建议：")
                if intent == "return_request":
                    suggestions.append("  - 添加退换货流程引导")
                    suggestions.append("  - 集成退换货API自动处理")
                elif intent == "product_inquiry":
                    suggestions.append("  - 优化产品知识库")
                    suggestions.append("  - 添加产品对比功能")
                elif intent == "price_quote":
                    suggestions.append("  - 简化报价流程")
                    suggestions.append("  - 添加价格区间显示")
        
        # 分析置信度
        if metrics.get("avg_confidence", 0) < 0.7:
            suggestions.append("平均置信度偏低，建议优化意图识别模型")
        
        return suggestions


class MonitoringMiddleware:
    """监控中间件 - 集成到主控Agent中"""
    
    def __init__(self, decision_engine: TransferDecisionEngine):
        self.engine = decision_engine
        self.session_counter = 0
    
    async def process_request(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """处理请求，添加监控信息"""
        # 生成或获取session_id
        session_id = state.get("session_id")
        if not session_id:
            self.session_counter += 1
            session_id = f"session_{self.session_counter}"
            state["session_id"] = session_id
        
        # 判断是否需要转人工
        should_transfer = self.engine.should_transfer(state, session_id)
        
        # 将决策结果加入state
        state["should_transfer"] = should_transfer
        
        return state
    
    async def process_response(self, state: Dict[str, Any], response: str) -> str:
        """处理响应，添加转人工提示"""
        if state.get("should_transfer", False):
            # 在响应中添加转人工提示
            transfer_message = "\n\n[系统] 这个问题需要人工协助，已为您转接客服人员，请稍候。"
            return response + transfer_message
        
        return response
    
    def get_api_endpoints(self):
        """返回监控API端点，可用于Dashboard"""
        from fastapi import APIRouter
        
        router = APIRouter(prefix="/monitoring", tags=["monitoring"])
        
        @router.get("/metrics")
        async def get_metrics():
            return self.engine.get_metrics()
        
        @router.get("/suggestions")
        async def get_suggestions():
            return {"suggestions": self.engine.get_optimization_suggestions()}
        
        @router.post("/record-resolution")
        async def record_resolution(session_id: str, resolved: bool = True):
            self.engine.record_resolution(session_id, resolved)
            return {"status": "ok"}
        
        return router