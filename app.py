from fastapi import FastAPI
from pydantic import BaseModel
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch

app = FastAPI()

MODEL_NAME = "Qwen/Qwen2.5-0.5B-Instruct"
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModelForCausalLM.from_pretrained(MODEL_NAME, torch_dtype="auto", device_map="cpu")

class ChatRequest(BaseModel):
    player: str
    prompt: str

@app.post("/chat")
def chat(req: ChatRequest):
    messages = [
        {"role": "system", "content": "Ты помощник в чате сервера Minecraft. Отвечай кратко (1-2 предложения) на русском языке."},
        {"role": "user", "content": f"Игрок {req.player} спрашивает: {req.prompt}"}
    ]
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer([text], return_tensors="pt")

    with torch.no_grad():
        outputs = model.generate(**inputs, max_new_tokens=120, temperature=0.7)

    generated_ids = outputs[0][len(inputs.input_ids[0]):]
    reply = tokenizer.decode(generated_ids, skip_special_tokens=True).strip()

    return {"reply": reply}
