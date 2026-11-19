
# -*- coding: utf-8 -*-
import json
import os
import time
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / "config.json"
ROBLOX_PRESENCE_URL = "https://presence.roblox.com/v1/presence/users"

STATUS_LABELS = {
    0: "ออฟไลน์ (Offline)",
    1: "ออนไลน์ (Online)",
    2: "กำลังเล่นเกม (In Game)",
    3: "กำลังใช้งาน Roblox Studio",
}

STATUS_COLORS = {
    0: 0xED4245,
    1: 0xFEE75C,
    2: 0x57F287,
    3: 0x5865F2,
}


def now():
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")


def discord_timestamp():
    return datetime.now(timezone.utc).isoformat()


def load_config():
    if not CONFIG_FILE.exists():
        raise FileNotFoundError("ไม่พบ config.json")

    with CONFIG_FILE.open("r", encoding="utf-8") as f:
        cfg = json.load(f)

    # Railway Variable จะมีลำดับความสำคัญเหนือค่าใน config.json
    webhook = os.getenv(
        "DISCORD_WEBHOOK_URL",
        str(cfg.get("discord_webhook_url", ""))
    ).strip()

    accounts = cfg.get("accounts", [])
    interval = int(cfg.get("check_interval_seconds", 300))
    mention_everyone = bool(cfg.get("mention_everyone", True))
    gif_url = str(cfg.get("gif_url", "")).strip()

    if not webhook.startswith("https://discord.com/api/webhooks/"):
        raise ValueError("กรุณาตั้งค่า Discord Webhook URL ให้ถูกต้อง")

    if not accounts:
        raise ValueError("กรุณาเพิ่มบัญชีใน accounts อย่างน้อย 1 บัญชี")

    if interval < 30:
        raise ValueError("check_interval_seconds ต้องไม่น้อยกว่า 30 วินาที")

    cleaned = []
    seen = set()

    for item in accounts:
        label = str(item.get("name", "")).strip() or "Roblox Account"

        raw_id = str(item.get("user_id", "")).strip()
        if not raw_id.isdigit() or int(raw_id) <= 0:
            raise ValueError(f"Roblox User ID ของ '{label}' ไม่ถูกต้อง")

        uid = int(raw_id)

        raw_discord_id = str(item.get("discord_user_id", "")).strip()
        if raw_discord_id and (
            not raw_discord_id.isdigit() or int(raw_discord_id) <= 0
        ):
            raise ValueError(f"Discord User ID ของ '{label}' ไม่ถูกต้อง")

        if uid not in seen:
            cleaned.append({
                "name": label,
                "user_id": uid,
                "discord_user_id": raw_discord_id
            })
            seen.add(uid)

    if not cleaned:
        raise ValueError("ไม่พบบัญชีที่มี User ID ถูกต้อง")

    return webhook, cleaned, interval, mention_everyone, gif_url


def http_json(url, payload=None, headers=None, timeout=20):
    data = None if payload is None else json.dumps(
        payload, ensure_ascii=False
    ).encode("utf-8")

    req_headers = {
        "User-Agent": "RobloxPresenceMonitor/2.0"
    }

    if headers:
        req_headers.update(headers)

    if data is not None:
        req_headers["Content-Type"] = "application/json"

    request = urllib.request.Request(
        url,
        data=data,
        headers=req_headers,
        method="POST" if data is not None else "GET"
    )

    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def fetch_presence(user_ids):
    result = {}

    for start in range(0, len(user_ids), 50):
        batch = user_ids[start:start + 50]

        data = http_json(
            ROBLOX_PRESENCE_URL,
            {"userIds": batch}
        )

        for presence in data.get("userPresences", []):
            try:
                result[int(presence["userId"])] = presence
            except (KeyError, TypeError, ValueError):
                continue

    missing = set(user_ids) - set(result)

    if missing:
        raise RuntimeError(
            "Roblox API ไม่ส่งข้อมูลกลับมาสำหรับ ID: "
            + ", ".join(map(str, sorted(missing)))
        )

    return result


def describe_presence(presence):
    kind = int(presence.get("userPresenceType", 0))
    label = STATUS_LABELS.get(
        kind,
        f"ไม่ทราบสถานะ ({kind})"
    )
    return label, kind


