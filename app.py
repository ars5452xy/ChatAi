from fastapi import FastAPI
from pydantic import BaseModel
from huggingface_hub import hf_hub_download
from llama_cpp import Llama

app = FastAPI()

model_path = hf_hub_download(
    repo_id="Qwen/Qwen2.5-0.5B-Instruct-GGUF",
    filename="qwen2.5-0.5b-instruct-q4_k_m.gguf"
)
llm = Llama(model_path=model_path, n_ctx=1024, n_threads=2, verbose=False)

class ChatRequest(BaseModel):
    player: str
    prompt: str

@app.get("/")
def health():
    return {"status": "ok"}

@app.post("/chat")
def chat(req: ChatRequest):
    out = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": "Ты помощник в чате Minecraft. Отвечай очень кратко (1 предложение) на русском языке."},
            {"role": "user", "content": f"{req.player}: {req.prompt}"}
        ],
        max_tokens=60,
        temperature=0.7
    )
    reply = out["choices"][0]["message"]["content"].strip()
    return {"reply": reply}
