"""Authorised official-source downloader. Respects robots.txt; never bypasses CAPTCHAs/auth/access controls."""
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse
import httpx

OFFICIAL_HOSTS = {"www.incometax.gov.in", "incometax.gov.in", "www.incometaxindia.gov.in", "incometaxindia.gov.in",
                  "finmin.gov.in", "www.finmin.gov.in", "www.pib.gov.in", "pib.gov.in", "egazette.gov.in",
                  "www.egazette.gov.in", "cbic.gov.in"}
UA = "IncomeTaxResearchBot/0.1 (document ingestion; respects robots.txt)"


class FetchError(Exception):
    pass


def robots_allows(url: str, client: httpx.Client) -> bool:
    p = urlparse(url)
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = client.get(f"{p.scheme}://{p.netloc}/robots.txt", headers={"User-Agent": UA}, timeout=15)
        if r.status_code in (401, 403):
            return False  # access-controlled: do not proceed
        rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    except httpx.HTTPError:
        return False
    return rp.can_fetch(UA, url)


def download(url: str, dest_dir: Path, client: httpx.Client | None = None, max_mb: int = 50) -> Path:
    host = urlparse(url).hostname or ""
    if urlparse(url).scheme not in {"http", "https"} or host not in OFFICIAL_HOSTS:
        raise FetchError(f"Host {host!r} is not an allow-listed official source")
    client = client or httpx.Client(follow_redirects=True, timeout=60)
    if not robots_allows(url, client):
        raise FetchError("robots.txt / access control does not permit automated download")
    r = client.get(url, headers={"User-Agent": UA})
    if r.status_code != 200:
        raise FetchError(f"HTTP {r.status_code}")
    if len(r.content) > max_mb * 1024 * 1024:
        raise FetchError("Remote file too large")
    ct = r.headers.get("content-type", "")
    ext = ".pdf" if "pdf" in ct or url.lower().endswith(".pdf") else ".html"
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = Path(urlparse(url).path).name or "download"
    out = dest_dir / (name if name.lower().endswith(ext) else name + ext)
    out.write_bytes(r.content)
    return out
