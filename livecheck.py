"""Free Kick live check for GitHub Actions: no Claude usage, no PC needed.

Checks each Kick slug; when a NEW stream starts, pushes one phone alert through ntfy.
State (last alerted stream id per slug) lives in state.json, carried between runs by actions/cache.
Env: NTFY_TOPIC (secret). Args: slugs (default tjr n3on). --test sends one test push.
"""
import json, os, pathlib, sys, urllib.error, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
STATE = pathlib.Path("state.json")


def get_live(slug):
    """Returns (stream_id, title) or None. Raises on a block (non-JSON reply)."""
    req = urllib.request.Request(f"https://kick.com/api/v2/channels/{slug}", headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{slug}: HTTP {e.code} {e.read()[:200]!r}")
    try:
        s = json.loads(body).get("livestream")
    except ValueError:
        raise RuntimeError(f"{slug}: not JSON {body[:200]!r}")
    return (str(s["id"]), (s.get("session_title") or "")[:100]) if s else None


def step(state, slug, live):
    """Returns the alert text (or None) and updates state in place."""
    if not live:
        state.pop(slug, None)
        return None
    if state.get(slug) == live[0]:
        return None
    state[slug] = live[0]
    return f"{slug.upper()} is LIVE on Kick: {live[1]}"


def push(text):
    topic = os.environ["NTFY_TOPIC"]
    req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=text.encode(), method="POST",
                                 headers={"Title": "Kick live", "Click": "https://kick.com", "Priority": "high"})
    urllib.request.urlopen(req, timeout=30).read()


if __name__ == "__main__":
    st = {}
    assert step(st, "tjr", ("1", "t")) and not step(st, "tjr", ("1", "t"))  # alert once per stream
    assert step(st, "tjr", None) is None and step(st, "tjr", ("2", "t"))     # new stream alerts again
    args = [a for a in sys.argv[1:] if a != "--test"]
    if "--test" in sys.argv:
        push("Test: the Kick live check can reach your phone.")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    failed = False
    for slug in args or ["tjr", "n3on"]:
        try:
            live = get_live(slug)
        except Exception as e:
            print("BLOCKED", e); failed = True; continue
        print(slug, "LIVE " + live[0] if live else "OFFLINE")
        msg = step(state, slug, live)
        if msg:
            push(msg); print("ALERT", msg)
    STATE.write_text(json.dumps(state))
    sys.exit(1 if failed else 0)
