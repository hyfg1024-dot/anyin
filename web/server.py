#!/usr/bin/env python3
"""
安隐 · 极简本地服务（零第三方依赖）
通过原生 Swift EventKit 桥接 (bin/anyin-cal) 直接读写 macOS iCloud「安隐」日历与提醒事项。
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.dirname(os.path.abspath(__file__))
BIN_PATH = os.path.join(ROOT_DIR, "bin", "anyin-cal")
REMINDERS_CFG = os.path.join(ROOT_DIR, ".anyin_reminders.json")

DEFAULT_REMINDERS = [
    {"title": "安 · 晨", "time": "07:00", "enabled": True},
    {"title": "安 · 午", "time": "14:00", "enabled": False},
    {"title": "安 · 晚", "time": "21:30", "enabled": True},
]

DEMO_MODE = False
DEMO_EVENTS = []
DEMO_ACTIVE = None


def init_demo_data():
    global DEMO_EVENTS
    today = datetime.date.today()
    sample = [
        (today - datetime.timedelta(days=2), "an", "静坐", "07:10", 30),
        (today - datetime.timedelta(days=2), "an", "深度", "09:30", 90),
        (today - datetime.timedelta(days=2), "yin", "隐", "11:20", 0),
        (today - datetime.timedelta(days=2), "yin", "隐", "15:40", 0),
        (today - datetime.timedelta(days=1), "an", "唱诵", "07:00", 20),
        (today - datetime.timedelta(days=1), "an", "运动", "18:00", 40),
        (today - datetime.timedelta(days=1), "an", "读经", "21:30", 25),
        (today - datetime.timedelta(days=1), "yin", "隐", "14:10", 0),
        (today, "an", "专注", "09:00", 45),
        (today, "yin", "隐", "10:30", 0),
        (today, "yin", "隐", "14:20", 0),
    ]
    DEMO_EVENTS = []
    for idx, (d, typ, cat, hm, dur) in enumerate(sample, 1):
        h, m = map(int, hm.split(":"))
        st = datetime.datetime(d.year, d.month, d.day, h, m)
        en = st + datetime.timedelta(minutes=max(1, dur))
        DEMO_EVENTS.append({
            "id": f"demo-{idx}",
            "title": "隐" if typ == "yin" else f"安 · {cat}",
            "type": typ,
            "category": cat,
            "in_progress": False,
            "start": st.isoformat(),
            "end": en.isoformat(),
            "duration_min": dur,
            "notes": "",
        })


def run_cal(args: list[str]) -> dict:
    if not os.path.exists(BIN_PATH):
        return {"ok": False, "error": "未找到日历桥接程序 bin/anyin-cal，请先运行 ./setup.sh"}
    try:
        res = subprocess.run([BIN_PATH, *args], capture_output=True, text=True, timeout=15)
    except Exception as e:
        return {"ok": False, "error": f"调用日历桥接失败：{e}"}

    raw = (res.stdout or "").strip()
    if not raw:
        return {"ok": False, "error": (res.stderr or "日历桥接无输出").strip()}
    try:
        return json.loads(raw)
    except Exception:
        return {"ok": False, "error": f"解析返回失败：{raw[:200]}"}


def load_saved_reminders() -> list:
    if os.path.exists(REMINDERS_CFG):
        try:
            with open(REMINDERS_CFG, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_REMINDERS


def save_reminders_cfg(items: list) -> None:
    try:
        with open(REMINDERS_CFG, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class AnyinHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return  # 保持终端安静

    def _send_json(self, data: dict, status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8", errors="ignore")
        try:
            return json.loads(raw)
        except Exception:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            index_path = os.path.join(WEB_DIR, "index.html")
            with open(index_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if path == "/api/month":
            qs = parse_qs(parsed.query)
            ym = qs.get("ym", [datetime.date.today().strftime("%Y-%m")])[0]
            if DEMO_MODE:
                events = [e for e in DEMO_EVENTS if e["start"].startswith(ym)]
                self._send_json({
                    "ok": True,
                    "demo": True,
                    "month": ym,
                    "calendar": "安隐（演示）",
                    "source": "Local Demo",
                    "events": events,
                    "active": DEMO_ACTIVE,
                })
                return
            self._send_json(run_cal(["list", ym]))
            return

        if path == "/api/reminders":
            saved = load_saved_reminders()
            self._send_json({"ok": True, "reminders": saved})
            return

        self.send_error(404)

    def do_POST(self):
        global DEMO_ACTIVE, DEMO_EVENTS
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json_body()

        if path == "/api/yin":
            note = str(data.get("note", "")).strip()
            time_iso = str(data.get("time", "")).strip()
            if DEMO_MODE:
                now = datetime.datetime.now()
                ev = {
                    "id": f"demo-yin-{int(now.timestamp())}",
                    "title": "隐",
                    "type": "yin",
                    "category": "隐",
                    "in_progress": False,
                    "start": time_iso or now.isoformat(),
                    "end": (now + datetime.timedelta(minutes=1)).isoformat(),
                    "duration_min": 0,
                    "notes": note,
                }
                DEMO_EVENTS.append(ev)
                self._send_json({"ok": True, "event": ev})
                return
            cmd = ["add-yin"]
            if note:
                cmd += ["--note", note]
            if time_iso:
                cmd += ["--time", time_iso]
            self._send_json(run_cal(cmd))
            return

        if path == "/api/an/start":
            category = str(data.get("category", "专注")).strip()
            note = str(data.get("note", "")).strip()
            if DEMO_MODE:
                now = datetime.datetime.now()
                DEMO_ACTIVE = {
                    "id": f"demo-act-{int(now.timestamp())}",
                    "title": f"安 · {category} · 进行中",
                    "type": "an",
                    "category": category,
                    "in_progress": True,
                    "start": now.isoformat(),
                    "end": (now + datetime.timedelta(minutes=1)).isoformat(),
                    "duration_min": 0,
                    "notes": note,
                }
                self._send_json({"ok": True, "event": DEMO_ACTIVE})
                return
            cmd = ["start-an", category]
            if note:
                cmd += ["--note", note]
            self._send_json(run_cal(cmd))
            return

        if path == "/api/an/end":
            note = str(data.get("note", "")).strip()
            if DEMO_MODE:
                if not DEMO_ACTIVE:
                    self._send_json({"ok": False, "error": "当前没有进行中的记录"})
                    return
                now = datetime.datetime.now()
                st = datetime.datetime.fromisoformat(DEMO_ACTIVE["start"])
                dur = max(1, int(round((now - st).total_seconds() / 60)))
                ev = dict(DEMO_ACTIVE)
                ev["title"] = f"安 · {ev['category']}"
                ev["in_progress"] = False
                ev["end"] = now.isoformat()
                ev["duration_min"] = dur
                if note:
                    ev["notes"] = note
                DEMO_EVENTS.append(ev)
                DEMO_ACTIVE = None
                self._send_json({"ok": True, "event": ev})
                return
            cmd = ["end-an"]
            if note:
                cmd += ["--note", note]
            self._send_json(run_cal(cmd))
            return

        if path == "/api/an/add":
            category = str(data.get("category", "专注")).strip()
            start_iso = str(data.get("start", "")).strip()
            duration = int(data.get("duration_min", 30))
            note = str(data.get("note", "")).strip()
            if not start_iso:
                now = datetime.datetime.now()
                start_iso = (now - datetime.timedelta(minutes=duration)).isoformat()
            if DEMO_MODE:
                st = datetime.datetime.fromisoformat(start_iso)
                en = st + datetime.timedelta(minutes=duration)
                ev = {
                    "id": f"demo-an-{int(datetime.datetime.now().timestamp())}",
                    "title": f"安 · {category}",
                    "type": "an",
                    "category": category,
                    "in_progress": False,
                    "start": st.isoformat(),
                    "end": en.isoformat(),
                    "duration_min": duration,
                    "notes": note,
                }
                DEMO_EVENTS.append(ev)
                self._send_json({"ok": True, "event": ev})
                return
            cmd = ["add-an", category, start_iso, str(duration)]
            if note:
                cmd += ["--note", note]
            self._send_json(run_cal(cmd))
            return

        if path == "/api/delete":
            ev_id = str(data.get("id", "")).strip()
            if not ev_id:
                self._send_json({"ok": False, "error": "缺少记录 ID"})
                return
            if DEMO_MODE:
                DEMO_EVENTS = [e for e in DEMO_EVENTS if e["id"] != ev_id]
                if DEMO_ACTIVE and DEMO_ACTIVE["id"] == ev_id:
                    DEMO_ACTIVE = None
                self._send_json({"ok": True, "deleted": ev_id})
                return
            self._send_json(run_cal(["delete", ev_id]))
            return

        if path == "/api/reminders/sync":
            items = data.get("reminders", [])
            save_reminders_cfg(items)
            if DEMO_MODE:
                self._send_json({"ok": True, "demo": True})
                return
            self._send_json(run_cal(["reminders-sync", json.dumps(items, ensure_ascii=False)]))
            return

        self.send_error(404)


def main():
    global DEMO_MODE
    parser = argparse.ArgumentParser(description="安隐本地服务")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--demo", action="store_true", help="演示模式（不读写系统日历）")
    args = parser.parse_args()

    DEMO_MODE = args.demo
    if DEMO_MODE:
        init_demo_data()

    server = ThreadingHTTPServer((args.host, args.port), AnyinHandler)
    print(f"安隐已就绪：http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
