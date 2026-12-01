"""Filtragem por conteúdo com vetores binários de etiquetas."""
from math import sqrt


def similarity(preferences: set[str], tags: set[str]) -> float:
    """Cosseno entre os vetores binários; zero se um deles for vazio."""
    if not preferences or not tags:
        return 0.0
    return len(preferences & tags) / sqrt(len(preferences) * len(tags))


def rank_books(books: list[dict], preferences: list[str], limit: int) -> list[dict]:
    profile = set(preferences)
    ranked = []
    for book in books:
        tags = set(book['tags'])
        score = similarity(profile, tags)
        ranked.append({**book, 'score': round(score, 4),
                       'matched_tags': sorted(profile & tags)})
    # Empate determinístico e cold start: ordem estável do catálogo, sem inventar afinidade.
    ranked.sort(key=lambda book: (-book['score'], book['id']))
    return ranked[:limit]
