"""Caché en memoria con TTL para endpoints de HealthCore.

Estrategia: diccionario simple con expiración por tiempo.
Advertencia: NO cachear datos de sesión, privados o personales.
Si se acota la clave al usuario, documentarlo explícitamente.
"""

import time
import threading
import logging
from typing import Any, Callable

logger = logging.getLogger("healthcore.cache")

# ── Cache en memoria ────────────────────────────────────────────────────────
_cache: dict[str, tuple[float, Any]] = {}
_lock = threading.Lock()
DEFAULT_TTL = 30  # segundos


def get_cache_key(prefix: str, *args, **kwargs) -> str:
    """Genera una clave canónica para el caché."""
    parts = [prefix]
    if args:
        parts.append(":".join(str(a) for a in args))
    if kwargs:
        sorted_kw = sorted(kwargs.items())
        parts.append(":".join(f"{k}={v}" for k, v in sorted_kw))
    return "|".join(parts)


def cached(ttl: int = DEFAULT_TTL):
    """Decorador para cachear resultados de funciones síncronas.

    La clave se construye con el nombre de la función + argumentos.
    NO USAR en endpoints que devuelvan datos de sesión o personales.
    """
    def decorator(func: Callable):
        def wrapper(*args, **kwargs):
            key = get_cache_key(func.__name__, *args, **kwargs)
            now = time.time()
            with _lock:
                if key in _cache:
                    expires, value = _cache[key]
                    if now < expires:
                        logger.debug("CACHE HIT  key=%s", key)
                        return value
                    del _cache[key]
                    logger.debug("CACHE EXPIRED key=%s", key)

            logger.debug("CACHE MISS  key=%s", key)
            value = func(*args, **kwargs)
            with _lock:
                _cache[key] = (now + ttl, value)
            return value
        return wrapper
    return decorator


def invalidate_keys(prefix: str) -> int:
    """Invalida todas las claves que empiecen por `prefix`.

    Retorna el número de claves invalidadas.
    """
    count = 0
    with _lock:
        keys_to_delete = [k for k in _cache if k.startswith(prefix)]
        for k in keys_to_delete:
            del _cache[k]
            count += 1
    if count > 0:
        logger.info("CACHE INVALIDATED prefix=%s count=%d", prefix, count)
    return count


def invalidate_all() -> int:
    """Invalida todo el caché. Útil para tests o reset manual."""
    global _cache
    with _lock:
        count = len(_cache)
        _cache = {}
    logger.info("CACHE INVALIDATED all count=%d", count)
    return count


def cache_stats() -> dict[str, int]:
    """Estadísticas del caché para monitoreo."""
    with _lock:
        now = time.time()
        active = sum(1 for exp, _ in _cache.values() if exp > now)
        expired = sum(1 for exp, _ in _cache.values() if exp <= now)
        return {
            "total_keys": len(_cache),
            "active": active,
            "expired": expired,
        }