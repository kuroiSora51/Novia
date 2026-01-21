# bgg.py
import os
import re
import html as html_lib
import requests
from pathlib import Path

BGG = "https://boardgamegeek.com"
WBGG = "https://www.boardgamegeek.com"
session = requests.Session()
me = os.getenv("BGG_USER_AGENT", "ImMakingAnAppForMyGF/0.1 (contact: edgargonzalezgerman@gmai.com)")
session.headers.update({
    "User-Agent": me,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
})

def _extract_og_image(page_html: str) -> str | None:
    m = re.search(r'<meta property="og:image" content="([^"]+)"', page_html, re.I)
    if not m:
        return None
    url = html_lib.unescape(m.group(1))
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return WBGG + url
    return url

def get_thumb_from_page(bgg_id: int) -> str | None:
    url = f"{BGG}/boardgame/{bgg_id}"
    
    r = session.get(url, timeout=20)
    thumb_url = _extract_og_image(r.text)
    
    if thumb_url and r.status_code < 400:
        return thumb_url
    return None

def cache_image(url: str, dest: Path) -> str | None:
    if not url:
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return str(dest)

    r = session.get(url, timeout=20)
    r.raise_for_status()
    dest.write_bytes(r.content)
    return str(dest)
