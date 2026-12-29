API_KEY_URL = "https://api.example.com"
API_KEY_HEADER = "X-Key"
API_KEY = "abc"


def fetch(url: str) -> dict[str, str]:
    if url == API_KEY_URL:
        return {API_KEY_HEADER: API_KEY}
    return {}
