import threading
from fastapi import FastAPI
from pydantic import BaseModel
from llama_cpp import Llama

app = FastAPI()
llm = None
chat_history = []
MAX_HISTORY = 400
ADMIN_PLAYER = "_ra2k0a1k2_"

def load_model():
    global llm
    llm = Llama(model_path="/app/qwen2.5-1.5b-instruct-q4_k_m.gguf", n_ctx=16384, n_threads=2, verbose=False)

threading.Thread(target=load_model, daemon=True).start()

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

    chat_history.append({"role": "user", "content": f"{req.player}: {req.prompt}"})
    if len(chat_history) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    messages = [
        {"role": "system", "content": "Ты умный, остроумный и весёлый участник чата сервера Minecraft. Помни историю переписки и ники игроков, подкалывай их по-доброму, отвечай на русском языке максимум в 350 символов."}
    ] + chat_history

    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=220,
        temperature=0.8
    )
    reply = out["choices"][0]["message"]["content"].strip()
    if len(reply) > 400:
        reply = reply[:397] + "..."

    chat_history.append({"role": "assistant", "content": reply})
    if len(chat_history) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    return {"reply": reply}

