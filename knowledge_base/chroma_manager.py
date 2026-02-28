# knowledge_base/chroma_manager.py
import chromadb
from chromadb.utils import embedding_functions
import pandas as pd
from typing import List, Dict
import os

class ProductKnowledgeBase:
    """外贸产品知识库（ChromaDB实现）"""
    
    def __init__(self, persist_directory: str = "./chroma_db"):
        self.client = chromadb.PersistentClient(path=persist_directory)
        self.embedding_func = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="BAAI/bge-small-en-v1.5"  # 高效中英文嵌入模型 [citation:3]
        )
        
        # 创建或获取产品集合
        self.collection = self.client.get_or_create_collection(
            name="products",
            embedding_function=self.embedding_func,
            metadata={"hnsw:space": "cosine"}
        )
        
        # 创建或获取政策FAQ集合
        self.policy_collection = self.client.get_or_create_collection(
            name="policies",
            embedding_function=self.embedding_func
        )
    
    def import_products_from_csv(self, csv_path: str):
        """从CSV导入产品数据"""
        df = pd.read_csv(csv_path)
        
        documents = []
        metadatas = []
        ids = []
        
        for idx, row in df.iterrows():
            # 构建产品描述文本
            doc = f"""
            产品名称: {row.get('name', '')}
            产品型号: {row.get('model', '')}
            产品描述: {row.get('description', '')}
            规格参数: {row.get('specs', '')}
            价格: {row.get('price', '')} USD
            最小起订量: {row.get('moq', '')}
            库存: {row.get('stock', '')}
            HS编码: {row.get('hs_code', '')}
            包装信息: {row.get('packaging', '')}
            """
            
            documents.append(doc)
            metadatas.append({
                "category": row.get('category', ''),
                "price": row.get('price', 0),
                "stock": row.get('stock', 0)
            })
            ids.append(f"prod_{idx}")
        
        # 批量添加
        self.collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )
        
        print(f"已导入 {len(documents)} 个产品")
    
    def search_products(self, query: str, n_results: int = 5) -> List[Dict]:
        """语义搜索产品"""
        results = self.collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        products = []
        for i in range(len(results['documents'][0])):
            products.append({
                "document": results['documents'][0][i],
                "metadata": results['metadatas'][0][i],
                "distance": results['distances'][0][i] if 'distances' in results else None
            })
        
        return products
    
    def hybrid_search(self, query: str, keywords: List[str] = None, n_results: int = 5) -> List[Dict]:
        """混合搜索：向量检索 + 关键词匹配 [citation:2]"""
        # 向量检索
        vector_results = self.search_products(query, n_results=n_results*2)
        
        if not keywords:
            return vector_results[:n_results]
        
        # 关键词匹配（BM25风格）
        keyword_matches = []
        for result in vector_results:
            doc = result["document"].lower()
            score = sum(1 for kw in keywords if kw.lower() in doc)
            if score > 0:
                keyword_matches.append({
                    **result,
                    "keyword_score": score
                })
        
        # 按关键词分数排序
        keyword_matches.sort(key=lambda x: x.get("keyword_score", 0), reverse=True)
        
        # 融合结果（取前n_results）
        final_results = keyword_matches[:n_results]
        if len(final_results) < n_results:
            # 补充向量结果
            vector_used = set([r["document"] for r in final_results])
            for r in vector_results:
                if r["document"] not in vector_used and len(final_results) < n_results:
                    final_results.append(r)
        
        return final_results