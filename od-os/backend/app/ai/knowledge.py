"""The text of company documents: their notes and what is inside uploaded PDF, Word and text files."""
import os
import re
import zipfile
from functools import lru_cache

from app.routers.od_records import FILES_DIR, TOKEN

MAX_CHARS = 200_000


@lru_cache(maxsize=64)
def file_text(token: str) -> str:
    if not TOKEN.match(token or ""):
        return ""
    path, kind = os.path.join(FILES_DIR, token), token.rsplit(".", 1)[1]
    try:
        if kind in ("txt", "md", "csv"):
            with open(path, encoding="utf-8", errors="ignore") as f:
                return f.read(MAX_CHARS)
        if kind == "pdf":
            from pypdf import PdfReader
            text = ""
            for page in PdfReader(path).pages[:100]:
                text += (page.extract_text() or "") + "\n"
                if len(text) > MAX_CHARS:
                    break
            return text[:MAX_CHARS]
        if kind == "docx":
            with zipfile.ZipFile(path) as archive:
                if archive.getinfo("word/document.xml").file_size > 10_000_000:
                    return ""
                xml = archive.read("word/document.xml").decode("utf-8", "ignore")
            return re.sub(r"<[^>]+>", "", xml.replace("</w:p>", "\n"))[:MAX_CHARS]
    except Exception:          # a damaged or password-protected file is simply not searchable
        return ""
    return ""


def passages(record, size=600) -> list:
    """(title, piece of text) pairs small enough to put in a prompt."""
    token = (record.data.get("file") or {}).get("token") if isinstance(record.data.get("file"), dict) else None
    text = (record.data.get("notes") or "") + "\n" + (file_text(token) if token else "")
    text = re.sub(r"[ \t]+", " ", text).strip()
    return [(record.title, text[i:i + size]) for i in range(0, len(text), size - 100)][:400] if text else []
