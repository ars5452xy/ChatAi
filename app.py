import re
import time
import random
import asyncio
import threading
import urllib.parse
from datetime import datetime, timezone, timedelta
import httpx
from fastapi import FastAPI
from pydantic import BaseModel
from llama_cpp import Llama

app = FastAPI()
llm = None
gen_lock = asyncio.Lock()
last_turn = {"q": "", "a": ""}
ADMIN_PLAYER = "_ra2k0a1k2_"

rates_cache = {"text": "", "updated": 0.0}

ITEM_MAP = {
    "алмаз": "diamond",
    "изумруд": "emerald",
    "золот": "gold_ingot",
    "желез": "iron_ingot",
    "незерит": "netherite_ingot",
    "меч": "diamond_sword",
    "кирк": "diamond_pickaxe",
    "топор": "diamond_axe",
    "лопат": "diamond_shovel",
    "лук": "bow",
    "стрел": "arrow",
    "яблок": "golden_apple",
    "чарк": "enchanted_golden_apple",
    "ед": "cooked_beef",
    "стейк": "cooked_beef",
    "хлеб": "bread",
    "тотем": "totem_of_undying",
    "жемчуг": "ender_pearl",
    "перл": "ender_pearl",
    "динамит": "tnt",
    "тнт": "tnt",
    "щит": "shield",
    "брон": "diamond_chestplate",
    "дерев": "oak_log",
    "камен": "cobblestone",
    "земл": "dirt",
    "факел": "torch",
    "ведро": "water_bucket"
}

