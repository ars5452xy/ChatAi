import threading
from fastapi import FastAPI
from pydantic import BaseModel
from llama_cpp import Llama

app = FastAPI()
llm = None

def load_model():
    global llm
    llm = Llama(model_path="/app/qwen2.5-1.5b-instruct-q4_k_m.gguf", n_ctx=1024, n_threads=2, verbose=False)

threading.Thread(target=load_model, daemon=True).start()

class ChatRequest(BaseModel):
    player: str
    prompt: str

@app.get("/")
def health():
    return {"status": "ok"}

@app.post("/chat")
def chat(req: ChatRequest):
    if llm is None:
        return {"reply": "Модель загружается в память, подожди 5 секунд."}

    out = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": "Ты умный и остроумный помощник в чате сервера Minecraft. Отвечай кратко (1-2 предложения), по делу и на русском языке."},
            {"role": "user", "content": f"{req.player}: {req.prompt}"}
        ],
        max_tokens=80,
        temperature=0.7
    )
    reply = out["choices"][0]["message"]["content"].strip()
    return {"reply": reply}
