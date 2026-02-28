# agents/intent_classifier.py
from langchain_core.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI  # 修改这里
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field
import os
from dotenv import load_dotenv

load_dotenv()

class IntentResult(BaseModel):
    """意图识别结果"""
    intent: str = Field(description="意图类型：order_query, product_inquiry, price_quote, return_request, logistics_tracking, other")
    confidence: float = Field(description="置信度 0-1")
    entities: dict = Field(description="提取的关键实体，如订单号、产品名等")

class IntentClassifier:
    """基于LLM的意图分类器"""
    
    def __init__(self, llm=None):  # 修改这里，接收llm参数
        if llm:
            self.llm = llm
        else:
            # 如果没有传入，则自己创建
            google_api_key = os.getenv("GOOGLE_API_KEY")
            self.llm = ChatGoogleGenerativeAI(
                model="gemini-2.0-flash",
                temperature=0,
                google_api_key=google_api_key,
                convert_system_message_to_human=True
            )
        
        self.prompt = PromptTemplate(
            template="""你是一个外贸客服系统的意图识别专家。请分析用户输入，识别其意图并提取关键实体。

用户输入: {user_input}

可能的意图类型:
- order_query: 查询订单状态、物流信息
- product_inquiry: 咨询产品规格、库存、价格
- price_quote: 请求报价
- return_request: 退换货申请
- logistics_tracking: 物流跟踪
- other: 其他

请以JSON格式返回，包含:
- intent: 意图类型
- confidence: 置信度(0-1)
- entities: 提取的关键实体(如订单号、产品名、数量等)

示例:
{{
    "intent": "order_query",
    "confidence": 0.95,
    "entities": {{
        "order_id": "ORD123456"
    }}
}}

只返回JSON，不要有其他文字。
""",
            input_variables=["user_input"]
        )
        
        self.chain = self.prompt | self.llm | JsonOutputParser()
    
    async def classify(self, user_input: str) -> IntentResult:
        """识别用户意图"""
        try:
            result = await self.chain.ainvoke({"user_input": user_input})
            return IntentResult(**result)
        except Exception as e:
            print(f"意图识别出错: {e}")
            # 默认返回other
            return IntentResult(
                intent="other",
                confidence=0.5,
                entities={}
            )