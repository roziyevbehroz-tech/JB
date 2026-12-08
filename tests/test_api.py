"""Ilova API'si va Store'ning yangi qismlari (kontaktlar, holat, sozlamalar, faollik)."""
import asyncio

import pytest
from aiohttp.test_utils import TestClient, TestServer

from jb.api import build_app
from jb.store import Store
from jb.style import build_context_block, build_user_message

TOKEN = "t" * 40
AUTH = {"Authorization": f"Bearer {TOKEN}"}
DEFAULTS = {"mode": "draft", "takeover_min": 30, "max_auto_turns": 4, "window_min": 60}


# --- Store ------------------------------------------------------------------
def test_status_expires():
    s = Store(":memory:")
    s.set_status("darsdaman", until=1000)
    assert s.get_status(999) == ("darsdaman", 1000)
    assert s.get_status(1001) == ("", 0.0)
    s.set_status("uydaman", until=0)  # muddatsiz
    assert s.get_status(10**10)[0] == "uydaman"


def test_settings_limits_and_default():
    s = Store(":memory:")
    assert s.get_setting("takeover_min", 30) == 30
    s.set_setting("takeover_min", 0)
    assert s.get_setting("takeover_min", 30) == 0
    with pytest.raises(ValueError):
        s.set_setting("max_auto_turns", 0)
    with pytest.raises(ValueError):
        s.set_setting("nomalum", 1)


def test_contacts_touch_keeps_owner_fields():
    s = Store(":memory:")
    s.touch_contact(7, "Ali", "ali", 100)
    s.update_contact(7, {"relation": "do'st", "address": "sen", "auto_reply": False, "user_id": 99})
    row = s.touch_contact(7, "Ali V", "ali", 200)  # yangi xabar kelganda kartochka saqlanadi
    assert (row["name"], row["relation"], row["address"], row["auto_reply"], row["last_seen"]) == \
        ("Ali V", "do'st", "sen", 0, 200)
    with pytest.raises(ValueError):
        s.update_contact(7, {"address": "aka"})
    assert s.update_contact(8, {"relation": "x"}) is None


def test_activity_log_has_no_message_text():
    s = Store(":memory:")
    s.log_activity(1, 7, "Ali", "routine", "reply", "salomlashuv")
    row = s.list_activity()[0]
    assert set(row.keys()) == {"id", "ts", "user_id", "name", "level", "action", "reason"}


# --- kontekst bloki ---------------------------------------------------------
def test_context_block():
    known = build_context_block({"relation": "o'quvchi", "address": "sen", "notes": ""}, "darsdaman")
    assert "o'quvchi" in known and '"sen"' in known and "darsdaman" in known
    unknown = build_context_block({"relation": "", "address": "", "notes": ""}, "")
    assert "hech narsa kiritmagan" in unknown and "bilmaysan" in unknown
    msg = build_user_message([(False, "salom")], "qalesan", "Ali", examples="Behruz: hop", context=known)
    assert msg.index("hop") < msg.index("SUHBATDOSH") < msg.index("Suhbat tarixi")


# --- API --------------------------------------------------------------------
def _run(coro_fn):
    async def go():
        store = Store(":memory:")
        store.touch_contact(7, "Ali", "ali", 100)
        async with TestClient(TestServer(build_app(store, TOKEN, DEFAULTS))) as client:
            await coro_fn(client, store)
    asyncio.run(go())


def test_api_requires_token():
    async def body(c, _):
        assert (await c.get("/api/health")).status == 200
        assert (await c.get("/api/state")).status == 401
        assert (await c.get("/api/state", headers={"Authorization": "Bearer xato"})).status == 401
        assert (await c.get("/api/state", headers=AUTH)).status == 200
    _run(body)


def test_api_state_mode_status_settings_about():
    async def body(c, store):
        st = await (await c.get("/api/state", headers=AUTH)).json()
        assert st["mode"] == "draft" and st["settings"]["takeover_min"] == 30
        assert (await c.put("/api/mode", json={"mode": "auto"}, headers=AUTH)).status == 200
        assert (await c.put("/api/mode", json={"mode": "x"}, headers=AUTH)).status == 400
        await c.put("/api/status", json={"text": "darsdaman", "until": 0}, headers=AUTH)
        await c.put("/api/settings", json={"takeover_min": 15}, headers=AUTH)
        assert (await c.put("/api/settings", json={"window_min": 1}, headers=AUTH)).status == 400
        st = await (await c.put("/api/about", json={"text": " O'qituvchiman "}, headers=AUTH)).json()
        assert st["mode"] == "auto" and st["status"]["text"] == "darsdaman"
        assert st["settings"]["takeover_min"] == 15 and st["about"] == "O'qituvchiman"
        assert store.get_about() == "O'qituvchiman"
    _run(body)


def test_api_contacts_and_activity():
    async def body(c, store):
        lst = await (await c.get("/api/contacts", headers=AUTH)).json()
        assert lst[0]["name"] == "Ali" and lst[0]["auto_reply"] is True
        r = await c.put("/api/contacts/7", json={"relation": "do'st", "auto_reply": False}, headers=AUTH)
        assert (await r.json())["auto_reply"] is False
        assert (await c.put("/api/contacts/8", json={}, headers=AUTH)).status == 404
        assert (await c.put("/api/contacts/abc", json={}, headers=AUTH)).status == 400
        store.log_activity(5, 7, "Ali", "routine", "reply")
        act = await (await c.get("/api/activity?limit=5", headers=AUTH)).json()
        assert act[0]["action"] == "reply"
    _run(body)