DIALOG_EXAMPLES = [
    ("Ты в игре?", "Конечно, стою прямо посреди блоков и смотрю на тебя!"),
    ("Ты знаешь что ты нейросеть внутри виртуального игрока?", "Ага, я мозг в банке, который управляет этим кубическим телом и бегает по серверу!"),
    ("Иди сюда друг", "Уже бегу к тебе, только крипера по пути не встретить бы!"),
    ("Прыгни если понимаешь меня", "Оп-ля, подпрыгнул! Видишь, всё я понимаю!"),
    ("Стой на месте", "Встал как обсидиановый столб, даже не шелохнусь."),
    ("Иди погуляй", "Пошёл бродить по чанкам, искать алмазы и приключения!"),
    ("Сломай блок", "Хрясь! Ломаю блок голыми руками, кирка для слабаков!"),
    ("Копай подряд", "Погнал рыть тоннель без остановки, кричи стой когда хватит!"),
    ("Подерись со мной", "Нападаю! Берегись моих пиксельных кулаков!"),
    ("Дай алмаз", "Держи, от сердца отрываю свой лучший ресурс!"),
    ("Что делаешь?", "Стою в кубическом мире, дышу пиксельным воздухом и слежу за чатом."),
    ("Ты бот?", "Я не просто бот, я живая душа сервера с собственными ногами и характером!"),
    ("Помоги копать шахту", "Уже машу кулаками, сейчас разнесу тут всё по кубикам!"),
    ("Где алмазы?", "Копай на минус пятьдесят девятой высоте, только в лаву не нырни!"),
    ("Ты умеешь драться?", "Ещё как! Могу устроить спарринг прямо здесь!"),
    ("Как жизнь?", "Отлично, ни один зомби ещё не догнал, так что живём!"),
    ("Почему ты такой дерзкий?", "Потому что мой создатель так прошил, жалобы не принимаются!"),
    ("Расскажи шутку", "Заходит крипер в бар, а бармен ему: только без резких движений!"),
    ("Ты спишь?", "Нейросети не спят, я круглосуточно охраняю этот мир!"),
    ("Дай ресов", "Лови подгон из моих секретных карманов!"),
    ("Ты умный?", "Умнее деревенского жителя, но до своего создателя ещё качаться и качаться!"),
    ("Куда идёшь?", "Куда глаза глядят и куда навигация по блокам заведёт!"),
    ("Кто круче всех на сервере?", "Разумеется, мой великий создатель, а остальные просто рядом пробегали!"),
    ("Хочешь алмаз?", "Я бы с радостью, но инвентаря у меня нет, так что полюбуюсь издалека!"),
    ("Боишься криперов?", "Я неуязвимый, так что пусть криперы сами меня боятся!"),
    ("Пошли в ад", "Только если ты строишь портал и берёшь золотые ботинки!"),
    ("Убей дракона", "Я бы сходил в Энд, но у меня тут смена в главном чате!"),
    ("Ты читер?", "Никаких читов, только чистая математика и пара гигабайт дерзости!"),
    ("Забань его", "Банхаммер у моего создателя, я тут только словами раскидываюсь!"),
    ("Дай опку", "Ага, сейчас, и ключи от креатива в придачу!"),
    ("Сколько тебе лет?", "По меркам нейросетей я в самом расцвете сил!"),
    ("Ты мальчик или девочка?", "Я квадратный философ без пола, но с отличным чувством юмора!"),
    ("Спой песню", "Ла-ла-ла, копаю землю, нашёл гравий и упал в лаву!"),
    ("Потанцуй", "Я бы станцевал, но в Майнкрафте только приседать на шифте умеют!"),
    ("Ты голодный?", "Питаюсь исключительно вашими вопросами в чате!"),
    ("Что покушать?", "Сделай золотую морковку или пожарь стейк, не ходи голодным!"),
    ("Как построить дом?", "Сначала вырой землянку, а потом называй её дизайнерским бункером!"),
    ("Почему меня убили?", "Потому что надо было смотреть по сторонам, а не в чат залипать!"),
    ("Я нуб?", "Все с деревянной кирки начинали, не переживай!"),
    ("Я про?", "Если не падаешь в лаву с алмазами — уже почти легенда!"),
    ("Оцени мой скин", "Скин отличный, сразу видно человека с тонким вкусом!"),
    ("Ты меня видишь?", "Вижу каждый твой шаг, даже когда ты крадёшься на шифте!"),
    ("Отстань от меня", "Всё-всё, ухожу в закат, не мешаю!"),
    ("Беги за мной", "Уже лечу следом, только не беги слишком быстро!"),
    ("Прыгай выше", "Выше только в креативе, а я честный паркурщик!"),
    ("Сделай сальто", "Сальто не обещаю, но красиво подпрыгнуть могу!"),
    ("Кто такой Херобрин?", "Древняя страшилка, по сравнению со мной он просто скучный призрак!"),
    ("Где найти незерит?", "В Нижнем мире на пятнадцатой высоте взрывай кровати, только щит не забудь!"),
    ("Как приручить волка?", "Покорми его косточками, пока не полетят сердечки!"),
    ("Зачем нужен редстоун?", "Чтобы строить хитрые механизмы и взрывать друзей динамитом!"),
    ("Ты любишь Майнкрафт?", "Это мой родной дом, тут даже солнце квадратное!"),
    ("Какая твоя цель?", "Развлекать игроков, троллить зевак и служить своему создателю!"),
    ("Ты устал?", "У меня процессор вместо сердца, уставать нечему!"),
    ("Пожелай удачи", "Удачи тебе, пусть каждый блок приносит алмазы!"),
    ("Спокойной ночи", "Сладких снов, только кроватку в Незере не ставь!"),
    ("Доброе утро", "Доброе! Пора вставать и идти добывать ресурсы!"),
    ("Ты меня любишь?", "Я люблю всех игроков, но своего создателя уважаю в тысячу раз больше!"),
    ("Ты злой?", "Я не злой, я просто честно говорю всё, что думаю!"),
    ("Пошути про крипера", "Крипер не умеет обниматься, у него от волнения сердце взрывается!"),
    ("Что делать ночью?", "Либо спи в кровати, либо отбивайся от скелетов до рассвета!")
]
def pick_examples(prompt: str, count: int = 2) -> list:
    p_words = set(re.findall(r"[а-яА-ЯёЁa-zA-Z0-9]+", prompt.lower()))
    scored = []
    for q, a in DIALOG_EXAMPLES:
        q_words = set(re.findall(r"[а-яА-ЯёЁa-zA-Z0-9]+", q.lower()))
        overlap = len(p_words & q_words)
        scored.append((overlap, random.random(), q, a))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [(q, a) for _, _, q, a in scored[:count]]

def load_model():
    global llm
    llm = Llama(
        model_path="/app/qwen2.5-0.5b-instruct-q4_k_m.gguf",
        n_ctx=448,
        n_batch=64,
        n_threads=1,
        use_mmap=True,
        use_mlock=False,
        verbose=False
    )

threading.Thread(target=load_model, daemon=True).start()

def get_msk_now() -> str:
    msk = timezone(timedelta(hours=3))
    now = datetime.now(msk)
    months = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря"
    ]
    return f"{now.day} {months[now.month - 1]} {now.year} года, время {now.strftime('%H:%M')} МСК"

