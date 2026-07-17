import re

_DE_STOPWORDS = {
    "und", "der", "die", "das", "mit", "für", "ist", "sind", "auf", "von", "zu", "im", "ich", "wir", "sie",
    "ein", "eine", "einen", "einem", "einer", "des", "dem", "den", "als", "auch", "nicht", "bei", "aus",
    "werden", "wurde", "wurden", "habe", "hat", "haben", "kann", "können", "sowie", "sich", "oder", "aber",
    "mich", "mir", "unsere", "unser", "ihre", "durch", "über", "nach", "sehr", "mehr", "diese", "dieser",
    "dieses", "es", "war", "waren", "um", "noch", "so", "dass",
}
_EN_STOPWORDS = {
    "the", "and", "with", "for", "is", "are", "of", "to", "in", "i", "we", "you", "a", "an", "this", "that",
    "as", "also", "not", "at", "from", "will", "was", "were", "has", "have", "can", "or", "but", "me", "my",
    "our", "your", "through", "after", "about", "on", "by", "be", "been", "it", "its", "their", "than",
    "more", "most", "these", "those",
}

def detect_language(text: str) -> str:
    """Best-effort en/de guess from function-word frequency; '' when too short or genuinely ambiguous
    (e.g. a bare technology name or proper noun - those carry no language signal by design, so a German
    sentence containing 'Kubernetes' or 'Python' still reads as German)."""
    words = re.findall(r"[a-zA-ZäöüÄÖÜß]+", text.lower())
    if len(words) < 4:
        return ""
    de = sum(1 for w in words if w in _DE_STOPWORDS)
    en = sum(1 for w in words if w in _EN_STOPWORDS)
    if de == en:
        return "de" if re.search(r"[äöüß]", text.lower()) else ""
    return "de" if de > en else "en"
