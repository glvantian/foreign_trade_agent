# agents/product_agent.py
from langgraph.graph import StateGraph, END
from typing import TypedDict, Annotated, List
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI  # 修改这里
import operator

class ProductState(TypedDict):
    """产品咨询Agent状态"""
    messages: Annotated[List, operator.add]
    query: str
    search_results: list
    response: str

class ProductAgent:
    """产品咨询Agent（集成RAG）"""
    
    def __init__(self, knowledge_base, llm):
        self.kb = knowledge_base
        self.llm = llm  # 使用传入的llm
        self.graph = self._build_graph()
    
    def _build_graph(self):
        """构建RAG增强的工作流"""
        
        def extract_query(state: ProductState) -> ProductState:
            """提取用户查询"""
            last_message = state["messages"][-1].content
            state["query"] = last_message
            return state
        
        def retrieve_from_kb(state: ProductState) -> ProductState:
            """从知识库检索相关信息"""
            query = state["query"]
            
            # 提取关键词（简化）
            keywords = [w for w in query.split() if len(w) > 3]
            
            # 混合检索
            results = self.kb.hybrid_search(
                query=query,
                keywords=keywords,
                n_results=3
            )
            
            state["search_results"] = results
            return state
        
        def generate_response(state: ProductState) -> ProductState:
            """基于检索结果生成回答"""
            query = state["query"]
            results = state["search_results"]
            
            if not results:
                state["response"] = "抱歉，我没找到相关的产品信息。请提供更详细的产品描述。"
                return state
            
            # 构建上下文
            context = "\n\n".join([r["document"] for r in results])
            
            prompt = f"""你是一个专业的外贸产品顾问。请基于以下产品信息回答用户的问题。

用户问题: {query}

相关产品信息:
{context}

请提供专业、准确、有帮助的回答。如果信息不足，请告知用户需要补充什么信息。
"""
            
            response = self.llm.invoke(prompt)
            state["response"] = response.content
            return state
        
        # 构建图
        workflow = StateGraph(ProductState)
        
        workflow.add_node("extract", extract_query)
        workflow.add_node("retrieve", retrieve_from_kb)
        workflow.add_node("generate", generate_response)
        
        workflow.set_entry_point("extract")
        workflow.add_edge("extract", "retrieve")
        workflow.add_edge("retrieve", "generate")
        workflow.add_edge("generate", END)
        
        return workflow.compile()
    
    async def run(self, messages: List) -> str:
        """运行Agent"""
        initial_state = {"messages": messages}
        result = await self.graph.ainvoke(initial_state)
        return result.get("response", "无法处理您的请求")