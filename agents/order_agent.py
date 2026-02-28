# agents/order_agent.py
from langgraph.graph import StateGraph, END
from typing import TypedDict, Annotated, List
from langchain_core.messages import HumanMessage, AIMessage  # 修改这里
import operator

class OrderState(TypedDict):
    """订单Agent状态"""
    messages: Annotated[List, operator.add]
    order_id: str
    order_info: dict
    response: str

class OrderAgent:
    """订单查询Agent"""
    
    def __init__(self, order_api):
        self.order_api = order_api
        self.graph = self._build_graph()
    
    def _build_graph(self):
        """构建LangGraph工作流"""
        
        def extract_order_id(state: OrderState) -> OrderState:
            """从用户消息中提取订单号"""
            last_message = state["messages"][-1].content
            
            # 简单规则提取（实际可用NER或正则）
            import re
            order_pattern = r'[A-Z]{2,5}[-_]?\d{6,}'
            matches = re.findall(order_pattern, last_message)
            
            if matches:
                state["order_id"] = matches[0]
            else:
                state["order_id"] = ""
            
            return state
        
        def query_order_api(state: OrderState) -> OrderState:
            """调用订单API查询"""
            if not state.get("order_id"):
                state["response"] = "请提供您的订单号。"
                return state
            
            # 调用API
            order_info = self.order_api.get_order(state["order_id"])
            state["order_info"] = order_info
            
            if order_info.get("error"):
                state["response"] = f"未找到订单 {state['order_id']}，请确认订单号是否正确。"
            else:
                # 格式化回复
                status = order_info.get("status", "unknown")
                tracking = order_info.get("tracking", "")
                estimated = order_info.get("estimated_delivery", "")
                
                state["response"] = f"订单 {state['order_id']} 状态：{status}\n"
                if tracking:
                    state["response"] += f"物流单号：{tracking}\n"
                if estimated:
                    state["response"] += f"预计送达：{estimated}"
            
            return state
        
        # 构建图
        workflow = StateGraph(OrderState)
        
        # 添加节点
        workflow.add_node("extract_id", extract_order_id)
        workflow.add_node("query_api", query_order_api)
        
        # 添加边
        workflow.set_entry_point("extract_id")
        workflow.add_edge("extract_id", "query_api")
        workflow.add_edge("query_api", END)
        
        return workflow.compile()
    
    async def run(self, messages: List) -> str:
        """运行Agent"""
        initial_state = {"messages": messages}
        result = await self.graph.ainvoke(initial_state)
        return result.get("response", "无法处理您的请求")