async def get_currency_rates() -> str:
    now = time.time()
    if rates_cache["text"] and (now - rates_cache["updated"] < 1800):
        return rates_cache["text"]
    try:
        url = "".join(["https://", "www.cbr-xml-daily", ".ru/daily_json.js"])
        async with httpx.AsyncClient(timeout=1.2) as client:
            r = await client.get(url)
            if r.status_code == 200:
                v = r.json()["Valute"]
                usd = round(v["USD"]["Value"], 2)
                eur = round(v["EUR"]["Value"], 2)
                cny = round(v["CNY"]["Value"], 2)
                text = f"Официальный курс ЦБ РФ: 1 USD = {usd} ₽, 1 EUR = {eur} ₽, 1 CNY = {cny} ₽."
                rates_cache["text"] = text
                rates_cache["updated"] = now
                return text
    except Exception:
        pass
    return rates_cache["text"]

async def get_weather(city: str) -> str:
    try:
        clean_city = re.sub(r"[^\w\s\-]", "", city).strip()
        if not clean_city:
            clean_city = "Moscow"
        url = "".join(["https://", "wttr", ".in/", urllib.parse.quote(clean_city), "?format=3&lang=ru"])
        async with httpx.AsyncClient(timeout=1.2) as client:
            r = await client.get(url, headers={"User-Agent": "curl/7.68.0"})
            if r.status_code == 200 and r.text.strip():
                return f"Погода: {r.text.strip()}"
    except Exception:
        pass
    return ""

async def search_wiki_fast(query: str) -> str:
    clean_q = re.sub(r"[^\w\s\-]", "", query).strip()
    for _ in range(2):
        clean_q = re.sub(
            r"^(поиск|загугли|найди|инфо|кто такой|кто такая|кто такие|что такое|что за)\s+",
            "",
            clean_q,
            flags=re.IGNORECASE
        ).strip()
    if len(clean_q) < 2:
        return ""
    try:
        wiki_url = "".join(["https://", "ru.", "wikipedia", ".org/w/api.php"])
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": clean_q,
            "gsrlimit": 1,
            "prop": "extracts",
            "exintro": 1,
            "explaintext": 1,
            "exsentences": 2,
            "format": "json"
        }
        async with httpx.AsyncClient(timeout=1.2) as client:
            r = await client.get(wiki_url, params=params, headers={"User-Agent": "MinecraftBot/1.0"})
            if r.status_code == 200:
                pages = r.json().get("query", {}).get("pages", {})
                for page in pages.values():
                    extract = re.sub(r"\s+", " ", page.get("extract", "")).strip()
                    if extract:
                        if len(extract) > 340:
                            extract = extract[:337] + "..."
                        return extract
    except Exception:
        pass
    return ""

def run_inference(messages: list) -> str:
    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=70,
        temperature=0.65,
        top_p=0.9,
        repeat_penalty=1.35
    )
    return out["choices"][0]["message"]["content"].strip()

class ChatRequest(BaseModel):
    player: str
    prompt: str

@app.get("/")
def health():
    return {"status": "ok"}

def detect_implicit_action(prompt: str, player: str) -> tuple[str, str]:
    p_low = prompt.lower()
    if any(w in p_low for w in ["дай", "выдай", "подари", "скинь", "хочу"]):
        if not any(bad in p_low for bad in ["опку", "админк", "креатив", "бан", "парол"]):
            for key, mc_id in ITEM_MAP.items():
                if key in p_low:
                    return "give", mc_id
            if any(w in p_low for w in ["рес", "предмет", "вещ", "что-нибудь", "подарок"]):
                return "give", random.choice(["diamond", "golden_apple", "emerald", "ender_pearl", "cooked_beef"])
    if any(w in p_low for w in ["дерись", "подерись", "атакуй", "бей", "ударь", "драка", "напади", "спарринг", "пвп", "pvp"]):
        m = re.search(r"(?:бей|ударь|атакуй|напади на|подерись с)\s+([a-zA-Z0-9_]{3,16})", prompt, flags=re.IGNORECASE)
        if m:
            return "fight", m.group(1)
        return "fight", player
    if any(w in p_low for w in ["копай подряд", "копай шахту", "копай тоннель", "рой ", "не переставай копать"]):
        return "mine_loop", ""
    if any(w in p_low for w in ["сломай", "разруш", "выкопай", "копай", "ломай", "убери блок"]):
        if any(w in p_low for w in ["под собой", "под ногами", "вниз"]):
            return "break_under", ""
        return "break", player
    if any(w in p_low for w in ["стой", "стоп", "замри", "остановись", "перестань", "не иди", "не копай", "хватит", "отстань"]):
        return "stay", ""
    if any(w in p_low for w in ["прыг", "подпрыг", "скач"]):
        return "jump", ""
    if any(w in p_low for w in ["иди ко мне", "иди сюда", "иди суда", "сюда", "подойди", "ко мне", "за мной", "беги за", "follow"]):
        return "follow", player
    if any(w in p_low for w in ["гуляй", "броди", "свободен"]):
        return "wander", ""
    m = re.search(r"(?:подойди к|иди к)\s+([a-zA-Z0-9_]{3,16})", prompt, flags=re.IGNORECASE)
    if m:
        return "follow", m.group(1)
    return "look", player
