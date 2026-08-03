"""Web search tool — DuckDuckGo via ddgs."""
from typing import List, Dict
from app.security import label_untrusted

try:
    from ddgs import DDGS
    _DDGS_AVAILABLE = True
except ImportError:
    _DDGS_AVAILABLE = False

try:
    import requests
    from bs4 import BeautifulSoup
    _BS_AVAILABLE = True
except ImportError:
    _BS_AVAILABLE = False


def search(query: str, max_results: int = 5) -> List[Dict]:
    if not _DDGS_AVAILABLE:
        return [{"title": "ddgs not installed", "url": "", "snippet": ""}]
    results = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=max_results):
            results.append({
                "title": r.get("title", ""),
                "url": r.get("href", ""),
                "snippet": r.get("body", ""),
            })
    return results


def read_url(url: str, max_chars: int = 4000) -> str:
    if not _BS_AVAILABLE:
        return "requests/beautifulsoup4 not installed"
    try:
        resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        main = soup.find("main") or soup.find("article") or soup.body
        text = (main or soup).get_text(separator=" ", strip=True)
        return label_untrusted(url, text[:max_chars])
    except Exception as e:
        return f"Could not read {url}: {e}"


def search_summary(query: str) -> str:
    """Return a labelled, injection-safe summary of search results."""
    results = search(query)
    if not results:
        return label_untrusted("web search", "No results found.")
    lines = [f"- {r['title']}: {r['snippet']} ({r['url']})" for r in results]
    return label_untrusted("web search", "\n".join(lines))
