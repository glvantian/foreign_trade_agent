# main.py
import asyncio
import os
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END, START
from typing import TypedDict, Annotated, List, Dict, Any
import operator
from langchain_core.messages import HumanMessage, AIMessage
from langchain_google_genai import ChatGoogleGenerativeAI  # 修改这里
import google.generativeai as genai
from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

from agents.intent_classifier import IntentClassifier
from agents.order_agent import OrderAgent
from agents.product_agent import ProductAgent
from agents.quote_agent import QuoteAgent
from agents.logistics_agent import LogisticsAgent
from knowledge_base.chroma_manager import ProductKnowledgeBase
from tools.order_api import OrderAPI
from tools.logistics_api import LogisticsAPI
from tools.quote_engine import QuoteEngine
from monitoring import TransferDecisionEngine, MonitoringMiddleware

load_dotenv()

class GlobalState(TypedDict):
    """全局状态"""
    messages: Annotated[List, operator.add]
    intent: str
    confidence: float
    entities: dict
    response: str
    agent_response: str
    session_id: str
    should_transfer: bool

class ForeignTradeAgent:
    """外贸咨询主控Agent（带监控）"""
    
    def __init__(self):
        # 初始化Google Gemini LLM
        google_api_key = os.getenv("GOOGLE_API_KEY")
        
        if not google_api_key:
            print("⚠️ 警告: 未找到 GOOGLE_API_KEY 环境变量")
            print("请确保 .env 文件中有 GOOGLE_API_KEY=你的密钥")
        
        # 配置genai
        genai.configure(api_key=google_api_key)
        
        # 初始化LangChain的Google模型
        self.llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",  # 使用免费模型
            temperature=0,
            google_api_key=google_api_key,
            convert_system_message_to_human=True  # Gemini需要这个
        )
        print(f"✅ 使用 Google Gemini 模型: gemini-2.0-flash")
        
        # 初始化知识库
        print("正在初始化知识库...")
        self.kb = ProductKnowledgeBase(persist_directory="./chroma_db")
        
        # 初始化工具API
        self.order_api = OrderAPI()
        self.logistics_api = LogisticsAPI()
        self.quote_engine = QuoteEngine()
        
        # 初始化意图分类器
        self.classifier = IntentClassifier(llm=self.llm)  # 传入llm实例
        
        # 初始化子Agent
        self.order_agent = OrderAgent(self.order_api)
        self.product_agent = ProductAgent(self.kb, self.llm)
        self.logistics_agent = LogisticsAgent(self.logistics_api)
        self.quote_agent = QuoteAgent(self.quote_engine, self.kb)
        
        # 新增：初始化监控引擎
        self.decision_engine = TransferDecisionEngine()
        self.monitoring = MonitoringMiddleware(self.decision_engine)
        
        # 构建主控图
        self.graph = self._build_graph()
        print("外贸咨询Agent初始化完成！")
    
    def _build_graph(self):
        """构建主控工作流"""
        
        async def intent_recognition(state: GlobalState) -> GlobalState:
            """意图识别节点"""
            last_message = state["messages"][-1].content
            
            # 调用意图分类器
            result = await self.classifier.classify(last_message)
            
            state["intent"] = result.intent
            state["confidence"] = result.confidence
            state["entities"] = result.entities
            
            print(f"意图识别: {result.intent} (置信度: {result.confidence:.2f})")
            return state
        
        async def route_to_agent(state: GlobalState) -> str:
            """路由到对应Agent"""
            intent = state["intent"]
            confidence = state["confidence"]
            
            # 低置信度转人工或询问澄清
            if confidence < 0.6:
                return "low_confidence"
            
            # 根据意图路由
            intent_map = {
                "order_query": "order_agent",
                "product_inquiry": "product_agent",
                "price_quote": "quote_agent",
                "logistics_tracking": "logistics_agent",
                "return_request": "return_agent",  # 可扩展
            }
            
            return intent_map.get(intent, "fallback")
        
        async def order_agent_node(state: GlobalState) -> GlobalState:
            """订单Agent节点"""
            response = await self.order_agent.run(state["messages"])
            state["agent_response"] = response
            return state
        
        async def product_agent_node(state: GlobalState) -> GlobalState:
            """产品Agent节点（RAG增强）"""
            response = await self.product_agent.run(state["messages"])
            state["agent_response"] = response
            return state
        
        async def logistics_agent_node(state: GlobalState) -> GlobalState:
            """物流Agent节点"""
            response = await self.logistics_agent.run(state["messages"], state.get("entities", {}))
            state["agent_response"] = response
            return state
        
        async def quote_agent_node(state: GlobalState) -> GlobalState:
            """报价Agent节点"""
            response = await self.quote_agent.run(state["messages"], state.get("entities", {}))
            state["agent_response"] = response
            return state
        
        async def low_confidence_node(state: GlobalState) -> GlobalState:
            """低置信度处理"""
            state["agent_response"] = "抱歉，我没完全理解您的意思。能否提供更多细节？例如订单号、产品名称或具体问题。"
            return state
        
        async def fallback_node(state: GlobalState) -> GlobalState:
            """默认处理"""
            state["agent_response"] = "我暂时无法处理这个问题，已为您转接人工客服。请稍候。"
            return state
        
        async def final_response_node(state: GlobalState) -> GlobalState:
            """最终响应组装"""
            state["response"] = state["agent_response"]
            return state
        
        # 构建图
        workflow = StateGraph(GlobalState)
        
        # 添加节点
        workflow.add_node("intent_recognition", intent_recognition)
        workflow.add_node("order_agent", order_agent_node)
        workflow.add_node("product_agent", product_agent_node)
        workflow.add_node("logistics_agent", logistics_agent_node)
        workflow.add_node("quote_agent", quote_agent_node)
        workflow.add_node("low_confidence", low_confidence_node)
        workflow.add_node("fallback", fallback_node)
        workflow.add_node("final_response", final_response_node)
        
        # 添加边
        workflow.add_edge(START, "intent_recognition")
        
        # 条件路由
        workflow.add_conditional_edges(
            "intent_recognition",
            route_to_agent,
            {
                "order_agent": "order_agent",
                "product_agent": "product_agent",
                "logistics_agent": "logistics_agent",
                "quote_agent": "quote_agent",
                "low_confidence": "low_confidence",
                "fallback": "fallback"
            }
        )
        
        # 所有Agent节点都指向final_response
        for agent in ["order_agent", "product_agent", "logistics_agent", "quote_agent", "low_confidence", "fallback"]:
            workflow.add_edge(agent, "final_response")
        
        workflow.add_edge("final_response", END)
        
        return workflow.compile()
    
    async def chat(self, user_input: str, session_id: str = None) -> str:
        """处理用户输入（带监控）"""
        messages = [HumanMessage(content=user_input)]
        
        # 构建初始状态
        initial_state: GlobalState = {
            "messages": messages,
            "intent": "",
            "confidence": 0.0,
            "entities": {},
            "response": "",
            "agent_response": "",
            "session_id": session_id or f"session_{id(self)}",
            "should_transfer": False
        }
        
        # 监控处理：判断是否需要转人工
        processed_state = await self.monitoring.process_request(initial_state)
        
        # 运行Agent
        result = await self.graph.ainvoke(processed_state)
        response = result.get("response", "系统错误")
        
        # 监控处理：添加转人工提示
        final_response = await self.monitoring.process_response(result, response)
        
        return final_response
    
    async def chat_with_history(self, messages: List, session_id: str = None) -> str:
        """带历史消息的对话"""
        # 构建初始状态
        initial_state: GlobalState = {
            "messages": messages,
            "intent": "",
            "confidence": 0.0,
            "entities": {},
            "response": "",
            "agent_response": "",
            "session_id": session_id or f"session_{id(self)}",
            "should_transfer": False
        }
        
        # 监控处理：判断是否需要转人工
        processed_state = await self.monitoring.process_request(initial_state)
        
        # 运行Agent
        result = await self.graph.ainvoke(processed_state)
        response = result.get("response", "系统错误")
        
        # 监控处理：添加转人工提示
        final_response = await self.monitoring.process_response(result, response)
        
        return final_response


