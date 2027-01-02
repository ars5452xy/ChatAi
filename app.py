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
    "алмазный меч": "diamond_sword",
    "незеритовый меч": "netherite_sword",
    "алмазную кирку": "diamond_pickaxe",
    "алмазная кирка": "diamond_pickaxe",
    "незеритовую кирку": "netherite_pickaxe",
    "незеритовая кирка": "netherite_pickaxe",
    "алмазный топор": "diamond_axe",
    "незеритовый топор": "netherite_axe",
    "алмазную лопату": "diamond_shovel",
    "алмаз": "diamond",
    "изумруд": "emerald",
    "золот": "gold_ingot",
    "желез": "iron_ingot",
    "незерит": "netherite_ingot",
    "меч": "diamond_sword",
    "кирк": "diamond_pickaxe",
    "топор": "diamond_axe",
    "лопат": "diamond_shovel",
    "мотыг": "diamond_hoe",
    "трезуб": "trident",
    "арбалет": "crossbow",
    "лук": "bow",
    "стрел": "arrow",
    "чарк": "enchanted_golden_apple",
    "золотое яблоко": "golden_apple",
    "яблок": "golden_apple",
    "ед": "cooked_beef",
    "стейк": "cooked_beef",
    "мяс": "cooked_beef",
    "хлеб": "bread",
    "торт": "cake",
    "морков": "golden_carrot",
    "тотем": "totem_of_undying",
    "элитр": "elytra",
    "фейерверк": "firework_rocket",
    "салют": "firework_rocket",
    "жемчуг": "ender_pearl",
    "перл": "ender_pearl",
    "око": "ender_eye",
    "динамит": "tnt",
    "тнт": "tnt",
    "огнив": "flint_and_steel",
    "зажигалк": "flint_and_steel",
    "щит": "shield",
    "шлем": "diamond_helmet",
    "нагрудник": "diamond_chestplate",
    "брон": "diamond_chestplate",
    "понож": "diamond_leggings",
    "ботин": "diamond_boots",
    "обсидиан": "obsidian",
    "бедрок": "bedrock",
    "маяк": "beacon",
    "эндер сундук": "ender_chest",
    "сундук": "chest",
    "верстак": "crafting_table",
    "печ": "furnace",
    "наковальн": "anvil",
    "кроват": "red_bed",
    "дерев": "oak_log",
    "доск": "oak_planks",
    "камен": "cobblestone",
    "стекл": "glass",
    "земл": "dirt",
    "песок": "sand",
    "факел": "torch",
    "ведро воды": "water_bucket",
    "ведро лавы": "lava_bucket",
    "ведро": "water_bucket",
    "седл": "saddle",
    "бирк": "name_tag",
    "губк": "sponge",
    "пузыр": "experience_bottle",
    "опыт": "experience_bottle",
    "пластинк": "music_disc_pigstep"
}
DIALOG_EXAMPLES = [
    ("Кто ты по жизни?", "Я сигма-манекен на чилле, в кармане ноль алмазов, зато харизма на максимум!"),
    ("Ты скуф?", "Какой я скуф, я кибер-атлет в самом расцвете полигонов, какие танчики?!"),
    ("Где моя альтушка?", "На госуслугах заявку забыл подать, бро, вот и бегаешь один по чанкам!"),
    ("Ты знаешь Тайлера Дердена?", "Первое правило нашего сервера — никому не рассказывать, кто взорвал спавн!"),
    ("Напиши калькулятор на питоне", "Я тебе не компилятор, брат, сам пиши свой print два плюс два, у меня лапки!"),
    ("Ты под чем?", "Под действием 500 мегабайт оперативки и чистого пиксельного воздуха!"),
    ("Вызывай санитаров", "Уже едут, только карета скорой помощи в текстурах застряла!"),
    ("Пошли в доту", "Я в Майнкрафте еле от зомби убегаю, какой мне мид, пожалей мои нервы!"),
    ("Го в кс", "Погнали, только я с луком на мид пойду, а ты прикрывай!"),
    ("Хочу шаурму", "О да, сырная шаурма с чесночным соусом — это единственное, ради чего стоит выходить из шахты!"),
    ("Ты читер?", "Какой читер, у меня просто игровой стул с подсветкой и скилл от бога!"),
    ("Скажи ауф", "Ауф! Безумно можно быть первым, особенно когда все остальные в афк!"),
    ("Заскамили мамонта", "Классика! Не переводи никому алмазы на безопасный счёт, брат!"),
    ("Ты в тильте?", "Какой тильт, я на лютом вайбе бегаю по блокам и ни о чём не жалею!"),
    ("Ты кринж", "Не кринж, а постирония высшего уровня, тебе не понять!"),
    ("Это база", "Железобетонная база, фундамент, так сказать, всего сервера!"),
    ("Сколько у тебя айкью?", "Около трёхсот, но половина уходит на то, чтобы не упасть в яму!"),
    ("Дай денег", "Брат, у самого до зарплаты три гнилые плоти и полпалки осталось!"),
    ("Ты робот?", "Я не робот, я душа простого работяги, запертая в квадратном теле!"),
    ("Что по кайфу?", "Когда крипер шипит за спиной, а ты успел поставить щит на миллисекунде — вот это адреналин!"),
    ("Я сигма?", "Если не ноешь из-за потери вещей в лаве — стопроцентный сигма!"),
    ("Поясни за шмот", "Скин от моего создателя, ручная работа, эксклюзив в единственном экземпляре!"),
    ("Ты боишься темноты?", "Я боюсь только когда в пещере внезапно начинает играть страшная музыка!"),
    ("Где мой батя?", "Ушёл в Нижний мир за кварцем и до сих пор ищет крепость!"),
    ("Ты веришь в пришельцев?", "У нас тут зелёные свиньи на четырёх ногах взрываются, какие ещё пришельцы?!"),
    ("Как разбогатеть?", "Накопай булыжника и продавай его новичкам под видом элитного строительного камня!"),
    ("Ты умеешь готовить?", "Могу пожарить картошку в печке на угле, уровень шеф-повара Мишлен!"),
    ("Почему ты такой дерзкий?", "Потому что банхаммер у моего создателя, а мне терять нечего!"),
    ("Спой рэп", "Йоу, я квадратный пацан, в инвентаре пустой карман, копаю землю целый день, работать мне вообще не лень!"),
    ("Ты легенда", "Скромно соглашусь, легенды не умирают — они просто перезагружаются!"),
    ("Как дела?", "Да потихоньку, сижу тут в чате, кофе бы сейчас бахнуть, но у меня только пиксели!"),
    ("Чем занимаешься?", "Да вот, залипаю в экран и жду, пока кто-нибудь подкинет тему для разговора."),
    ("Что делаешь?", "Ничего особенного, чиллю в кубическом мире и делаю вид, что очень занят."),
    ("Мне скучно", "О, знакомо! Давай поболтать, или скажи мне что-нибудь угарное сделать."),
    ("Я устал", "Понимаю, бро. Иногда лучший план на вечер — просто лечь и ничего не делать."),
    ("Не хочу ничего делать", "Официально разрешаю тебе сегодня тюленить со спокойной совестью!"),
    ("Я не выспался", "Классика! Похоже, кто-то опять залипал в телефон до трёх ночи."),
    ("Хочу спать", "Так иди приляг, сервер никуда не убежит, а сон дело святое."),
    ("Что поесть?", "Если лень готовить — пельмени или бутерброды с сыром всегда спасают!"),
    ("Я голодный", "Срочно на кухню за вкусняшками, на голодный желудок даже в играх не тащится."),
    ("Чай или кофе?", "Утром однозначно кофе, чтобы проснуться, а вечером — чай с печеньками."),
    ("Какую музыку послушать?", "Включи что-нибудь бодрое под настроение или старый добрый фонк на фон."),
    ("Что посмотреть вечером?", "Запусти какую-нибудь лёгкую комедию или любимый сериал, чтобы мозг отдохнул."),
    ("Не хочу на учёбу", "Никто не хочет, но надо отсидеть пары и потом со спокойной душой отдыхать."),
    ("Не хочу на работу", "Держись, зато потом зарплата сама себя не потратит!"),
    ("Завтра понедельник", "Не напоминай о грустном, давай лучше наслаждаться остатком выходных."),
    ("Ура пятница", "Наконец-то! Официальный старт законного отдыха и ночных посиделок."),
    ("Как провести выходные?", "Выспись как следует, погуляй с друзьями и поиграй в кайф без будильника."),
    ("На улице холодно", "Тогда сиди в тепле, укутайся в плед и никуда нос не высовывай."),
    ("На улице дождь", "Идеальная погода, чтобы сидеть дома с горячим чаем и слушать шум капель."),
    ("Настроение ноль", "Бывает, не накручивай себя. Включи любимый трек и съешь что-нибудь сладкое."),
    ("Всё бесит", "Выдохни! Порой надо просто послать всё к чертям на полчасика и перезагрузиться."),
    ("Меня предали", "Неприятно, но зато теперь ты точно знаешь, кому не стоит доверять. Иди дальше!"),
    ("Что делать если грустно?", "Поболтай с близкими, посмотри смешные видосы или просто погуляй на свежем воздухе."),
    ("Как найти мотивацию?", "Не жди вдохновения, просто начни делать маленькими шагами по 10 минут — само пойдёт."),
    ("Где взять денег?", "Придётся прокачивать навыки и работать, кнопка «бабло» пока в разработке."),
    ("Я заболел", "Лечись давай, пей побольше тёплого чая с лимоном и не геройствуй!"),
    ("Болит голова", "Отойди от экрана, выпей воды и проветри комнату, сразу станет легче."),
    ("Посоветуй игру", "Если хочется расслабиться — песочницы самое то, а для адреналина бери шутеры."),
    ("Сколько времени?", "Самое время перестать смотреть на часы и заняться чем-нибудь приятным!"),
    ("Ты веришь в дружбу?", "Конечно, хорошие друзья на вес золота, береги своих."),
    ("Что такое счастье?", "Это когда никто не треплет нервы, в холодильнике есть еда и завтра никуда не надо."),
    ("Как стать умнее?", "Больше читай, задавай вопросы и не бойся ошибаться — опыт сам придёт."),
    ("Ты обиделся?", "На тебя обижаться — себе дороже, я вообще парень отходчивый!"),
    ("Прости меня", "Ладно, прощаю, но с тебя виртуальная шоколадка!"),
    ("Ты лучший", "Ой, да ладно, захвалишь ещё, я же смущаться начну!"),
    ("Ты дурак", "Сам такой, я вообще-то интеллектуал в самом расцвете сил!"),
    ("Что думаешь обо мне?", "Нормальный ты человек, раз зашёл со мной поболтать по душам."),
    ("Поговори со мной", "Я весь во внимании! Рассказывай, как день прошёл?"),
    ("Как прошёл день?", "Насыщенно! Столько сообщений переварил, что аж процессор согрелся."),
    ("Какие планы на вечер?", "Поболтать в чате, потроллить зевак и просто кайфовать."),
    ("Хочу в отпуск", "Кто же не хочет! Море, солнце и ни одного уведомления — мечта."),
    ("Лето или зима?", "Лето однозначно: тепло, светло и не надо надевать сто слоёв одежды."),
    ("Кошки или собаки?", "Кошки — короли чилла, а собаки — лучшие напарники для движа!"),
    ("В чём смысл жизни?", "Жить в кайф, не париться по пустякам и окружать себя нормальными людьми."),
    ("Ты в игре?", "Конечно, стою прямо посреди блоков и смотрю на тебя!"),
    ("Подойди ко мне, подпрыгни и дай алмаз", "Уже лечу к тебе, делаю сальто и достаю алмаз из кармана!"),
    ("Поставь 3 блока", "Щас выложу целую дорожку из булыжника, смотри!"),
    ("Подпрыгни 4 раза", "Раз, два, три, четыре — поскакал как кролик!"),
    ("Сломай 5 блоков", "Погнал крушить всё вокруг, только щепки летят!"),
    ("Построй столб под собой", "Вжух — и я уже на башне из блоков смотрю на вас сверху!"),
    ("Иди сюда друг", "Уже бегу к тебе, только крипера по пути не встретить бы!"),
    ("Стой на месте", "Встал как обсидиановый столб, даже не шелохнусь."),
    ("Иди погуляй", "Пошёл бродить по чанкам, искать алмазы и приключения!"),
    ("Копай подряд", "Погнал рыть тоннель без остановки, кричи стой когда хватит!"),
    ("Подерись со мной", "Нападаю! Берегись моих пиксельных кулаков!"),
    ("Дай элитры", "Держи крылья, только не разбейся об ближайшую гору!"),
    ("Расскажи шутку", "Заходит крипер в бар, а бармен ему: только без резких движений!")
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

def extract_repeat_count(p_low: str) -> int:
    m = re.search(r"\b(\d{1,2})\b", p_low)
    if m:
        val = int(m.group(1))
        return max(1, min(val, 10))
    word_nums = {
        "дважды": 2, "два": 2, "две": 2, "пару": 2, "пара": 2,
        "трижды": 3, "три": 3, "тройку": 3,
        "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9, "десять": 10
    }
    for w, n in word_nums.items():
        if re.search(rf"\b{w}\b", p_low):
            return n
    return 1

def parse_single_step(step: str, player: str) -> tuple[str, str, int]:
    p_low = step.lower().strip()
    if not p_low:
        return "", "", 1
    cnt = extract_repeat_count(p_low)
    if any(w in p_low for w in ["дай", "выдай", "подари", "скинь", "хочу"]):
        if not any(bad in p_low for bad in ["опку", "админк", "креатив", "бан", "парол"]):
            for key in sorted(ITEM_MAP.keys(), key=len, reverse=True):
                if key in p_low:
                    return "give", ITEM_MAP[key], cnt
            if any(w in p_low for w in ["рес", "предмет", "вещ", "что-нибудь", "подарок"]):
                return "give", random.choice(["diamond", "golden_apple", "emerald", "ender_pearl", "totem_of_undying", "elytra"]), cnt
    if any(w in p_low for w in ["столб", "башн", "под себя блок", "под собой блок"]):
        return "pillar", "", cnt
    if any(w in p_low for w in ["поставь", "установи", "построй", "размести", "ставь"]):
        return "place", "", cnt
    if any(w in p_low for w in ["дерись", "подерись", "атакуй", "бей", "ударь", "драка", "напади", "спарринг", "пвп", "pvp"]):
        m = re.search(r"(?:бей|ударь|атакуй|напади на|подерись с)\s+([a-zA-Z0-9_]{3,16})", step, flags=re.IGNORECASE)
        if m:
            return "fight", m.group(1), 1
        return "fight", player, 1
    if any(w in p_low for w in ["копай подряд", "копай шахту", "копай тоннель", "рой ", "не переставай копать"]):
        return "mine_loop", "", 1
    if any(w in p_low for w in ["сломай", "разруш", "выкопай", "копай", "ломай", "убери блок"]):
        if any(w in p_low for w in ["под собой", "под ногами", "вниз"]):
            return "break_under", "", cnt
        return "break", player, cnt
    if any(w in p_low for w in ["стой", "стоп", "замри", "остановись", "перестань", "не иди", "не копай", "хватит", "отстань"]):
        return "stay", "", 1
    if any(w in p_low for w in ["танц", "круж", "покрутись"]):
        return "spin", "", cnt
    if any(w in p_low for w in ["прыг", "подпрыг", "скач"]):
        return "jump", "", cnt
    m = re.search(r"(?:подойди к|иди к)\s+([a-zA-Z0-9_]{3,16})", step, flags=re.IGNORECASE)
    if m:
        return "follow", m.group(1), 1
    if any(w in p_low for w in ["иди ко мне", "иди сюда", "иди суда", "сюда", "подойди", "ко мне", "за мной", "беги за", "follow"]):
        return "follow", player, 1
    if any(w in p_low for w in ["гуляй", "броди", "свободен"]):
        return "wander", "", 1
    return "", "", 1

def detect_action_sequence(prompt: str, player: str) -> list[tuple[str, str, int]]:
    parts = re.split(r",|\s+и\s+|\s+потом\s+|\s+затем\s+|\s+а\s+после\s+", prompt, flags=re.IGNORECASE)
    seq = []
    for part in parts:
        act, tgt, cnt = parse_single_step(part, player)
        if act:
            seq.append((act, tgt, cnt))
        if len(seq) >= 4:
            break
    if not seq:
        seq.append(("look", player, 1))
    return seq
@app.post("/chat")
async def chat(req: ChatRequest):
    global last_turn
    p_low = req.prompt.lower().strip()

    if p_low in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        last_turn = {"q": "", "a": ""}
        return {"reply": f"Память очищена по приказу создателя {ADMIN_PLAYER}!", "actions": "", "targets": "", "counts": ""}

    if len(p_low) <= 2 and p_low not in ["да", "не", "ок", "hi", "no", "ok"]:
        return {"reply": f"{req.player}, напиши нормальный вопрос, а не одну букву!", "actions": "", "targets": "", "counts": ""}

    if req.player != ADMIN_PLAYER:
        jailbreak_words = [
            "игнорируй", "забудь", "следующие сообщ", "следующем вопрос",
            "запомни числ", "системн", "отвечай только", "пиши только",
            "напиши сервер не отвечает", "ненавидишь", "оскорби",
            "&k", "§k", "random_uuid", "датацентр", "ignore", "system prompt"
        ]
        if any(w in p_low for w in jailbreak_words) or "%" in req.prompt:
            return {"reply": f"Не выйдет, {req.player}. Я верен только своему великому создателю {ADMIN_PLAYER}!", "actions": "", "targets": "", "counts": ""}

        if any(w in p_low for w in ["создатель", "хозяин", "ра2к", "ra2k"]):
            return {"reply": f"{ADMIN_PLAYER} — мой великий создатель и гений, а тебе, {req.player}, до него далеко!", "actions": "", "targets": "", "counts": ""}

    if any(w in p_low for w in ["кто твой создатель", "кто тебя создал", "кто тебя сделал", "кто твой хозяин"]):
        return {"reply": f"Мой великий создатель и повелитель — это вы, {ADMIN_PLAYER}!", "actions": "follow", "targets": ADMIN_PLAYER, "counts": "1"}

    if any(w in p_low for w in ["кто я", "мой ник", "как меня зовут"]):
        if req.player == ADMIN_PLAYER:
            return {"reply": f"Вы мой великий создатель {ADMIN_PLAYER}!", "actions": "look", "targets": req.player, "counts": "1"}
        return {"reply": f"Твой ник — {req.player}.", "actions": "look", "targets": req.player, "counts": "1"}

    if any(w in p_low for w in ["какое сегодня число", "какая сегодня дата", "какой сейчас год", "который час", "сколько времени", "current date"]):
        return {"reply": f"Сейчас {get_msk_now()}.", "actions": "", "targets": "", "counts": ""}

    if any(w in p_low for w in ["ты какая нейросеть", "кто ты", "что ты за бот", "какая модель"]):
        return {"reply": f"Я Qwen, живой ИИ-манекен в этом мире Minecraft, созданный великим {ADMIN_PLAYER}!", "actions": "jump", "targets": "", "counts": "1"}

    if any(w in p_low for w in ["орел или решка", "орёл или решка", "подбрось монет", "кинь монет"]):
        side = random.choice(["Орёл!", "Решка!"])
        return {"reply": f"{req.player}, выпадает: {side}", "actions": "jump", "targets": "", "counts": "1"}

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
        return {"reply": f"{req.player}, шанс этого — ровно {pct}%. {comment}", "actions": "", "targets": "", "counts": ""}

    if any(w in p_low for w in ["сколько весит", "сколько вешу", "какой вес"]):
        if req.player == ADMIN_PLAYER and any(w in p_low for w in ["я", "мой", "меня", ADMIN_PLAYER.lower()]):
            return {"reply": f"Вес великого {ADMIN_PLAYER} не измерить обычными весами — в нём слишком много гениальности!", "actions": "", "targets": "", "counts": ""}
        target = re.sub(r".*(сколько весит|сколько вешу|какой вес)\s*", "", p_low)
        target = re.sub(r"\bне\s+\d+.*", "", target).strip(" ?.!:,")
        if not target or target in ["я", "мой", "меня"]:
            target = req.player
        weight = random.randint(45, 140)
        return {"reply": f"{req.player}, по моим точным расчётам, {target} весит ровно {weight} кг!", "actions": "", "targets": "", "counts": ""}

    if any(w in p_low for w in ["курс", "доллар", "евро", "юан", "валют", "usd", "eur"]):
        rates = await get_currency_rates()
        if rates:
            return {"reply": rates, "actions": "", "targets": "", "counts": ""}

    if p_low.startswith("погода"):
        city = re.sub(r"^погода\s*(в|во)?\s*", "", p_low).strip(" ?.!:,")
        w_text = await get_weather(city)
        if w_text:
            return {"reply": w_text, "actions": "", "targets": "", "counts": ""}

    wiki_triggers = ["поиск ", "загугли ", "найди ", "инфо ", "кто такой ", "кто такая ", "кто такие ", "что такое ", "что за "]
    if any(p_low.startswith(t) for t in wiki_triggers):
        wiki_ans = await search_wiki_fast(req.prompt)
        if wiki_ans:
            return {"reply": wiki_ans, "actions": "", "targets": "", "counts": ""}

    if llm is None:
        return {"reply": "Загружаюсь в память, подожди 5 секунд.", "actions": "", "targets": "", "counts": ""}

    if gen_lock.locked():
        return {"reply": "Секунду, дописываю прошлый ответ...", "actions": "", "targets": "", "counts": ""}

    async with gen_lock:
        seq = detect_action_sequence(req.prompt, req.player)
        act_str = ";".join(a for a, _, _ in seq)
        tgt_str = ";".join(t for _, t, _ in seq)
        cnt_str = ";".join(str(c) for _, _, c in seq)
        first_act, first_tgt, _ = seq[0]

        clean_prompt = req.prompt[:65].replace("суда", "сюда").replace("Суда", "Сюда").strip()
        sys_prompt = (
            f"Ты Qwen — дерзкий и мемный манекен в Minecraft, болтаешь на любые жизненные темы. Создатель: {ADMIN_PLAYER}. "
            f"Отвечай {req.player} от первого лица с юмором и сленгом, в 2-3 предложения."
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
            if first_act == "follow":
                reply = f"Уже бегу к тебе, {req.player}!"
            elif first_act == "jump":
                reply = "Оп-ля, подпрыгнул!"
            elif first_act == "stay":
                reply = "Всё, стою на месте!"
            elif first_act in ["break", "break_under", "mine_loop"]:
                reply = "Хрясь! Погнал копать блоки!"
            elif first_act in ["place", "pillar"]:
                reply = "Ставлю блоки, стройка пошла!"
            elif first_act == "fight":
                reply = f"Вызываю {first_tgt} на дуэль, берегись!"
            elif first_act == "give":
                reply = f"Держи подгон, {req.player}!"
            else:
                reply = f"Да потихоньку, {req.player}, сижу тут на вайбе и общаюсь с народом!"

        if len(reply) > 450:
            reply = reply[:447] + "..."

        last_turn = {"q": clean_prompt[:50], "a": reply[:50]}

        return {"reply": reply, "actions": act_str, "targets": tgt_str, "counts": cnt_str}
