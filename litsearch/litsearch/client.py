"""HTTP client: SQLite response cache, retry/backoff, per-source throttling.

Named client.py (not http.py) on purpose: a module called http.py inside a package
shadows the stdlib `http` when someone runs a file in that directory directly,
which breaks `requests`.
"""
import hashlib
import json
import logging
import random
import sqlite3
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

log = logging.getLogger(__name__)
RETRY_STATUS = (429, 500, 502, 503, 504)
MISS = object()
HINTS = {
    "openalex": "For OpenAlex authentication or quota issues, configure openalex_api_key "
                "or OPENALEX_API_KEY (https://openalex.org/settings/api).",
}


class APIError(RuntimeError):
    pass


class RateLimitRetriesExhausted(APIError):
    pass


class Cache:
    def __init__(self, directory, ttl_hours=168.0):
        path = Path(directory).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path / "responses.sqlite3", timeout=30)
        self.conn.execute("CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, stored REAL, body TEXT)")
        self.ttl = ttl_hours * 3600

    def get(self, key, ttl=None):
        """Return the cached value (may be None = cached 404) or MISS."""
        row = self.conn.execute("SELECT stored, body FROM responses WHERE key=?", (key,)).fetchone()
        if row and time.time() - row[0] < (self.ttl if ttl is None else ttl):
            return json.loads(row[1])["v"]
        return MISS

    def put(self, key, value):
        self.conn.execute("INSERT OR REPLACE INTO responses(key, stored, body) VALUES (?,?,?)",
                          (key, time.time(), json.dumps({"v": value})))
        self.conn.commit()

    def close(self):
        self.conn.close()


def retry_delay(value, fallback):
    """Parse a Retry-After header (seconds or HTTP date)."""
    if not value:
        return fallback
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return fallback


class Client:
    # Params that identify the caller, not the query: excluded from the cache key.
    NON_KEY_PARAMS = {"mailto", "email", "api_key"}

    def __init__(self, config, session=None, cache=None, refresh=False):
        self.cfg = config
        self.session = session or requests.Session()
        self.cache = cache if cache is not None else Cache(config.cache_dir)
        self.refresh = refresh          # bypass cache reads (still writes)
        self._last = {}
        self.warnings = []
        self.session.headers.update({
            "User-Agent": f"litsearch/0.2 (mailto:{config.email})" if config.email else "litsearch/0.2",
            "Accept": "application/json"})

    def _headers(self, source):
        if source == "openalex" and self.cfg.openalex_api_key:
            return {"Authorization": f"Bearer {self.cfg.openalex_api_key}"}
        if source == "s2" and self.cfg.s2_api_key:
            return {"x-api-key": self.cfg.s2_api_key}
        return {}

    def _throttle(self, source):
        gap = self.cfg.s2_min_interval_seconds if source == "s2" else 0.0
        wait = gap - (time.monotonic() - self._last.get(source, -1e9))
        if wait > 0:
            time.sleep(wait)
        self._last[source] = time.monotonic()

    def _backoff(self, attempt):
        return min(self.cfg.retry_max_seconds, 2 ** attempt + random.random())

    @classmethod
    def _key(cls, url, params):
        items = sorted((str(k), str(v)) for k, v in params.items() if k not in cls.NON_KEY_PARAMS)
        return hashlib.sha256(json.dumps([url, items]).encode()).hexdigest()

    def get(self, url, params=None, *, source="generic", missing_ok=False, ttl_hours=None):
        params = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        key = self._key(url, params)
        ttl = (self.cfg.cache_ttl_hours if ttl_hours is None else ttl_hours) * 3600
        if not self.refresh:
            hit = self.cache.get(key, ttl)
            if hit is not MISS and (hit is not None or missing_ok):
                return hit
        headers = self._headers(source)
        hint = HINTS.get(source, "")
        for attempt in range(self.cfg.max_retries + 1):
            last = attempt == self.cfg.max_retries
            self._throttle(source)
            try:
                resp = self.session.get(url, params=params, headers=headers, timeout=self.cfg.timeout_seconds)
            except requests.RequestException as exc:
                if last:
                    raise APIError(f"{source}: network failure ({type(exc).__name__}: {str(exc)[:120]})") from exc
                time.sleep(self._backoff(attempt))
                continue
            code = resp.status_code
            if code == 404 and missing_ok:
                self.cache.put(key, None)
                return None
            if code in RETRY_STATUS:
                header = resp.headers.get("Retry-After")
                wait = retry_delay(header, self._backoff(attempt))
                if last:
                    # A pending Retry-After also rules out an immediate fallback request.
                    error = RateLimitRetriesExhausted if code == 429 and (not header or wait == 0) else APIError
                    raise error(f"{source} HTTP {code} (retries exhausted) {hint}".strip())
                if header and wait > self.cfg.retry_max_seconds:
                    raise APIError(f"{source} HTTP {code}: Retry-After {wait:.0f}s exceeds cap "
                                   f"{self.cfg.retry_max_seconds:.0f}s; try later {hint}".strip())
                time.sleep(min(wait, self.cfg.retry_max_seconds))
                continue
            if not resp.ok:
                raise APIError(f"{source} HTTP {code}: {resp.text[:200]} {hint if code in (401, 403, 409) else ''}".strip())
            try:
                data = resp.json()
            except ValueError as exc:
                raise APIError(f"{source}: invalid JSON") from exc
            self.cache.put(key, data)
            return data
        raise APIError(f"{source}: request failed")  # pragma: no cover