# ============ FastAPI Web服务 ============

app = FastAPI(
    title="外贸咨询Agent",
    description="基于LangGraph的外贸智能客服系统，支持意图识别、RAG检索、多Agent协作",
    version="1.0.0"
)

# 全局Agent实例
agent = ForeignTradeAgent()

class ChatRequest(BaseModel):
    message: str
    session_id: str = None

class ChatResponse(BaseModel):
    response: str
    session_id: str = "" 
    should_transfer: bool = False

class ResolutionRequest(BaseModel):
    session_id: str
    resolved: bool = True

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """聊天接口"""
    response = await agent.chat(request.message, request.session_id)
    
    return ChatResponse(
        response=response,
        session_id=request.session_id or "",
        should_transfer=False
    )

@app.post("/chat/history")
async def chat_history_endpoint(messages: List[Dict], session_id: str = None):
    """带历史消息的聊天接口"""
    # 将字典转换为LangChain消息对象
    langchain_messages = []
    for msg in messages:
        if msg["role"] == "user":
            langchain_messages.append(HumanMessage(content=msg["content"]))
        else:
            langchain_messages.append(AIMessage(content=msg["content"]))
    
    response = await agent.chat_with_history(langchain_messages, session_id)
    return {"response": response, "session_id": session_id}

