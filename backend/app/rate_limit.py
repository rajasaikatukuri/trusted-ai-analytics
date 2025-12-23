import time
from collections import defaultdict, deque

# user_id -> deque[timestamps]
_BUCKETS = defaultdict(lambda: deque())

def check_rate_limit(user_id: int, max_requests: int = 30, window_seconds: int = 60) -> None:
    now = time.time()
    q = _BUCKETS[user_id]

    # drop old timestamps
    cutoff = now - window_seconds
    while q and q[0] < cutoff:
        q.popleft()

    if len(q) >= max_requests:
        raise RuntimeError(f"Rate limit exceeded: {max_requests}/{window_seconds}s")

    q.append(now)