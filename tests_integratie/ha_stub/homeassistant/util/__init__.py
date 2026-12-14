"""Nagemaakt: homeassistant.util (alleen slugify)."""
import re
import unicodedata


def slugify(text: str | None, *, separator: str = "_") -> str:
    if text is None:
        return ""
    t = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", separator, t).strip(separator)
    return t or "unknown"
