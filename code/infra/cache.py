"""
Three-tier cache for VLM responses and intermediate artifacts.

Tier 1 (in-memory LRU):   hot during one run; keyed on (sha256s, op, model, prompt_version)
Tier 2 (diskcache):        persists across runs; same key; 4 GB limit
Tier 3 (pHash near-dup):  maps perceptual_hash → sha256 of canonical image so
                           re-uploads with re-encoding share cache entries.
"""
from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any, Optional

import diskcache

from .config import CFG


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class _LRU:
    def __init__(self, capacity: int):
        self.cap = capacity
        self.d: "OrderedDict[str, Any]" = OrderedDict()
        self.lock = threading.Lock()

    def get(self, k: str) -> Optional[Any]:
        with self.lock:
            if k in self.d:
                self.d.move_to_end(k)
                return self.d[k]
            return None

    def put(self, k: str, v: Any) -> None:
        with self.lock:
            self.d[k] = v
            self.d.move_to_end(k)
            if len(self.d) > self.cap:
                self.d.popitem(last=False)

    def __contains__(self, k: str) -> bool:
        return k in self.d


class CacheManager:
    """
    Public API:
      get_vlm(sha256_list, op, model, ...) -> value or None
      set_vlm(sha256_list, op, model, value, ...)
      get_preflight(sha256) -> dict or None
      set_preflight(sha256, value)
      register_phash(phash, sha256)
      canonical_sha256_for_phash(phash, hamming=4) -> sha256 or None
      summary() -> stats dict
    """

    def __init__(self, cfg=CFG):
        self.cfg = cfg
        cfg.cache_dir.mkdir(parents=True, exist_ok=True)
        size_limit = cfg.cache_size_limit_gb * (1024 ** 3)
        self.disk = diskcache.Cache(
            directory=str(cfg.cache_dir / "disk"),
            size_limit=size_limit,
            eviction_policy="least-recently-used",
        )
        self.phash_disk = diskcache.Cache(
            directory=str(cfg.cache_dir / "phash"),
            size_limit=200 * 1024 * 1024,
        )
        self.lru = _LRU(cfg.lru_max_items)
        self.stats = {
            "l1_hits": 0,
            "l2_hits": 0,
            "phash_hits": 0,
            "misses": 0,
            "sets": 0,
        }

    def _key(self, sha256: str, op: str, extra: Optional[dict] = None) -> str:
        payload = {
            "sha256": sha256,
            "op": op,
            "prompt_version": self.cfg.prompt_version,
            "extra": extra or {},
        }
        return hashlib.sha1(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def _model_key(self, sha256: str, op: str, model: str, extra: Optional[dict] = None) -> str:
        e = dict(extra or {})
        e["model"] = model
        return self._key(sha256, op, e)

    def get_vlm(
        self,
        sha256_list: list[str],
        op: str,
        model: str,
        extra: Optional[dict] = None,
    ) -> Optional[Any]:
        combo = hashlib.sha256(("|".join(sha256_list)).encode()).hexdigest()
        k = self._model_key(combo, op, model, extra)
        v = self.lru.get(k)
        if v is not None:
            self.stats["l1_hits"] += 1
            return v
        v = self.disk.get(k)
        if v is not None:
            self.stats["l2_hits"] += 1
            self.lru.put(k, v)
            return v
        self.stats["misses"] += 1
        return None

    def set_vlm(
        self,
        sha256_list: list[str],
        op: str,
        model: str,
        value: Any,
        extra: Optional[dict] = None,
        ttl: Optional[int] = None,
    ) -> None:
        combo = hashlib.sha256(("|".join(sha256_list)).encode()).hexdigest()
        k = self._model_key(combo, op, model, extra)
        self.lru.put(k, value)
        self.disk.set(k, value, expire=ttl)
        self.stats["sets"] += 1

    def get_preflight(self, sha256: str) -> Optional[dict]:
        k = self._key(sha256, "preflight")
        v = self.lru.get(k)
        if v is not None:
            self.stats["l1_hits"] += 1
            return v
        v = self.disk.get(k)
        if v is not None:
            self.stats["l2_hits"] += 1
            self.lru.put(k, v)
            return v
        self.stats["misses"] += 1
        return None

    def set_preflight(self, sha256: str, value: dict) -> None:
        k = self._key(sha256, "preflight")
        self.lru.put(k, value)
        self.disk.set(k, value)
        self.stats["sets"] += 1

    def register_phash(self, phash: str, sha256: str) -> None:
        self.phash_disk.set(phash, sha256)

    def canonical_sha256_for_phash(
        self, phash: str, hamming_thresh: int = 4
    ) -> Optional[str]:
        v = self.phash_disk.get(phash)
        if v is not None:
            self.stats["phash_hits"] += 1
            return v
        try:
            target = int(phash, 16)
        except ValueError:
            return None
        best, best_d = None, hamming_thresh + 1
        for k in self.phash_disk.iterkeys():
            try:
                d = bin(int(k, 16) ^ target).count("1")
            except ValueError:
                continue
            if d < best_d:
                best, best_d = k, d
        if best is not None and best_d <= hamming_thresh:
            self.stats["phash_hits"] += 1
            return self.phash_disk.get(best)
        return None

    def summary(self) -> dict:
        return dict(self.stats)


CACHE = CacheManager()
