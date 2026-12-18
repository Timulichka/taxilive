"""Допоміжні функції тестів."""


def near(p: dict[str, float], dlat: float = 0.01) -> dict[str, float]:
    """Точка приблизно за 1,1 км на північ від p."""
    return {"lat": round(p["lat"] + dlat, 5), "lon": p["lon"]}
