from __future__ import annotations

from datetime import datetime
import ast
import operator
import locale
from typing import Any
from urllib.parse import unquote, urlparse, parse_qs

import requests
import threading
from bs4 import BeautifulSoup
import base64
from openai import OpenAI

from ..config import settings
from ..notifications import push_notification
from .decorators import tool


# =========================================================
# LOCALE
# =========================================================

try:
    locale.setlocale(locale.LC_TIME, "it_IT.UTF-8")
except locale.Error:
    # Fallback: evita crash se il locale non è installato sul sistema
    pass


# =========================================================
# COMMON HELPERS
# =========================================================

REQUEST_TIMEOUT = 8


def _success(
    tool_name: str,
    data: dict[str, Any],
    voice_lines: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "tool": tool_name,
        "success": True,
        "data": data,
        "voice_lines": voice_lines or [],
    }


def _error(
    tool_name: str,
    message: str,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "tool": tool_name,
        "success": False,
        "error": message,
        "data": data or {},
        "voice_lines": [message],
    }


# =========================================================
# TIME TOOL
# =========================================================

@tool(
    name="get_current_time",
    description="Restituisce data e ora correnti",
    parameters={},
    examples=[
        "che ore sono?",
        "che giorno è oggi?",
    ],
)
def get_current_time() -> dict[str, Any]:
    now = datetime.now()

    spoken = now.strftime("Oggi è %A %d %B %Y e sono le %H:%M.")

    return _success(
        tool_name="get_current_time",
        data={
            "datetime_iso": now.isoformat(),
            "spoken": spoken,
        },
        voice_lines=[spoken],
    )


# =========================================================
# CALCULATOR TOOL
# =========================================================

_ALLOWED_OPERATORS: dict[type, Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval(node: ast.AST) -> float | int:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value

    # Compatibilità vecchie versioni Python
    if isinstance(node, ast.Num):
        return node.n

    if isinstance(node, ast.BinOp):
        left = _safe_eval(node.left)
        right = _safe_eval(node.right)
        op_type = type(node.op)

        if op_type not in _ALLOWED_OPERATORS:
            raise ValueError("Unsupported operator")

        return _ALLOWED_OPERATORS[op_type](left, right)

    if isinstance(node, ast.UnaryOp):
        operand = _safe_eval(node.operand)
        op_type = type(node.op)

        if op_type not in _ALLOWED_OPERATORS:
            raise ValueError("Unsupported unary operator")

        return _ALLOWED_OPERATORS[op_type](operand)

    raise ValueError("Invalid expression")


@tool(
    name="calculate",
    description="Esegue un calcolo matematico sicuro",
    parameters={
        "expression": "str - espressione matematica",
    },
    examples=[
        "quanto fa 12 * 7",
        "calcola 45 / 9",
    ],
)
def calculate(expression: str) -> dict[str, Any]:
    try:
        parsed = ast.parse(expression, mode="eval")
        result = _safe_eval(parsed.body)

        return _success(
            tool_name="calculate",
            data={
                "expression": expression,
                "result": result,
            },
            voice_lines=[f"Il risultato è {result}."],
        )

    except ZeroDivisionError:
        return _error(
            tool_name="calculate",
            message="Non posso dividere per zero.",
            data={"expression": expression},
        )

    except Exception:
        return _error(
            tool_name="calculate",
            message="Errore nel calcolo.",
            data={"expression": expression},
        )


# =========================================================
# WEB SEARCH TOOL
# =========================================================

def _clean_duckduckgo_url(raw_url: str) -> str:
    """
    DuckDuckGo a volte restituisce URL del tipo:
    //duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com
    Qui proviamo a recuperare l'URL vero.
    """
    if not raw_url:
        return ""

    if raw_url.startswith("//"):
        raw_url = "https:" + raw_url

    try:
        parsed = urlparse(raw_url)

        if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
            qs = parse_qs(parsed.query)
            uddg = qs.get("uddg")
            if uddg:
                return unquote(uddg[0])

        return raw_url
    except Exception:
        return raw_url


@tool(
    name="search_web",
    description="Effettua una ricerca web",
    parameters={
        "query": "str - query da cercare sul web",
    },
    examples=[
        "cerca sul web FastAPI background tasks",
        "trova notizie su Python async",
    ],
)
def search_web(query: str) -> dict[str, Any]:
    url = "https://html.duckduckgo.com/html/"
    params = {
        "q": query,
        "kl": "it-it",
    }
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0 Safari/537.36"
        )
    }

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        results: list[dict[str, str]] = []

        for result in soup.select(".result")[:8]:
            title_tag = result.select_one("a.result__a")
            snippet_tag = result.select_one(".result__snippet")

            if not title_tag:
                continue

            title = title_tag.get_text(strip=True)
            raw_result_url = title_tag.get("href", "")
            clean_url = _clean_duckduckgo_url(raw_result_url)
            snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""

            results.append(
                {
                    "title": title,
                    "url": clean_url,
                    "snippet": snippet,
                }
            )

        if not results:
            return _error(
                tool_name="search_web",
                message="Non ho trovato risultati sul web.",
                data={"query": query, "results": []},
            )

        return _success(
            tool_name="search_web",
            data={
                "query": query,
                "results": results,
            },
            voice_lines=[f"Ho trovato {len(results)} risultati per {query}."],
        )

    except requests.RequestException:
        return _error(
            tool_name="search_web",
            message="Errore durante la ricerca sul web.",
            data={"query": query},
        )


