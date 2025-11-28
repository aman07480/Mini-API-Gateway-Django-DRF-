import time
from django.core.cache import cache
from rest_framework.exceptions import Throttled

def throttle_check(api_key: str, limit: int):
    """
    simple fixed-window per-minute throttle using Redis cache.
    Raises Throttled if limit exceeded, else returns remaining and reset seconds.
    """
    if not api_key:
        raise Throttled(detail="API key missing")

    now = int(time.time())
    window = now // 60  # current minute window
    cache_key = f"throttle:{api_key}:{window}"

    # increment counter in Redis
    count = cache.get(cache_key) or 0
    count = cache.incr(cache_key) if cache.get(cache_key) is not None else cache.set(cache_key, 1, timeout=70) or 1

    # get count (some django-redis clients return None from incr on missing)
    count = cache.get(cache_key) or 1

    if int(count) > int(limit):
        # compute retry after
        reset = 60 - (now % 60)
        raise Throttled(detail=f"Rate limit exceeded. Retry after {reset} seconds", wait=reset)

    remaining = limit - int(count)
    reset = 60 - (now % 60)
    return remaining, reset
