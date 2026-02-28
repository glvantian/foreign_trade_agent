# agents/quote_agent.py
from langgraph.graph import StateGraph, END
from typing import TypedDict, Annotated, List, Dict, Any
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
import operator
import json

class QuoteState(TypedDict):
    """报价Agent状态"""
    messages: Annotated[List, operator.add]
    query: str
    product_info: dict
    price_result: dict
    response: str
    entities: dict

class QuoteAgent:
    """报价Agent - 处理询价和报价请求"""
    
    def __init__(self, quote_engine, knowledge_base):
        self.quote_engine = quote_engine
        self.kb = knowledge_base
        self.graph = self._build_graph()
    
    def _build_graph(self):
        """构建报价工作流"""
        
        def extract_quote_params(state: QuoteState) -> QuoteState:
            """从消息中提取报价参数"""
            last_message = state["messages"][-1].content
            entities = state.get("entities", {})
            
            # 简单提取逻辑（实际可用NER）
            import re
            
            # 提取数量
            quantity_match = re.search(r'(\d+)\s*(?:units?|pcs?|个)', last_message, re.IGNORECASE)
            if quantity_match:
                entities["quantity"] = int(quantity_match.group(1))
            
            # 提取目的地
            destinations = ["USA", "UK", "Germany", "France", "Japan", "China", "Australia"]
            for dest in destinations:
                if dest.lower() in last_message.lower():
                    entities["destination"] = dest
                    break
            
            # 提取产品关键词
            words = last_message.split()
            entities["product_keywords"] = [w for w in words if len(w) > 3]
            
            state["query"] = last_message
            state["entities"] = entities
            return state
        
        def search_product_info(state: QuoteState) -> QuoteState:
            """搜索产品信息"""
            keywords = state["entities"].get("product_keywords", [])
            query = state["query"]
            
            # 从知识库检索相关产品
            results = self.kb.hybrid_search(
                query=query,
                keywords=keywords,
                n_results=3
            )
            
            if results:
                # 取第一个结果作为目标产品
                state["product_info"] = {
                    "description": results[0]["document"],
                    "metadata": results[0].get("metadata", {})
                }
            
            return state
        
        def calculate_price(state: QuoteState) -> QuoteState:
            """计算报价"""
            product_info = state.get("product_info", {})
            entities = state.get("entities", {})
            
            quantity = entities.get("quantity", 1)
            destination = entities.get("destination", "China")
            
            # 调用报价引擎
            price_result = self.quote_engine.calculate(
                product_info=product_info,
                quantity=quantity,
                destination=destination
            )
            
            state["price_result"] = price_result
            return state
        
        def generate_quote_response(state: QuoteState) -> QuoteState:
            """生成报价回复"""
            price_result = state.get("price_result", {})
            entities = state.get("entities", {})
            
            if not price_result:
                state["response"] = "抱歉，无法计算报价。请提供更详细的产品信息。"
                return state
            
            # 格式化报价回复
            response = f"【报价结果】\n"
            response += f"产品: {price_result.get('product_name', '未知')}\n"
            response += f"数量: {entities.get('quantity', 1)} 件\n"
            response += f"目的地: {entities.get('destination', '中国')}\n"
            response += f"单价: ${price_result.get('unit_price', 0):.2f}\n"
            response += f"总价: ${price_result.get('total_price', 0):.2f}\n"
            response += f"包含运费: ${price_result.get('shipping_cost', 0):.2f}\n"
            response += f"包含关税: ${price_result.get('tariff', 0):.2f}\n"
            response += f"报价有效期: {price_result.get('valid_until', '7天')}\n\n"
            response += "如需正式报价单或了解更多信息，请告知。"
            
            state["response"] = response
            return state
        
        # 构建图
        workflow = StateGraph(QuoteState)
        
        workflow.add_node("extract_params", extract_quote_params)
        workflow.add_node("search_product", search_product_info)
        workflow.add_node("calculate", calculate_price)
        workflow.add_node("generate", generate_quote_response)
        
        workflow.set_entry_point("extract_params")
        workflow.add_edge("extract_params", "search_product")
        workflow.add_edge("search_product", "calculate")
        workflow.add_edge("calculate", "generate")
        workflow.add_edge("generate", END)
        
        return workflow.compile()
    
    async def run(self, messages: List, entities: dict = None) -> str:
        """运行报价Agent"""
        initial_state = {
            "messages": messages,
            "entities": entities or {}
        }
        result = await self.graph.ainvoke(initial_state)
        return result.get("response", "无法处理您的报价请求")