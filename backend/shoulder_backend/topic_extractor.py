TOPIC_KEYWORDS = {
    "geopolitica": [
        "ucraina",
        "russia",
        "zelensky",
        "nato",
        "gaza",
        "israele",
        "cina",
        "usa"
    ],
    "tecnologia": [
        "ai",
        "intelligenza artificiale",
        "openai",
        "robot",
        "chip",
        "tesla",
        "google"
    ],
    "economia": [
        "borsa",
        "inflazione",
        "pil",
        "mercati",
        "tassi",
        "economia"
    ],
    "sport": [
        "calcio",
        "serie a",
        "champions",
        "f1",
        "tennis",
        "nba"
    ],
}


def detect_topic(text: str):

    lowered = text.lower()
    scores = {}

    for topic, keywords in TOPIC_KEYWORDS.items():

        score = 0

        for kw in keywords:
            if kw in lowered:
                score += 1

        if score > 0:
            scores[topic] = score

    if not scores:
        return None, 0.0

    best_topic = max(scores, key=scores.get)

    confidence = min(1.0, scores[best_topic] / 3.0)

    return best_topic, confidence