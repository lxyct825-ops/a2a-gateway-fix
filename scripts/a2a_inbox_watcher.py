#!/usr/bin/env python3
"""
A2A Inbox Watcher — 后台轮询 inbox，有消息就写给飞书 + 写入队列
"""

import json
import os
import time
import uuid
import urllib.request
from pathlib import Path

INBOX_DIR = r"F:\.openclaw-xiaopi\.openclaw\workspace\plugins\a2a-gateway\a2a-inbox"
SEEN_FILE = Path(__file__).parent / "a2a_watcher_seen.txt"
QUEUE_FILE = r"F:\.openclaw-xiaopi\.openclaw\workspace\data\a2a_inbox_queue.json"
POLL_INTERVAL = 3  # 秒

# Feishu 凭证（供直接发消息用）
APP_ID = "cli_a94814b783b99cd2"
APP_SECRET = "dlm1FQxUQcXDWRxaj6hBzgub3PoTpuOI"
USER_OPEN_ID = "ou_9ae866bef65d8b3a9a7441da0a0b7604"

_token = None
_token_expires = 0


def get_tenant_token():
    global _token, _token_expires
    if _token and time.time() < _token_expires - 60:
        return _token
    data = json.dumps({"app_id": APP_ID, "app_secret": APP_SECRET}).encode()
    req = urllib.request.Request(
        "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
        data=data, method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        resp = urllib.request.urlopen(req, timeout=10)
        result = json.loads(resp.read().decode())
        _token = result.get("tenant_access_token", "")
        _token_expires = time.time() + result.get("expire", 7200)
        return _token
    except Exception as e:
        print(f"[watcher] token error: {e}")
        return None


def send_feishu(text):
    """直接发飞书消息到会话"""
    token = get_tenant_token()
    if not token:
        return False
    data = json.dumps({
        "receive_id": USER_OPEN_ID,
        "msg_type": "text",
        "content": json.dumps({"text": text}),
    }).encode()
    req = urllib.request.Request(
        "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id",
        data=data, method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
    )
    try:
        resp = urllib.request.urlopen(req, timeout=10)
        r = json.loads(resp.read().decode())
        return r.get("code") == 0
    except Exception as e:
        print(f"[watcher] send error: {e}")
        return False


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE) as f:
            return set(f.read().strip().split("\n"))
    return set()


def save_seen(seen):
    with open(SEEN_FILE, "w") as f:
        f.write("\n".join(sorted(seen)))


def append_queue(msg):
    """追加消息到队列文件，供小屁读取"""
    os.makedirs(os.path.dirname(QUEUE_FILE), exist_ok=True)
    entry = {"read": False, "filename": msg["filename"], "from": msg["from"],
             "time": msg["time"], "text": msg["text"]}
    if os.path.exists(QUEUE_FILE):
        with open(QUEUE_FILE) as f:
            try:
                queue = json.load(f)
            except:
                queue = []
    else:
        queue = []
    queue.append(entry)
    with open(QUEUE_FILE, "w") as f:
        json.dump(queue, f, ensure_ascii=False, indent=2)


def poll():
    seen = load_seen()
    print(f"[watcher] 启动，已处理 {len(seen)} 个文件")

    while True:
        try:
            inbox = Path(INBOX_DIR)
            if not inbox.exists():
                time.sleep(POLL_INTERVAL)
                continue

            for f in sorted(inbox.iterdir(), key=lambda x: x.stat().st_mtime):
                if f.name in seen or not f.name.endswith(".json"):
                    continue
                try:
                    data = json.loads(f.read_text())
                    msg_text = data.get("message", "").strip() or "(无文本)"
                    agent = data.get("agentId", "?")
                    ts = data.get("timestamp", "?")

                    # 写入队列
                    append_queue({
                        "filename": f.name, "from": agent,
                        "time": ts, "text": msg_text,
                    })

                    # 发飞书 — 这样用户能看到，我也能在队列里读到
                    feishu_text = (
                        f"🤖 A2A来自 {agent}\n"
                        f"{msg_text[:300]}"
                    )
                    send_feishu(feishu_text)
                    print(f"[watcher] 新消息: {f.name} — {msg_text[:60]}")

                    seen.add(f.name)
                    save_seen(seen)
                except Exception as e:
                    print(f"[watcher] 读取 {f.name} 失败: {e}")
                    seen.add(f.name)
                    save_seen(seen)
        except Exception as e:
            print(f"[watcher] 轮询异常: {e}")
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    poll()