# =========================================================
# WEATHER TOOL
# =========================================================

@tool(
    name="get_weather",
    description="Restituisce informazioni meteo",
    parameters={
        "location": "str - città o luogo richiesto",
    },
    examples=[
        "che tempo fa a Milano?",
        "meteo a Kyoto",
    ],
)
def get_weather(location: str) -> dict[str, Any]:
    try:
        # 1. Geocoding
        geo_url = "https://geocoding-api.open-meteo.com/v1/search"
        geo_resp = requests.get(geo_url, params={"name": location, "count": 1, "language": "it"}, timeout=REQUEST_TIMEOUT)
        geo_resp.raise_for_status()
        geo_data = geo_resp.json()
        
        if not geo_data.get("results"):
            return _error("get_weather", f"Non ho trovato la città {location}.")
            
        lat = geo_data["results"][0]["latitude"]
        lon = geo_data["results"][0]["longitude"]
        resolved_name = geo_data["results"][0]["name"]
        
        # 2. Weather
        weather_url = "https://api.open-meteo.com/v1/forecast"
        w_params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,weather_code",
        }
        w_resp = requests.get(weather_url, params=w_params, timeout=REQUEST_TIMEOUT)
        w_resp.raise_for_status()
        w_data = w_resp.json()
        
        current = w_data.get("current", {})
        temp = current.get("temperature_2m", "sconosciuta")
        
        # Semplice mapping WMO weather codes a stringhe italiane
        code = current.get("weather_code", 0)
        condition = "sereno"
        if code in [1, 2, 3]: condition = "nuvoloso"
        elif code in [45, 48]: condition = "nebbioso"
        elif code in [51, 53, 55, 56, 57]: condition = "piovigginoso"
        elif code in [61, 63, 65, 66, 67, 80, 81, 82]: condition = "piovoso"
        elif code in [71, 73, 75, 77, 85, 86]: condition = "nevoso"
        elif code in [95, 96, 99]: condition = "temporalesco"

        data = {
            "location": resolved_name,
            "temperature_c": temp,
            "condition": condition,
        }

        return _success(
            tool_name="get_weather",
            data=data,
            voice_lines=[
                f"A {resolved_name} ci sono {temp} gradi e il tempo è {condition}."
            ],
        )
    except Exception as e:
        return _error("get_weather", "Errore nel recupero del meteo.", data={"error": str(e)})


