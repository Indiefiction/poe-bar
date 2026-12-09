"""Twitch chat, read only: an anonymous IRC connection (no login, no token).

Connects over TLS to irc.chat.twitch.tv:6697 as "justinfan<random>" (Twitch's anonymous
read-only nick), asks for tags and commands (CAP REQ) and joins one channel. Nothing is ever
sent to the channel. Runs in its own thread with PING/PONG and reconnects with a growing
pause; every event reaches the GTK thread through GLib.idle_add (on_event).

parse(line) and message_parts(text, emotes, third_party) have no GTK or network and are tested
in packaging/tests/test_logic.py.
"""
import random
import re
import socket
import ssl
import threading
import time

HOST, PORT = "irc.chat.twitch.tv", 6697
CHANNEL_RE = re.compile(r"^[a-z0-9_]{3,25}$")
_TAG_ESC = {"\\s": " ", "\\:": ";", "\\\\": "\\", "\\r": "\r", "\\n": "\n"}


def clean_channel(text):
    """'#SomeOne ' or 'twitch.tv/someone' -> 'someone'; '' if it is not a channel name."""
    t = (text or "").strip().lower()
    t = re.sub(r"^(https?://)?(www\.)?twitch\.tv/", "", t).strip("/").lstrip("#")
    return t if CHANNEL_RE.match(t) else ""


def _unescape(value):
    return re.sub(r"\\[s:\\rn]?", lambda m: _TAG_ESC.get(m.group(0), ""), value)


def parse(line):
    """One IRC line -> {"tags": {}, "prefix", "nick", "command", "params": [], "text"} or None."""
    line = line.rstrip("\r\n")
    if not line:
        return None
    tags = {}
    if line.startswith("@"):
        raw, _, line = line[1:].partition(" ")
        for part in raw.split(";"):
            k, _, v = part.partition("=")
            tags[k] = _unescape(v)
    prefix = ""
    if line.startswith(":"):
        prefix, _, line = line[1:].partition(" ")
    text = None
    if " :" in line:
        line, _, text = line.partition(" :")
    elif line.startswith(":"):
        line, text = "", line[1:]
    parts = line.split()
    if not parts:
        return None
    return {"tags": tags, "prefix": prefix, "nick": prefix.split("!")[0], "command": parts[0].upper(),
            "params": parts[1:], "text": text}


def roles(tags):
    """Broadcaster / mod / vip / sub from the badges tag."""
    badges = {b.split("/")[0] for b in tags.get("badges", "").split(",") if b}
    out = []
    for key, name in (("broadcaster", "broadcaster"), ("moderator", "mod"), ("vip", "vip"),
                      ("subscriber", "sub"), ("founder", "sub")):
        if key in badges and name not in out:
            out.append(name)
    return out


def twitch_emotes(tag):
    """emotes tag '25:0-4,12-16/1902:6-10' -> [(start, end, id)] sorted (end inclusive)."""
    out = []
    for part in (tag or "").split("/"):
        eid, _, ranges = part.partition(":")
        for r in ranges.split(","):
            a, _, b = r.partition("-")
            if a.isdigit() and b.isdigit():
                out.append((int(a), int(b), eid))
    return sorted(out)


def message_parts(text, emotes, third_party):
    """A chat message -> [("text", str) | ("emote", key, name)].

    emotes: [(start, end, id)] of Twitch's own emotes (code point ranges, from the tag);
    third_party: {name: key} of 7TV / BTTV / FFZ emotes (already in the order of precedence).
    Twitch's own emotes first; the rest is split at spaces and each word looked up.
    """
    parts, pos = [], 0

    def plain(chunk):
        for word in re.split(r"(\s+)", chunk):
            if not word:
                continue
            if word in third_party:
                parts.append(("emote", third_party[word], word))
            elif parts and parts[-1][0] == "text":
                parts[-1] = ("text", parts[-1][1] + word)
            else:
                parts.append(("text", word))

    for a, b, eid in emotes:
        if a < pos or b >= len(text):
            continue
        plain(text[pos:a])
        parts.append(("emote", "twitch:" + eid, text[a:b + 1]))
        pos = b + 1
    plain(text[pos:])
    return parts