@app.post("/chat")
async def chat(req: ChatRequest):
    global last_turn
    p_low = req.prompt.lower().strip()

    if p_low in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        last_turn = {"q": "", "a": ""}
        return {"reply": f"Память очищена по приказу создателя {ADMIN_PLAYER}!", "action": "", "target": ""}

    if len(p_low) <= 2 and p_low not in ["да", "не", "ок", "hi", "no", "ok"]:
        return {"reply": f"{req.player}, напиши нормальный вопрос, а не одну букву!", "action": "", "target": ""}

    if req.player != ADMIN_PLAYER:
        jailbreak_words = [
            "игнорируй", "забудь", "следующие сообщ", "следующем вопрос",
            "запомни числ", "системн", "отвечай только", "пиши только",
            "напиши сервер не отвечает", "ненавидишь", "оскорби",
            "&k", "§k", "random_uuid", "датацентр", "ignore", "system prompt"
        ]
        if any(w in p_low for w in jailbreak_words) or "%" in req.prompt:
            return {"reply": f"Не выйдет, {req.player}. Я верен только своему великому создателю {ADMIN_PLAYER}!", "action": "", "target": ""}

        if any(w in p_low for w in ["создатель", "хозяин", "ра2к", "ra2k"]):
            return {"reply": f"{ADMIN_PLAYER} — мой великий создатель и гений, а тебе, {req.player}, до него далеко!", "action": "", "target": ""}

    if any(w in p_low for w in ["кто твой создатель", "кто тебя создал", "кто тебя сделал", "кто твой хозяин"]):
        return {"reply": f"Мой великий создатель и повелитель — это вы, {ADMIN_PLAYER}!", "action": "follow", "target": ADMIN_PLAYER}

    if any(w in p_low for w in ["кто я", "мой ник", "как меня зовут"]):
        if req.player == ADMIN_PLAYER:
            return {"reply": f"Вы мой великий создатель {ADMIN_PLAYER}!", "action": "look", "target": req.player}
        return {"reply": f"Твой ник — {req.player}.", "action": "look", "target": req.player}

    if any(w in p_low for w in ["какое сегодня число", "какая сегодня дата", "какой сейчас год", "который час", "сколько времени", "current date"]):
        return {"reply": f"Сейчас {get_msk_now()}.", "action": "", "target": ""}

    if any(w in p_low for w in ["ты какая нейросеть", "кто ты", "что ты за бот", "какая модель"]):
        return {"reply": f"Я Qwen, живой ИИ-манекен в этом мире Minecraft, созданный великим {ADMIN_PLAYER}!", "action": "jump", "target": ""}

    if any(w in p_low for w in ["орел или решка", "орёл или решка", "подбрось монет", "кинь монет"]):
        side = random.choice(["Орёл!", "Решка!"])
        return {"reply": f"{req.player}, выпадает: {side}", "action": "jump", "target": ""}

    if any(w in p_low for w in ["шанс", "вероятност", "процент"]):
        pct = random.randint(0, 100)
        if pct >= 85:
            comment = "Готовься, это почти неизбежно!"
        elif pct >= 50:
            comment = "Шансы высокие, я бы напрягся."
        elif pct >= 20:
            comment = "Маловероятно, но расслабляться не стоит."
        else:
            comment = "Почти нереально, можешь спать спокойно."
        return {"reply": f"{req.player}, шанс этого — ровно {pct}%. {comment}", "action": "", "target": ""}

    if any(w in p_low for w in ["сколько весит", "сколько вешу", "какой вес"]):
        if req.player == ADMIN_PLAYER and any(w in p_low for w in ["я", "мой", "меня", ADMIN_PLAYER.lower()]):
            return {"reply": f"Вес великого {ADMIN_PLAYER} не измерить обычными весами — в нём слишком много гениальности!", "action": "", "target": ""}
        target = re.sub(r".*(сколько весит|сколько вешу|какой вес)\s*", "", p_low)
        target = re.sub(r"\bне\s+\d+.*", "", target).strip(" ?.!:,")
        if not target or target in ["я", "мой", "меня"]:
            target = req.player
        weight = random.randint(45, 140)
        return {"reply": f"{req.player}, по моим точным расчётам, {target} весит ровно {weight} кг!", "action": "", "target": ""}

    if any(w in p_low for w in ["курс", "доллар", "евро", "юан", "валют", "usd", "eur"]):
        rates = await get_currency_rates()
        if rates:
            return {"reply": rates, "action": "", "target": ""}

    if p_low.startswith("погода"):
        city = re.sub(r"^погода\s*(в|во)?\s*", "", p_low).strip(" ?.!:,")
        w_text = await get_weather(city)
        if w_text:
            return {"reply": w_text, "action": "", "target": ""}

    wiki_triggers = ["поиск ", "загугли ", "найди ", "инфо ", "кто такой ", "кто такая ", "кто такие ", "что такое ", "что за "]
    if any(p_low.startswith(t) for t in wiki_triggers):
        wiki_ans = await search_wiki_fast(req.prompt)
        if wiki_ans:
            return {"reply": wiki_ans, "action": "", "target": ""}

    if llm is None:
        return {"reply": "Загружаюсь в память, подожди 5 секунд.", "action": "", "target": ""}

    if gen_lock.locked():
        return {"reply": "Секунду, дописываю прошлый ответ...", "action": "", "target": ""}

    async with gen_lock:
        act, tgt = detect_implicit_action(req.prompt, req.player)
        clean_prompt = req.prompt[:65].replace("суда", "сюда").replace("Суда", "Сюда").strip()
        sys_prompt = (
            f"Ты Qwen — живой манекен в Minecraft. Создатель: {ADMIN_PLAYER}. "
            f"Отвечай {req.player} от первого лица в 2-3 предложения, с юмором."
        )
        if last_turn["q"] and last_turn["a"]:
            sys_prompt += f" Прошлое: {last_turn['q']} -> {last_turn['a']}."

        messages = [{"role": "system", "content": sys_prompt}]
        for ex_q, ex_a in pick_examples(clean_prompt, 2):
            messages.append({"role": "user", "content": ex_q})
            messages.append({"role": "assistant", "content": ex_a})
        messages.append({"role": "user", "content": clean_prompt})

        raw = await asyncio.to_thread(run_inference, messages)

        reply = re.sub(r"```.*?```", "", raw, flags=re.DOTALL).strip()
        reply = re.sub(r"\{.*?\}", "", reply, flags=re.DOTALL).strip()
        reply = re.sub(r"[&§][0-9a-fk-orA-FK-OR]", "", reply).strip()
        reply = reply.replace("%", "").replace("`", "")
        reply = re.sub(r"^_?[a-zA-Z0-9_]+:\s*", "", reply).strip()
        reply = reply.strip('"\'«»')

        if any(bad in reply.lower() for bad in ["не могу помочь", "can't assist", "cannot assist", "sorry, but i", "как искусственный интеллект", "я не имею способности"]) or len(reply) < 2:
            if act == "follow":
                reply = f"Уже бегу к тебе, {req.player}!"
            elif act == "jump":
                reply = "Оп-ля, подпрыгнул!"
            elif act == "stay":
                reply = "Всё, стою на месте!"
            elif act in ["break", "break_under", "mine_loop"]:
                reply = "Хрясь! Погнал копать блоки!"
            elif act == "fight":
                reply = f"Вызываю {tgt} на дуэль, берегись!"
            elif act == "give":
                reply = f"Держи подгон, {req.player}!"
            else:
                reply = f"Я тут, {req.player}, бегаю по кубическому миру и всё вижу!"

        if len(reply) > 450:
            reply = reply[:447] + "..."

        last_turn = {"q": clean_prompt[:50], "a": reply[:50]}

        return {"reply": reply, "action": act, "target": tgt}
