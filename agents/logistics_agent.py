# agents/logistics_agent.py
from langgraph.graph import StateGraph, END
from typing import TypedDict, Annotated, List, Dict, Any
from langchain_core.messages import HumanMessage, AIMessage
import operator
import re
from datetime import datetime, timedelta

class LogisticsState(TypedDict):
    """物流Agent状态"""
    messages: Annotated[List, operator.add]
    tracking_number: str
    logistics_info: dict
    response: str
    entities: dict

class LogisticsAgent:
    """物流跟踪Agent"""
    
    def __init__(self, logistics_api):
        self.logistics_api = logistics_api
        self.graph = self._build_graph()
    
    def _build_graph(self):
        """构建物流跟踪工作流"""
        
        def extract_tracking_number(state: LogisticsState) -> LogisticsState:
            """提取物流单号"""
            last_message = state["messages"][-1].content
            entities = state.get("entities", {})
            
            # 常见物流单号格式
            tracking_patterns = [
                r'[A-Z]{2}\d{9}[A-Z]{2}',  # DHL/FedEx
                r'\d{12,}',                  # 纯数字
                r'[A-Z]{3}\d{8}',            # UPS
                r'[A-Z]{4}\d{10}'             # 其他
            ]
            
            for pattern in tracking_patterns:
                match = re.search(pattern, last_message)
                if match:
                    state["tracking_number"] = match.group(0)
                    break
            
            # 如果entities中有订单号，也用
            if "order_id" in entities and not state.get("tracking_number"):
                state["tracking_number"] = entities["order_id"]
            
            return state
        
        def query_logistics_api(state: LogisticsState) -> LogisticsState:
            """查询物流API"""
            tracking_number = state.get("tracking_number")
            
            if not tracking_number:
                state["response"] = "请提供物流单号或订单号。"
                return state
            
            # 调用物流API
            logistics_info = self.logistics_api.track(tracking_number)
            state["logistics_info"] = logistics_info
            
            return state
        
        def generate_tracking_response(state: LogisticsState) -> LogisticsState:
            """生成物流跟踪回复"""
            tracking_number = state.get("tracking_number")
            logistics_info = state.get("logistics_info", {})
            
            if not tracking_number:
                state["response"] = "请提供物流单号。"
                return state
            
            if logistics_info.get("error"):
                state["response"] = f"未找到物流单号 {tracking_number} 的信息，请确认单号是否正确。"
                return state
            
            # 格式化回复
            status = logistics_info.get("status", "unknown")
            location = logistics_info.get("location", "未知")
            timestamp = logistics_info.get("timestamp", "")
            estimated = logistics_info.get("estimated_delivery", "")
            
            response = f"【物流跟踪】单号: {tracking_number}\n"
            response += f"状态: {status}\n"
            response += f"当前位置: {location}\n"
            if timestamp:
                response += f"最后更新: {timestamp}\n"
            if estimated:
                response += f"预计送达: {estimated}\n"
            
            # 添加状态解读
            if status == "delivered":
                response += "✅ 包裹已送达，请查收。"
            elif status == "in_transit":
                response += "🚚 包裹正在运输中。"
            elif status == "customs":
                response += "🛃 包裹正在清关。"
            else:
                response += "📦 请稍后再次查询更新。"
            
            state["response"] = response
            return state
        
        # 构建图
        workflow = StateGraph(LogisticsState)
        
        workflow.add_node("extract", extract_tracking_number)
        workflow.add_node("query", query_logistics_api)
        workflow.add_node("generate", generate_tracking_response)
        
        workflow.set_entry_point("extract")
        workflow.add_edge("extract", "query")
        workflow.add_edge("query", "generate")
        workflow.add_edge("generate", END)
        
        return workflow.compile()
    
    async def run(self, messages: List, entities: dict = None) -> str:
        """运行物流Agent"""
        initial_state = {
            "messages": messages,
            "entities": entities or {}
        }
        result = await self.graph.ainvoke(initial_state)
        return result.get("response", "无法处理您的物流查询")