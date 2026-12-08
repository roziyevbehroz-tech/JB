"""JB ilovasi uchun HTTP API (aiohttp). Bot bilan bitta jarayonda, bitta Store ustida ishlaydi.

Faqat 127.0.0.1 ni tinglaydi — tashqaridan Caddy (HTTPS) orqali kiriladi.
Har so'rovda:  Authorization: Bearer <JB_API_TOKEN>
Boshqalarning xabar matnlari bu yerdan hech qachon berilmaydi (CLAUDE.md, 2-qoida).
"""
from __future__ import annotations

import hmac
import time

from aiohttp import web

from .store import MODES, SETTING_LIMITS, Store

STORE = web.AppKey("store", Store)
DEFAULTS = web.AppKey("defaults", dict)


def _contact(row) -> dict:
    return {
        "user_id": row["user_id"],
        "name": row["name"],
        "username": row["username"],
        "relation": row["relation"],
        "address": row["address"],
        "notes": row["notes"],
        "auto_reply": bool(row["auto_reply"]),
        "last_seen": row["last_seen"],
    }


def _state(store: Store, defaults: dict) -> dict:
    status, until = store.get_status(time.time())
    return {
        "mode": store.get_mode(defaults["mode"]),
        "status": {"text": status, "until": until},
        "about": store.get_about() or "",
        "settings": {k: store.get_setting(k, defaults[k]) for k in SETTING_LIMITS},
    }


async def _json(request: web.Request) -> dict:
    try:
        data = await request.json()
    except Exception:
        raise web.HTTPBadRequest(text="JSON kutilgan")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="JSON obyekt kutilgan")
    return data


def make_auth(token: str):
    @web.middleware
    async def auth(request: web.Request, handler):
        if request.path == "/api/health":
            return await handler(request)
        given = request.headers.get("Authorization", "")
        if not (token and hmac.compare_digest(given.encode(), f"Bearer {token}".encode())):
            raise web.HTTPUnauthorized(text="Token noto'g'ri")
        return await handler(request)
    return auth


async def health(_):
    return web.json_response({"ok": True})


async def get_state(request: web.Request):
    return web.json_response(_state(request.app[STORE], request.app[DEFAULTS]))


async def put_mode(request: web.Request):
    mode = (await _json(request)).get("mode")
    if mode not in MODES:
        raise web.HTTPBadRequest(text=f"mode: {', '.join(MODES)}")
    request.app[STORE].set_mode(mode)
    return await get_state(request)


async def put_status(request: web.Request):
    data = await _json(request)
    text = str(data.get("text", ""))[:300]
    try:
        until = float(data.get("until") or 0)
    except (TypeError, ValueError):
        raise web.HTTPBadRequest(text="until: unix vaqt (soniya) yoki 0")
    request.app[STORE].set_status(text, until)
    return await get_state(request)


async def put_settings(request: web.Request):
    data = await _json(request)
    store = request.app[STORE]
    try:
        for k, v in data.items():
            store.set_setting(k, int(v))
    except (TypeError, ValueError) as exc:
        raise web.HTTPBadRequest(text=str(exc))
    return await get_state(request)


async def put_about(request: web.Request):
    text = str((await _json(request)).get("text", ""))[:5000]
    request.app[STORE].set_about(text)
    return await get_state(request)


async def get_contacts(request: web.Request):
    return web.json_response([_contact(r) for r in request.app[STORE].list_contacts()])


async def put_contact(request: web.Request):
    try:
        user_id = int(request.match_info["user_id"])
    except ValueError:
        raise web.HTTPBadRequest(text="user_id raqam bo'lishi kerak")
    try:
        row = request.app[STORE].update_contact(user_id, await _json(request))
    except ValueError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    if row is None:
        raise web.HTTPNotFound(text="Bunday kontakt yo'q")
    return web.json_response(_contact(row))


async def get_activity(request: web.Request):
    try:
        limit = int(request.query.get("limit", 50))
    except ValueError:
        limit = 50
    rows = request.app[STORE].list_activity(limit)
    return web.json_response([
        {k: r[k] for k in ("id", "ts", "user_id", "name", "level", "action", "reason")} for r in rows
    ])


def build_app(store: Store, token: str, defaults: dict) -> web.Application:
    app = web.Application(middlewares=[make_auth(token)], client_max_size=64 * 1024)
    app[STORE] = store
    app[DEFAULTS] = defaults
    app.add_routes([
        web.get("/api/health", health),
        web.get("/api/state", get_state),
        web.put("/api/mode", put_mode),
        web.put("/api/status", put_status),
        web.put("/api/settings", put_settings),
        web.put("/api/about", put_about),
        web.get("/api/contacts", get_contacts),
        web.put("/api/contacts/{user_id}", put_contact),
        web.get("/api/activity", get_activity),
    ])
    return app


async def start_api(store: Store, cfg) -> web.AppRunner | None:
    """Token bo'lmasa API yoqilmaydi (xavfsiz default)."""
    if not cfg.api_token:
        print("API o'chiq (JB_API_TOKEN berilmagan)")
        return None
    defaults = {
        "mode": cfg.default_mode,
        "takeover_min": cfg.takeover_min,
        "max_auto_turns": cfg.max_auto_turns,
        "window_min": cfg.window_min,
    }
    runner = web.AppRunner(build_app(store, cfg.api_token, defaults), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, cfg.api_host, cfg.api_port).start()
    print(f"API: http://{cfg.api_host}:{cfg.api_port}")
    return runner
