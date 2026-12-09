"""On-demand refresh: when someone uses the app, stale data sources update in the background (no cron needed).
The current answer uses stored data; the next one sees the fresh data. Failures are logged and retried after the TTL."""
import os, threading
from datetime import datetime, timedelta, timezone
from .core import sb

_lock, _running = threading.Lock(), set()

def _sources():  # name -> (function, hours before it counts as stale)
    from .sources import moa_portal
    src = {"moa-portal": (moa_portal.run, 6)}
    if os.getenv("HAPI_EMAIL"):
        from .sources import hapi
        src["hapi-wfp"] = (hapi.main, 24 * 7)
    return src

def _stale(name, hours):
    try:
        r = sb().table("sync_log").select("fetched_at").eq("source", name).execute().data
        if not r:
            return True
        t = datetime.fromisoformat(r[0]["fetched_at"].replace("Z", "+00:00"))
        return datetime.now(timezone.utc) - t > timedelta(hours=hours)
    except Exception:
        return False  # sync_log missing -> do nothing

def _job(name, fn):
    try:
        fn()
    except BaseException as e:
        print(f"[refresh] {name} failed: {e}")
    finally:
        try:  # also logged on failure, so a down website is not hammered
            sb().table("sync_log").upsert({"source": name, "fetched_at": datetime.now(timezone.utc).isoformat()}).execute()
        except Exception:
            pass
        _running.discard(name)

def maybe_refresh():
    for name, (fn, hours) in _sources().items():
        with _lock:
            if name in _running or not _stale(name, hours):
                continue
            _running.add(name)
        threading.Thread(target=_job, args=(name, fn), daemon=True).start()
