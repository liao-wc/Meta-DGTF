import openai

# ============================================
# 👇 就改这两处！！！
# ============================================
API_KEY = "sk-80fe92a4f08b4c7aa7787fe958996855"          # 把引号里的内容换成你的真实Key
BASE_URL = "https://api.deepseek.com/v1"  # 如果用国内中转，换成中转地址
MODEL = "deepseek-chat"            # 如果用DeepSeek，改成 "deepseek-chat"
# ============================================

client = openai.OpenAI(api_key=API_KEY, base_url=BASE_URL)

# 简易版 DGTF 外挂（体验核心节奏）
def dgtf_chat(question):
    print(f"\n🤔 提问: {question}")
    print("🌊 [入定] 开始思考...")
    
    # 第一轮：高温度探索（0态）
    res1 = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "请自由联想，提出疯狂假设和多个可能性，不要下结论。语气可以跳跃。"},
            {"role": "user", "content": question}
        ],
        temperature=1.3,
    )
    reply1 = res1.choices[0].message.content
    print(f"\n💡 [潜能发散(0态)]:\n{reply1}")
    
    # 第二轮：低温度固化（1态）
    res2 = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "请给出最确定、最理性的单一结论，用事实支撑，不要模棱两可。"},
            {"role": "user", "content": question}
        ],
        temperature=0.2,
    )
    reply2 = res2.choices[0].message.content
    print(f"\n📐 [结构确定(1态)]:\n{reply2}")
    
    # 第三轮：张力综合（ing & 融合）
    res3 = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": f"前面有两轮思考：\n[发散版]{reply1}\n\n[收敛版]{reply2}\n\n请你担任调解员，把两者矛盾的地方融合，提炼出一个更高维度的最终结论。允许保留张力。"},
            {"role": "user", "content": "请给出你的最终回答"}
        ],
        temperature=0.7,
    )
    reply3 = res3.choices[0].message.content
    print(f"\n☯️ [道生顿悟(all)]:\n{reply3}")
    return reply3

if __name__ == "__main__":
    # 跑一个经典纠结问题
    dgtf_chat("结合现在社会的现状给出几个普通人低成本小众赚钱的路子")