def event_of(msg):
    """A parsed IRC message -> an event dict for the chat view, or None.

    kinds: message, clear (whole chat), clear_user (timeout/ban: user_id), delete (msg_id),
    room (room_id), joined, notice."""
    if msg is None:
        return None
    c, t = msg["command"], msg["tags"]
    if c == "PRIVMSG":
        text = msg["text"] or ""
        action = text.startswith("\x01ACTION ") and text.endswith("\x01")
        if action:
            text = text[8:-1]
        return {"kind": "message", "id": t.get("id", ""), "user": t.get("display-name") or msg["nick"],
                "login": msg["nick"], "user_id": t.get("user-id", ""), "color": t.get("color", ""),
                "roles": roles(t), "text": text, "emotes": twitch_emotes(t.get("emotes", "")),
                "action": action, "ts": int(t.get("tmi-sent-ts", "0") or 0) / 1000 or time.time()}
    if c == "CLEARCHAT":
        if msg["text"]:
            return {"kind": "clear_user", "user_id": t.get("target-user-id", ""), "login": msg["text"]}
        return {"kind": "clear"}
    if c == "CLEARMSG":
        return {"kind": "delete", "msg_id": t.get("target-msg-id", "")}
    if c == "ROOMSTATE" and t.get("room-id"):
        return {"kind": "room", "room_id": t["room-id"]}
    if c == "JOIN":
        return {"kind": "joined"}
    if c == "NOTICE":
        return {"kind": "notice", "text": msg["text"] or ""}
    return None


class TwitchChat:
    """Reads one channel. on_event(dict) and on_status(text) are called in the GTK thread."""

    def __init__(self, channel, on_event, on_status, idle_add):
        self.channel = channel
        self.on_event, self.on_status, self.idle_add = on_event, on_status, idle_add
        self.stop_flag = threading.Event()
        self.sock = None
        self.thread = threading.Thread(target=self.run, name="twitch-chat", daemon=True)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self.stop_flag.set()
        s = self.sock
        if s is not None:
            try:
                s.close()
            except OSError:
                pass

    def status(self, text):
        self.idle_add(self.on_status, text)

    def run(self):
        pause = 2
        while not self.stop_flag.is_set():
            try:
                self.session()
                pause = 2
            except Exception as e:  # network trouble: try again, waiting a little longer each time
                if self.stop_flag.is_set():
                    break
                self.status(f"offline ({type(e).__name__}), retry in {pause} s")
            if self.stop_flag.wait(pause):
                break
            pause = min(pause * 2, 60)

    def session(self):
        self.status("connecting")
        ctx = ssl.create_default_context()
        raw = socket.create_connection((HOST, PORT), timeout=15)
        self.sock = s = ctx.wrap_socket(raw, server_hostname=HOST)
        nick = f"justinfan{random.randint(10000, 99999)}"

        def send(line):
            s.sendall((line + "\r\n").encode("utf-8"))

        send("CAP REQ :twitch.tv/tags twitch.tv/commands")
        send(f"NICK {nick}")  # justinfan<number>: read only, no password
        send(f"JOIN #{self.channel}")
        s.settimeout(330)  # Twitch pings every ~5 minutes
        buf = b""
        while not self.stop_flag.is_set():
            data = s.recv(65536)
            if not data:
                raise ConnectionError("closed")
            buf += data
            *lines, buf = buf.split(b"\r\n")
            for raw_line in lines:
                line = raw_line.decode("utf-8", "replace")
                if line.startswith("PING"):
                    send("PONG" + line[4:])
                    continue
                msg = parse(line)
                if msg is None:
                    continue
                if msg["command"] == "RECONNECT":
                    raise ConnectionError("server asked to reconnect")
                ev = event_of(msg)
                if ev is not None:
                    if ev["kind"] == "joined":
                        self.status("connected")
                    self.idle_add(self.on_event, ev)