@app.get("/health")
async def health():
    """健康检查"""
    return {
        "status": "ok",
        "agent_initialized": True,
        "knowledge_base": "chroma_db",
        "total_queries": agent.decision_engine.total_queries
    }

@app.get("/metrics")
async def get_metrics():
    """获取监控指标"""
    return agent.decision_engine.get_metrics()

@app.get("/suggestions")
async def get_suggestions():
    """获取优化建议"""
    return {"suggestions": agent.decision_engine.get_optimization_suggestions()}

@app.post("/record-resolution")
async def record_resolution(request: ResolutionRequest):
    """记录会话解决情况"""
    agent.decision_engine.record_resolution(request.session_id, request.resolved)
    return {"status": "ok"}

@app.get("/stats/intents")
async def get_intent_stats():
    """获取意图统计"""
    return dict(agent.decision_engine.intent_stats)

@app.post("/optimize/thresholds")
async def update_thresholds(new_thresholds: Dict[str, float]):
    """动态更新决策阈值"""
    agent.decision_engine.config["thresholds"].update(new_thresholds)
    return {"status": "ok", "new_thresholds": agent.decision_engine.config["thresholds"]}

# ============ 命令行测试 ============

async def test_agent():
    """命令行测试函数"""
    print("\n" + "="*50)
    print("外贸咨询Agent测试")
    print("="*50)
    
    test_cases = [
        "查询订单ORD123456的状态",
        "有没有5000流明的投影仪？",
        "100台电动滑板车到美国的报价",
        "我的货为什么还没到，单号SF123456789",
        "你们接受什么付款方式？",
        "我要退货，产品有问题"
    ]
    
    for i, query in enumerate(test_cases):
        print(f"\n📝 测试 {i+1}: {query}")
        print("-" * 40)
        
        session_id = f"test_session_{i}"
        response = await agent.chat(query, session_id)
        
        print(f"🤖 助手: {response}")
        
        # 显示当前监控指标
        metrics = agent.decision_engine.get_metrics()
        print(f"\n📊 当前转人工率: {metrics['transfer_rate']:.1%} (目标: {metrics['target_transfer_rate']:.1%})")
        
        await asyncio.sleep(1)
    
    print("\n" + "="*50)
    print("测试完成！")
    print(f"总查询数: {agent.decision_engine.total_queries}")
    print(f"转人工数: {agent.decision_engine.transferred}")
    print(f"最终转人工率: {agent.decision_engine.get_metrics()['transfer_rate']:.1%}")
    print("="*50)

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        # 测试模式
        asyncio.run(test_agent())
    else:
        # 启动Web服务
        print("启动外贸咨询Agent Web服务...")
        print("访问 http://localhost:8000/docs 查看API文档")
        print("访问 http://localhost:8000/metrics 查看监控指标")
        print("按 Ctrl+C 停止服务")
        uvicorn.run(app, host="0.0.0.0", port=8000)