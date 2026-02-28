# prepare_data.py
import pandas as pd
import json
from knowledge_base.chroma_manager import ProductKnowledgeBase

def create_product_data():
    """创建500+产品数据"""
    products = []
    
    categories = [
        "Electronic Components",
        "Industrial Machinery",
        "Textile Products",
        "Chemical Materials",
        "Auto Parts",
        "Medical Devices",
        "Agricultural Tools",
        "Construction Materials"
    ]
    
    for i in range(1, 501):
        cat = categories[i % len(categories)]
        base_price = 10 + (i * 2.5)
        
        product = {
            "id": i,
            "name": f"{cat} Model {i:04d}",
            "model": f"{cat[:3].upper()}-{i:04d}",
            "category": cat,
            "description": f"High-quality {cat.lower()} for industrial applications. CE certified, ISO9001 compliant.",
            "specs": f"Voltage: {12 + i%24}V, Power: {100 + i*5}W, Size: {30+i%20}x{20+i%15}cm, Weight: {2 + i%10}kg",
            "price": round(base_price, 2),
            "moq": 5 * (i % 10 + 1),
            "stock": 200 + i * 5,
            "hs_code": f"85{i:02d}{i%100:02d}",
            "packaging": f"Carton box, {i%20+5} units per box"
        }
        products.append(product)
    
    df = pd.DataFrame(products)
    df.to_csv("data/products.csv", index=False)
    print(f"已生成 {len(products)} 个产品数据")
    return df

def create_faq_data():
    """创建FAQ数据"""
    faqs = [
        {
            "question": "How long does shipping take?",
            "answer": "Shipping times vary by destination: USA 7-10 days, Europe 5-8 days, Asia 3-5 days. Express shipping (DHL/FedEx) takes 2-3 days."
        },
        {
            "question": "What is your return policy?",
            "answer": "We accept returns within 30 days of delivery. Products must be unused and in original packaging. Return shipping costs are covered by the buyer unless the item is defective."
        },
        {
            "question": "Do you offer samples?",
            "answer": "Yes, we offer samples for most products. Sample cost is $50-100 depending on the product, which is refundable with first bulk order."
        },
        {
            "question": "What payment methods do you accept?",
            "answer": "We accept T/T bank transfer, L/C, PayPal (for small orders), and Western Union."
        },
        {
            "question": "Do you provide custom packaging?",
            "answer": "Yes, we offer custom packaging services. Minimum order quantity for custom packaging is 1000 units. Please contact our sales team for details."
        }
    ]
    
    with open("data/faq.json", "w") as f:
        json.dump(faqs, f, indent=2)
    print(f"已生成 {len(faqs)} 个FAQ")

if __name__ == "__main__":
    create_product_data()
    create_faq_data()
    
    # 初始化知识库
    kb = ProductKnowledgeBase(persist_directory="./chroma_db")
    kb.import_products_from_csv("data/products.csv")
    print("知识库初始化完成！")