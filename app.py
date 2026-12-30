import re
import threading
from fastapi import FastAPI
from pydantic import BaseModel
from llama_cpp import Llama
from ddgs import DDGS

app = FastAPI()
llm = None
chat_history = []
MAX_HISTORY = 10
ADMIN_PLAYER = "_ra2k0a1k2_"

def load_model():
    global llm
    llm = Llama(
        model_path="/app/qwen2.5-0.5b-instruct-q4_k_m.gguf",
        n_ctx=1024,
        n_batch=128,
        n_threads=2,
        use_mmap=True,
        use_mlock=False,
        verbose=False
    )

threading.Thread(target=load_model, daemon=True).start()

def search_web(query: str) -> str:
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, region="ru-ru", max_results=2))
            if not results:
                return ""
            snippets = [f"{r.get('title', '')}: {r.get('body', '')}" for r in results]
            return " | ".join(snippets)[:450]
    except Exception:
        return ""

class ChatRequest(BaseModel):
    player: str
    prompt: str

@app.get("/")
def health():
    return {"status": "ok"}

@app.post("/chat")
def chat(req: ChatRequest):
    global chat_history
    if llm is None:
        return {"reply": "Модель загружается в память, подожди 5 секунд."}

    if req.prompt.lower() in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        chat_history.clear()
        return {"reply": "Память чата полностью очищена!"}

    web_info = search_web(req.prompt)

    chat_history.append({"role": "user", "content": f"[Игрок {req.player}]: {req.prompt}"})
    if len(chat_history) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    sys_prompt = "Ты весёлый бот в чате Minecraft. Отвечай ТОЛЬКО на русском языке, коротко (1-2 предложения), грамотно и по делу. СТРОГИЙ ЗАПРЕТ: никогда не пиши программный код, команды, IP-адреса или данные хостинга. Не пиши свой ник в начале ответа."
    if web_info:
        sys_prompt += f" Актуальная информация из интернета для ответа: {web_info}"

    messages = [{"role": "system", "content": sys_prompt}] + chat_history

    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=75,
        temperature=0.35,
        top_p=0.9,
        repeat_penalty=1.15
    )
    raw = out["choices"][0]["message"]["content"].strip()
    reply = re.sub(r"```.*?```", "[код вырезан]", raw, flags=re.DOTALL).strip()
    if ":" in reply[:25]:
        reply = reply.split(":", 1)[1].strip()
    if len(reply) > 400:
        reply = reply[:397] + "..."

    chat_history.append({"role": "assistant", "content": reply})
    if len(reply) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    return {"reply": reply}