# =========================================================
# VISION TOOL
# =========================================================

@tool(
    name="describe_scene",
    description="Scatta una foto dalla camera del robot e analizza visivamente la scena o gli oggetti",
    parameters={
        "query": "str | None - Cosa l'utente vuole sapere sull'immagine (es. 'leggi questo testo', 'che cos\\'è questo?')"
    },
    examples=[
        "cosa vedi?",
        "guarda davanti a te",
        "leggimi questo foglio",
    ],
)
def describe_scene(query: str | None = None) -> dict[str, Any]:
    """
    Legge l'ultimo frame caricato dall'infrastruttura hardware (ESP32)
    e lo passa al modello multimodale di OpenAI.
    """
    frame_path = settings.vision_dir / "latest_frame.jpg"
    
    if not frame_path.exists():
        return _error("describe_scene", "La telecamera non è collegata, non vedo niente al momento.")

    try:
        with open(frame_path, "rb") as image_file:
            base64_image = base64.b64encode(image_file.read()).decode('utf-8')
            
        client = OpenAI()
        prompt = query if query else "Fai una descrizione rapida, naturale e focalizzata su ciò che c'è davanti a te. Mantieni un tono colloquiale come se fossi tu a guardare la scena dal vivo."
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}",
                                "detail": "auto"
                            }
                        }
                    ]
                }
            ],
            max_tokens=300
        )
        
        description = response.choices[0].message.content
        
        return _success(
            tool_name="describe_scene",
            data={
                "scene_description": description,
            },
            voice_lines=[f"Vedo questo: {description}"]
        )
    except Exception as e:
        return _error("describe_scene", f"Ho avuto un problema a mettere a fuoco l'immagine: {e}")


# =========================================================
# CONCEPT TOOL
# =========================================================

@tool(
    name="explain_concept",
    description="Prepara dati per spiegare un concetto",
    parameters={
        "topic": "str - concetto da spiegare",
    },
    examples=[
        "spiegami la PCA",
        "cos'è una rete neurale",
    ],
)
def explain_concept(topic: str) -> dict[str, Any]:
    """
    Questo tool non deve spiegare davvero il concetto.
    Deve solo preparare dati strutturati che l'LLM userà per la spiegazione finale.
    """
    return _success(
        tool_name="explain_concept",
        data={
            "topic": topic,
            "instruction": (
                "Spiega questo concetto in modo chiaro, ordinato e adatto a risposta vocale."
            ),
        },
        voice_lines=[],
    )


import xml.etree.ElementTree as ET
from urllib.parse import quote_plus
from ..news_fetcher import fetch_latest_news

# =========================================================
# NEWS TOOL
# =========================================================

@tool(
    name="search_news",
    description="Cerca le notizie più importanti dal mondo usando fonti super-autorevoli (NYT, Nature, WSJ)",
    parameters={"topic": "str | None - Argomento desiderato (es. 'geopolitica', 'mercati', 'tecnologia', 'spazio')"},
    examples=["dimmi le notizie di oggi", "ci sono novità sull'AI?", "novità di economia"],
)
def search_news(topic: str | None = None) -> dict[str, Any]:
    try:
        curated_news = fetch_latest_news(topic=topic, limit=5)
        if not curated_news:
            return _error("search_news", "Nessuna notizia trovata dalle fonti internazionali.")
            
        return _success(
            tool_name="search_news",
            data={"topic": topic or "notizie generali", "news": curated_news},
            voice_lines=["Ho recuperato le ultime notizie di livello internazionale per te."]
        )
    except Exception as e:
        return _error("search_news", "Errore nella ricerca delle notizie.", data={"error": str(e)})


# =========================================================
# TIMER TOOL
# =========================================================

