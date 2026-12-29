import ipaddress
import logging
import socket
from typing import Optional
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, HttpUrl
from app.utils.auth_utils import require_role

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/process-link",
    tags=["Link Processor"]
)

MAX_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_REDIRECTS = 3


class LinkProcessRequest(BaseModel):
    url: HttpUrl


class LinkProcessResponse(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    image: Optional[str] = None
    content: Optional[str] = None


def _validate_public_url(url: str) -> None:
    """Resolve hostname and reject loopback, private, link-local, or non-HTTP(S) URLs."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Only public HTTP/HTTPS URLs are allowed.")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=400, detail="Credentials in URL are not allowed.")

    try:
        addr_info = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise HTTPException(status_code=400, detail="Could not resolve target hostname.")

    if not addr_info:
        raise HTTPException(status_code=400, detail="Could not resolve target hostname.")

    for _, _, _, _, sockaddr in addr_info:
        ip_str = sockaddr[0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid resolved IP address.")
        if not ip_obj.is_global:
            raise HTTPException(status_code=400, detail="Target host resolves to a restricted/non-public network address.")


def _fetch_safe(url: str, headers: dict) -> requests.Response:
    """Fetch a public URL with manual redirect validation and bounded response size."""
    current_url = url
    for _ in range(MAX_REDIRECTS + 1):
        _validate_public_url(current_url)
        resp = requests.get(current_url, headers=headers, timeout=10, allow_redirects=False, stream=True)
        if resp.is_redirect or resp.is_permanent_redirect:
            location = resp.headers.get("Location")
            resp.close()
            if not location:
                raise HTTPException(status_code=400, detail="Redirect response missing Location header.")
            current_url = urljoin(current_url, location)
            continue
        return resp
    raise HTTPException(status_code=400, detail="Too many redirects.")


@router.post("", response_model=LinkProcessResponse)
async def process_link(
    request_data: LinkProcessRequest,
    current_user=Depends(require_role(["admin", "editor"])),
):
    url = str(request_data.url)
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
        }
        response = _fetch_safe(url, headers)
        try:
            if response.status_code == 403:
                raise HTTPException(status_code=403, detail="Access denied (403 Forbidden) when trying to fetch the URL.")
            response.raise_for_status()

            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type.lower():
                raise HTTPException(status_code=400, detail="The provided URL does not return an HTML page.")

            chunks = []
            total = 0
            for chunk in response.iter_content(chunk_size=16384):
                total += len(chunk)
                if total > MAX_RESPONSE_BYTES:
                    raise HTTPException(status_code=400, detail="Target page exceeds maximum allowed size.")
                chunks.append(chunk)
            raw_html = b"".join(chunks)
        finally:
            response.close()

        soup = BeautifulSoup(raw_html, "html.parser")

        title_tag = soup.find("title")
        if not title_tag:
            title_meta = soup.find("meta", attrs={"property": "og:title"})
            title = title_meta.get("content", "").strip() if title_meta else None
        else:
            title = title_tag.text.strip()

        desc_meta = soup.find("meta", attrs={"name": "description"})
        if not desc_meta:
            desc_meta = soup.find("meta", attrs={"property": "og:description"})
        description = desc_meta.get("content", "").strip() if desc_meta else None

        image_meta = soup.find("meta", attrs={"property": "og:image"})
        image = image_meta.get("content", "").strip() if image_meta else None

        paragraphs = soup.find_all("p")
        content_text = " ".join([p.text.strip() for p in paragraphs if p.text.strip()])
        if len(content_text) > 300:
            content_text = content_text[:297] + "..."

        return LinkProcessResponse(
            title=title,
            description=description,
            image=image,
            content=content_text
        )

    except HTTPException:
        raise
    except requests.exceptions.Timeout:
        raise HTTPException(status_code=504, detail="The request timed out while trying to fetch the URL.")
    except requests.exceptions.RequestException as e:
        logger.error("Error fetching URL %s: %s", url, e)
        raise HTTPException(status_code=400, detail="Failed to fetch the URL. Ensure it is valid and publicly accessible.")