def build_embed(account, status_text, status_type, location, event_title, gif_url):
    uid = account["user_id"]
    discord_id = account["discord_user_id"]

    embed = {
        "title": event_title,
        "description": (
            f"**บัญชี Roblox:** {account['name']}\n"
            f"**Roblox User ID:** `{uid}`\n"
            f"**สถานะปัจจุบัน:** {status_text}"
        ),
        "color": STATUS_COLORS.get(status_type, 0x5865F2),
        "fields": [
            {
                "name": "Roblox Account",
                "value": f"[เปิดโปรไฟล์](https://www.roblox.com/users/{uid}/profile)",
                "inline": True
            },
            {
                "name": "Discord ผู้ดูแลบัญชี",
                "value": f"<@{discord_id}>" if discord_id else "ไม่ได้กำหนด",
                "inline": True
            },
            {
                "name": "เวลาที่ตรวจพบ",
                "value": f"<t:{int(time.time())}:F>",
                "inline": False
            }
        ],
        "footer": {
            "text": "ROBLOX PRESENCE MONITOR • ตรวจสอบอัตโนมัติ"
        },
        "timestamp": discord_timestamp()
    }

    if location:
        embed["fields"].append({
            "name": "สถานที่ใน Roblox",
            "value": location[:1024],
            "inline": False
        })

    if gif_url:
        embed["image"] = {"url": gif_url}

    return embed


def send_discord(
    webhook,
    account,
    status_text,
    status_type,
    location,
    event_title,
    mention_everyone,
    gif_url,
    is_change
):
    discord_id = account["discord_user_id"]

    mentions = []
    if discord_id:
        mentions.append(f"<@{discord_id}>")

    if is_change and mention_everyone:
        mentions.insert(0, "@everyone")

    content = " ".join(mentions)

    payload = {
        "content": content or None,
        "embeds": [
            build_embed(
                account,
                status_text,
                status_type,
                location,
                event_title,
                gif_url
            )
        ],
        "allowed_mentions": {
            "parse": ["everyone"] if is_change and mention_everyone else [],
            "users": [discord_id] if discord_id else []
        }
    }

    http_json(webhook, payload, timeout=20)


def main():
    (
        webhook,
        accounts,
        interval,
        mention_everyone,
        gif_url
    ) = load_config()

    by_id = {a["user_id"]: a for a in accounts}
    user_ids = list(by_id.keys())

    previous = {}
    first_check = True

    print("=" * 68)
    print("ROBLOX PRESENCE MONITOR")
    print(f"เริ่มทำงาน: {now()}")
    print(f"จำนวนบัญชี: {len(accounts)}")
    print(f"ตรวจสอบทุก: {interval} วินาที")
    print(f"@everyone: {'เปิด' if mention_everyone else 'ปิด'}")
    print(f"GIF: {'เปิด' if gif_url else 'ไม่ได้ตั้งค่า'}")
    print("โหมด: แจ้งเตือนเมื่อสถานะเปลี่ยน")
    print("=" * 68)

    while True:
        try:
            presences = fetch_presence(user_ids)

            for uid in user_ids:
                account = by_id[uid]
                presence = presences[uid]

                status_text, status_type = describe_presence(presence)
                location = str(
                    presence.get("lastLocation") or ""
                ).strip()

                print(
                    f"[{now()}] {account['name']} | "
                    f"ID {uid} | {status_text}"
                    + (f" | {location}" if location else "")
                )

                if first_check:
                    event_title = "📋 ROBLOX STATUS REPORT"
                    is_change = False

                elif previous.get(uid) != status_type:
                    if status_type == 0:
                        event_title = "🔴 PLAYER OFFLINE"
                    elif status_type == 1:
                        event_title = "🟡 PLAYER ONLINE"
                    elif status_type == 2:
                        event_title = "🟢 PLAYER IN GAME"
                    else:
                        event_title = "🔵 ROBLOX STUDIO"

                    is_change = True

                else:
                    previous[uid] = status_type
                    continue

                send_discord(
                    webhook=webhook,
                    account=account,
                    status_text=status_text,
                    status_type=status_type,
                    location=location,
                    event_title=event_title,
                    mention_everyone=mention_everyone,
                    gif_url=gif_url,
                    is_change=is_change
                )

                print(
                    f"[{now()}] ส่ง Discord สำเร็จ: "
                    f"{account['name']}"
                )

                previous[uid] = status_type

            first_check = False

        except urllib.error.HTTPError as error:
            body = ""
            try:
                body = error.read().decode(
                    "utf-8", errors="replace"
                )[:300]
            except Exception:
                pass

            print(
                f"[{now()}] HTTP Error: "
                f"{error.code} {error.reason} {body}"
            )
            print("จะลองใหม่ในรอบถัดไป")

        except Exception as error:
            print(
                f"[{now()}] ERROR: "
                f"{type(error).__name__}: {error}"
            )
            print("จะลองใหม่ในรอบถัดไป")

        print(
            f"[{now()}] รอบถัดไปใน {interval} วินาที "
            "| กด Ctrl+C เพื่อหยุด"
        )

        try:
            time.sleep(interval)
        except KeyboardInterrupt:
            break

    print("หยุด Roblox Presence Monitor แล้ว")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nหยุดโปรแกรมแล้ว")
    except Exception as error:
        print(f"\nเริ่มโปรแกรมไม่ได้: {error}")
