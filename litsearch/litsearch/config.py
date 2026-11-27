"""INI configuration (stdlib only) with environment-variable overrides."""
import configparser
import os
from dataclasses import dataclass, fields
from pathlib import Path


@dataclass
class Config:
    email: str = ""
    openalex_api_key: str = ""
    s2_api_key: str = ""
    cache_dir: str = str(Path.home() / ".cache" / "litsearch")
    cache_ttl_hours: float = 168.0      # Crossref / Unpaywall / lookups
    search_ttl_hours: float = 24.0      # search / citing / recommendation queries
    timeout_seconds: float = 20.0
    max_retries: int = 3
    retry_max_seconds: float = 20.0     # cap for one sleep; longer Retry-After => fail fast
    s2_min_interval_seconds: float = 1.0


def valid_contact_email(email: str) -> bool:
    """Reject empty values and obvious placeholders (Unpaywall rejects example.* addresses)."""
    if "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1].lower()
    return "." in domain and not domain.startswith("example.")


def load_config(path=None) -> Config:
    cfg = Config()
    explicit = path or os.environ.get("LITSEARCH_CONFIG")
    p = Path(explicit).expanduser() if explicit else Path.home() / ".config" / "litsearch" / "config.ini"
    if explicit and not p.exists():
        raise ValueError(f"config file not found: {p}")
    if p.exists():
        parser = configparser.ConfigParser()
        parser.read(p, encoding="utf-8")
        section = parser["litsearch"] if parser.has_section("litsearch") else {}
        for f in fields(cfg):
            raw = section.get(f.name)
            if raw is None or not raw.strip():
                continue
            try:
                setattr(cfg, f.name, type(getattr(cfg, f.name))(raw.strip()))
            except ValueError as exc:
                raise ValueError(f"bad value for '{f.name}' in {p}: {raw!r}") from exc
    cfg.email = os.getenv("LITSEARCH_EMAIL", cfg.email)
    cfg.openalex_api_key = os.getenv("OPENALEX_API_KEY", cfg.openalex_api_key)
    cfg.s2_api_key = os.getenv("S2_API_KEY", cfg.s2_api_key)
    cfg.cache_dir = os.getenv("LITSEARCH_CACHE_DIR", cfg.cache_dir)
    return cfg