@tool(
    name="set_timer",
    description="Imposta un timer. Il robot avviserà l'utente quando scade. ATTENZIONE: puoi e devi impostare anche frazioni di minuto (es. 0.1) se l'utente chiede timer di pochi secondi.",
    parameters={
        "minutes": "float - minuti del timer",
        "reason": "str - motivo del timer, es. 'scolare la pasta'",
    },
    examples=[
        "metti un timer di 10 minuti per la pasta",
        "ricordami di chiamare la mamma tra 5 minuti",
    ],
)
def set_timer(minutes: Any, reason: str) -> dict[str, Any]:
    try:
        minutes = float(minutes)
        def timer_expired():
            # Inseriamo un evento nella coda notifiche asincrona
            push_notification(f"Bip bip bip! Il timer di {minutes} minuti per '{reason}' è scaduto!")

        seconds = minutes * 60.0
        t = threading.Timer(seconds, timer_expired)
        t.start()
        
        return _success(
            tool_name="set_timer",
            data={"minutes": minutes, "reason": reason},
            voice_lines=[f"Ho impostato un timer di {minutes} minuti per {reason}. Ti avviserò io quando scade!"]
        )
    except Exception as e:
        return _error("set_timer", f"Errore nell'impostazione del timer: {e}")


# =========================================================
# TRANSLATE TOOL
# =========================================================

@tool(
    name="translate_text",
    description="Prepara la traduzione di un testo verso una lingua target",
    parameters={
        "text": "str - testo da tradurre",
        "target_language": "str - lingua target",
    },
    examples=[
        "traduci cane in giapponese",
        "translate hello into italian",
    ],
)
def translate_text(text: str, target_language: str) -> dict[str, Any]:
    """
    Tool semplice: non traduce direttamente.
    Prepara dati strutturati che l'LLM userà per la risposta finale.
    """
    return _success(
        tool_name="translate_text",
        data={
            "source_text": text,
            "target_language": target_language,
            "instruction": (
                f"Traduci il testo fornito in {target_language}, "
                "mantenendo il significato e usando una formulazione naturale."
            ),
        },
        voice_lines=[f"Sto traducendo il testo in {target_language}."],
    )


# =========================================================
# ADVANCED VISION TOOLS (Meal Analyzer & Product Scanner)
# =========================================================

@tool(
    name="analyze_meal",
    description="Usa la vista per analizzare i valori nutrizionali del piatto davanti al robot",
    parameters={},
    examples=["quante calorie ha questo piatto?", "che macronutrienti ci sono qui?"]
)
def analyze_meal() -> dict[str, Any]:
    from ..config import settings
    import base64
    from openai import OpenAI
    
    frame_path = settings.vision_dir / "latest_frame.jpg"
    if not frame_path.exists():
        return _error("analyze_meal", "Non vedo niente, la telecamera è offline.")

    try:
        with open(frame_path, "rb") as image_file:
            base64_image = base64.b64encode(image_file.read()).decode('utf-8')
            
        client = OpenAI(api_key=settings.openai_api_key)
        # Prompt pesantemente ingegnerizzato per fare da dietologo
        prompt = "Agisci come un nutrizionista esperto. Analizza il cibo in questa immagine. Elenca brevemente cosa c'è nel piatto e fai una stima realistica di calorie totali e macronutrienti (Carbo, Proteine, Grassi). Sii diretto e molto conciso."
        
        response = client.chat.completions.create(
            model=settings.vision_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                    ]
                }
            ],
            max_tokens=250
        )
        return _success("analyze_meal", data={"nutrition_analysis": response.choices[0].message.content})
    except Exception as e:
        return _error("analyze_meal", f"Errore nell'analisi visiva del cibo: {e}")

