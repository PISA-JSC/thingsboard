#!/usr/bin/env python3
"""
SAWACO datalogger bridge -> ThingsBoard Edge (MQTT Gateway API).

Polls the SAWACO site API, then publishes to ThingsBoard as a *gateway device*:
  - each site (SiteId) becomes one ThingsBoard device of type "datalogger" (auto-created on first message)
  - static info (location, lat/lng, channel limits/units) -> device attributes
  - channel values (LastValue, LastIndex, Status) -> telemetry with the logger's own timestamp
Only readings newer than the last one sent are published (state kept in state.json).

Config comes from environment variables / .env (see .env.example). Secrets are never hard-coded.

Usage:
  python3 sawaco_bridge.py                     # run forever, poll every POLL_SECONDS
  python3 sawaco_bridge.py --once              # one poll, then exit
  python3 sawaco_bridge.py --from-file sample.json --dry-run   # test parsing, print payloads, no network
"""
import argparse
import hashlib
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
log = logging.getLogger("sawaco-bridge")


# ---------------------------------------------------------------- config
def load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines); real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def cfg(name: str, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        sys.exit(f"Thiếu cấu hình {name} (đặt trong .env hoặc biến môi trường)")
    return value


# ---------------------------------------------------------------- parsing
def to_number(value):
    """LastValue may be a number or a string like "867.40"."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    try:
        return float(str(value).replace(",", "."))
    except ValueError:
        return None


def parse_ts(text, tz_offset_hours: float):
    """
    API timestamps look like '2026-12-15T14:15:00.000Z'. In the sample the 'Z' value is actually
    Vietnam local time (14:15 'Z' while it was ~14:44 in Vietnam), so we treat it as local time and
    shift by TIMESTAMP_TZ_OFFSET_HOURS (default 7). Set it to 0 if the API really returns UTC.
    Returns epoch milliseconds, or None.
    """
    if not text:
        return None
    try:
        dt = datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    dt -= timedelta(hours=tz_offset_hours)
    return int(dt.timestamp() * 1000)


def channel_key(channel: dict, used: set) -> str:
    """Telemetry key for a channel: ChannelName (e.g. ApLuc, LuuLuongThuan); unique within a site."""
    name = channel.get("ChannelName") or channel.get("ChannelId") or "channel"
    key = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if key in used:
        key = f"{key}_{channel.get('ChannelId', len(used))}"
    used.add(key)
    return key


def device_name(site: dict) -> str:
    return site.get("SiteId") or f"Logger {site.get('LoggerId')}"


def site_attributes(site: dict) -> dict:
    attrs = {
        "siteId": site.get("SiteId"),
        "loggerId": site.get("LoggerId"),
        "location": site.get("Location"),
        "latitude": to_number(site.get("Latitude")),
        "longitude": to_number(site.get("Longitude")),
        "displayGroup": site.get("DisplayGroup"),
        "intervalMinutes": site.get("Interval"),
        "isDisplay": site.get("IsDisplay"),
        "note": site.get("Note"),
    }
    used = set()
    for ch in site.get("ListChannel") or []:
        key = channel_key(ch, used)
        attrs[f"{key}_unit"] = ch.get("Unit")
        attrs[f"{key}_min"] = to_number(ch.get("BaseMin"))
        attrs[f"{key}_max"] = to_number(ch.get("BaseMax"))
        attrs[f"{key}_channelId"] = ch.get("ChannelId")
    return {k: v for k, v in attrs.items() if v is not None}


def site_telemetry(site: dict, tz_offset: float, state: dict) -> list:
    """Return [{"ts": ms, "values": {...}}, ...] with only readings newer than already sent."""
    by_ts = {}
    used = set()
    for ch in site.get("ListChannel") or []:
        key = channel_key(ch, used)
        cid = ch.get("ChannelId") or key

        ts = parse_ts(ch.get("TimeStamp"), tz_offset)
        value = to_number(ch.get("LastValue"))
        if ts and value is not None and ts > state.get(cid, 0):
            row = by_ts.setdefault(ts, {})
            row[key] = value
            if ch.get("Status") is not None:
                row[f"{key}_status"] = ch.get("Status")
            state[cid] = ts

        its = parse_ts(ch.get("IndexTimeStamp"), tz_offset)
        index = to_number(ch.get("LastIndex"))
        if its and index is not None and its > state.get(cid + "#index", 0):
            by_ts.setdefault(its, {})[f"{key}_index"] = round(index, 3)
            state[cid + "#index"] = its
    return [{"ts": ts, "values": vals} for ts, vals in sorted(by_ts.items())]


# ---------------------------------------------------------------- I/O
def fetch_sites(url: str, cookie: str, timeout: int = 30) -> list:
    import requests  # imported here so --dry-run works without it

    resp = requests.get(url, headers={"Cookie": cookie, "Accept": "application/json"}, timeout=timeout)
    if resp.status_code in (401, 403):
        raise RuntimeError(f"API trả về {resp.status_code}: cookie hết hạn hoặc sai, cập nhật SAWACO_COOKIE")
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, dict):  # tolerate {"data": [...]} style wrappers
        data = data.get("data") or data.get("result") or data.get("items") or []
    if not isinstance(data, list):
        raise RuntimeError("Response không phải danh sách site")
    return data


class GatewayPublisher:
    def __init__(self, host: str, port: int, token: str, device_type: str):
        import paho.mqtt.client as mqtt

        self.device_type = device_type
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sawaco-bridge-{os.getpid()}")
        self.client.username_pw_set(token)
        self.client.on_connect = lambda c, u, f, rc, p=None: log.info("MQTT kết nối: %s", rc)
        self.client.on_disconnect = lambda c, u, f, rc, p=None: log.warning("MQTT mất kết nối: %s", rc)
        self.client.connect(host, port, keepalive=60)
        self.client.loop_start()
        self.connected_devices = set()

    def _pub(self, topic: str, payload: dict):
        info = self.client.publish(topic, json.dumps(payload, ensure_ascii=False), qos=1)
        info.wait_for_publish(timeout=30)

    def connect_device(self, name: str):
        if name not in self.connected_devices:
            self._pub("v1/gateway/connect", {"device": name, "type": self.device_type})
            self.connected_devices.add(name)

    def attributes(self, name: str, attrs: dict):
        self._pub("v1/gateway/attributes", {name: attrs})

    def telemetry(self, name: str, rows: list):
        self._pub("v1/gateway/telemetry", {name: rows})

    def close(self):
        self.client.loop_stop()
        self.client.disconnect()


class DryRunPublisher:
    def connect_device(self, name):
        print(f"[connect]   {name}")

    def attributes(self, name, attrs):
        print(f"[attributes] {name}: {json.dumps(attrs, ensure_ascii=False)}")

    def telemetry(self, name, rows):
        print(f"[telemetry] {name}: {json.dumps(rows, ensure_ascii=False)}")

    def close(self):
        pass


def load_state(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return {"channels": {}, "attr_hash": {}}


def save_state(path: Path, state: dict):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(path)


def process(sites: list, pub, state: dict, tz_offset: float, only_groups: set):
    sent = 0
    for site in sites:
        if only_groups and site.get("DisplayGroup") not in only_groups:
            continue
        name = device_name(site)
        pub.connect_device(name)

        attrs = site_attributes(site)
        h = hashlib.md5(json.dumps(attrs, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if state["attr_hash"].get(name) != h:
            pub.attributes(name, attrs)
            state["attr_hash"][name] = h

        rows = site_telemetry(site, tz_offset, state["channels"])
        if rows:
            pub.telemetry(name, rows)
            sent += len(rows)
    return sent


def main():
    load_dotenv(BASE_DIR / ".env")
    ap = argparse.ArgumentParser(description="SAWACO API -> ThingsBoard Edge bridge")
    ap.add_argument("--once", action="store_true", help="poll once and exit")
    ap.add_argument("--dry-run", action="store_true", help="print payloads instead of publishing")
    ap.add_argument("--from-file", help="read sites from a JSON file instead of calling the API")
    args = ap.parse_args()

    logging.basicConfig(level=cfg("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")

    tz_offset = float(cfg("TIMESTAMP_TZ_OFFSET_HOURS", "7"))
    poll = int(cfg("POLL_SECONDS", "300"))
    only_groups = {g.strip() for g in (cfg("ONLY_GROUPS", "") or "").split(",") if g.strip()}
    state_path = BASE_DIR / cfg("STATE_FILE", "state.json")
    state = load_state(state_path) if not args.dry_run else {"channels": {}, "attr_hash": {}}

    if args.dry_run:
        pub = DryRunPublisher()
    else:
        pub = GatewayPublisher(
            cfg("TB_MQTT_HOST", "localhost"),
            int(cfg("TB_MQTT_PORT", "11883")),
            cfg("TB_GATEWAY_TOKEN", required=True),
            cfg("TB_DEVICE_TYPE", "datalogger"),
        )

    try:
        while True:
            try:
                if args.from_file:
                    sites = json.loads(Path(args.from_file).read_text(encoding="utf-8"))
                else:
                    sites = fetch_sites(cfg("SAWACO_API_URL", required=True), cfg("SAWACO_COOKIE", required=True))
                n = process(sites, pub, state, tz_offset, only_groups)
                log.info("Đã xử lý %d site, gửi %d bản ghi telemetry mới", len(sites), n)
                if not args.dry_run:
                    save_state(state_path, state)
            except Exception as e:  # keep the bridge alive; next poll retries
                log.error("Lỗi lượt poll: %s", e)
            if args.once or args.dry_run:
                break
            time.sleep(poll)
    finally:
        pub.close()


if __name__ == "__main__":
    main()
