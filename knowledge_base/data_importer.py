# knowledge_base/data_importer.py
import pandas as pd
import json
from chroma_manager import ProductKnowledgeBase

def generate_sample_data():
    """生成500+示例产品数据"""
    products = []
    categories = ["Electronics", "Machinery", "Textiles", "Chemicals", "Auto Parts"]
    
    for i in range(1, 501):
        category = categories[i % len(categories)]
        base_price = 50 + (i * 1.5)
        
        product = {
            "id": i,
            "name": f"Product {i}",
            "model": f"MDL-{i:04d}",
            "category": category,
            "description": f"This is a high-quality {category.lower()} product with excellent performance.",
            "specs": f"Size: {10+i%20}x{20+i%30}cm, Weight: {1+i%10}kg, Material: {'Stainless Steel' if i%3==0 else 'Aluminum' if i%3==1 else 'Plastic'}",
            "price": round(base_price, 2),
            "moq": 10 * (i % 5 + 1),
            "stock": 100 + i * 10,
            "hs_code": f"85{i:02d}{i%100:02d}",
            "packaging": f"Box of {i%20+1} units"
        }
        products.append(product)
    
    df = pd.DataFrame(products)
    df.to_csv("../data/products.csv", index=False)
    print("示例数据已生成：data/products.csv")
    return df

if __name__ == "__main__":
    # 生成数据
    df = generate_sample_data()
    
    # 导入到ChromaDB
    kb = ProductKnowledgeBase(persist_directory="../chroma_db")
    kb.import_products_from_csv("../data/products.csv")
    print("知识库初始化完成！")