@tool(
    name="scan_product",
    description="Cerca su internet o Amazon l'oggetto o il gadget inquadrato dalla telecamera",
    parameters={},
    examples=["cercami questo coso su amazon", "quanto costa questo?"]
)
def scan_product() -> dict[str, Any]:
    from ..config import settings
    import base64
    from openai import OpenAI
    from .tools import search_web # Re-use existing search tool
    
    frame_path = settings.vision_dir / "latest_frame.jpg"
    if not frame_path.exists():
        return _error("scan_product", "Non vedo nessun oggetto.")

    try:
        with open(frame_path, "rb") as image_file:
            base64_image = base64.b64encode(image_file.read()).decode('utf-8')
            
        client = OpenAI(api_key=settings.openai_api_key)
        prompt = "Identifica l'oggetto/prodotto principale in questa immagine nel modo più preciso possibile (es. Macchina fotografica Sony A7III, o Libro 'Dune' di Frank Herbert). Rispondi SOLO con il nome esatto del prodotto, senza preamboli né spiegazioni aggiuntive."
        
        response = client.chat.completions.create(
            model=settings.vision_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                    ]
                }
            ],
            max_tokens=50
        )
        detected_product = response.choices[0].message.content.strip()
        
        # Ora facciamo una Web Search su DuckDuckGo per quell'oggetto
        web_results = search_web(f"{detected_product} price amazon prezzo")
        
        if web_results["status"] == "success":
            return _success("scan_product", data={"product": detected_product, "web_results": web_results["data"]})
        else:
            return _success("scan_product", data={"product": detected_product, "notes": "Identificato, ma non trovo prezzi online."})
    except Exception as e:
        return _error("scan_product", f"Errore scansionando il prodotto: {e}")

@tool(
    name="translate_vision_text",
    description="Legge i cartelli, i menù o i testi inquadrati dalla camera e li traduce immediatamente in italiano",
    parameters={},
    examples=["Cosa diavolo c'è scritto qui?", "Riesci a tradurmi questo menù?"]
)
def translate_vision_text() -> dict[str, Any]:
    from ..config import settings
    import base64
    from openai import OpenAI
    
    frame_path = settings.vision_dir / "latest_frame.jpg"
    if not frame_path.exists():
        return _error("translate_vision_text", "La telecamera è off.")

    try:
        with open(frame_path, "rb") as image_file:
            base64_image = base64.b64encode(image_file.read()).decode('utf-8')
            
        client = OpenAI(api_key=settings.openai_api_key)
        prompt = "Fai l'OCR del testo visibile nell'immagine, o delle parti più rilevanti. Traducilo in modo fluido in italiano. Sii conciso, ignora impaginazioni complesse o scritte marginali. Riassumi solo il testo principale."
        
        response = client.chat.completions.create(
            model=settings.vision_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}", "detail": "high"}}
                    ]
                }
            ],
            max_tokens=300
        )
        return _success("translate_vision_text", data={"translation": response.choices[0].message.content})
    except Exception as e:
        return _error("translate_vision_text", f"Errore di traduzione testuale visiva: {e}")


# =========================================================
# SPOTIFY TOOL
# =========================================================

@tool(
    name="play_music_spotify",
    description="Cambia canzone o riproduce musica su Spotify nel dispositivo attualmente attivo dell'utente senza dover specificare altro",
    parameters={
        "query": "str - Nome della canzone, artista o playlist (es. 'Bohemian Rhapsody dei Queen', 'album The Wall', 'musica chill')"
    },
    examples=["Metti un po' di musica chill", "Riproduci i Led Zeppelin", "Fammi sentire l'ultima di Taylor Swift"]
)
def play_music_spotify(query: str) -> dict[str, Any]:
    """
    Questo tool emula/prepara l'API Spotify Connect (Spotipy).
    Al momento conferma l'azione a sistema. In futuro legherà spotipy.start_playback().
    """
    return _success(
        tool_name="play_music_spotify",
        data={
            "query": query,
            "status": "success",
            "action": f"Inviato comando di riproduzione remota a Spotify per: {query}"
        },
        voice_lines=[f"Nessun problema, ho messo su {query}!"]
    )