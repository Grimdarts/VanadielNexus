"""Talks to the VanadielNexus Windower addon over localhost UDP, on Qt's event loop (no threads).

    addon --(5017: JSON {"type":"STATE_UPDATE","state":{...}} | LAYOUT_REQUEST | LAYOUT_RESULT
                   | HEARTBEAT | GOODBYE | MOVE_PROGRESS | MOVE_RESULT)--> app
    app   --(listen port: "SCAN" | "ADDON|load|name" | "CMD|<windower command>" | "LAYOUT_*|...")--> addon

Addon 1.7.0 binds an OS-assigned port and reports it as "listen_port", so up to six Windower instances
on one PC each get their own session (contract v1.2 §13). Older addons have no "listen_port"; they keep
the single-session path on port 5018 exactly as before.

The addon sends state on load, job change, zone change and scan; 1.7.0 adds a heartbeat about every 10 s
and a goodbye on unload/logout, so a multibox session that goes quiet for SESSION_TIMEOUT is dropped.
"""
import json
import re
import secrets
import time
from types import SimpleNamespace

# Hex fragments keep Lua's byte-oriented UTF-8 splitting lossless.
MAX_DATAGRAM = 24000
MAX_SCAN_BYTES = 2 * 1024 * 1024
MAX_CHUNKS = 256
MAX_PENDING = 4
SCAN_TTL = 15.0
MAX_SESSIONS = 6
SESSION_TIMEOUT = 30.0
MAX_RETIRED = 64

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import QAbstractSocket, QHostAddress, QUdpSocket

from ..core import addon_characters, bag_overlay, buff_casters, loot_popups, overlay_look, party_extras, small_addons, stats_overlay
from ..core.parser_store import ParserStore

LISTEN_PORT = 5017
SEND_PORT = 5018


LAYOUT_MESSAGES = ("LAYOUT_REQUEST", "LAYOUT_RESULT", "LAYOUT_DRAGGED")
PRESENCE_MESSAGES = ("HEARTBEAT", "GOODBYE")
MOVE_MESSAGES = ("MOVE_PROGRESS", "MOVE_RESULT")


def _listen_port(packet):
    """The addon's reported reply port, or None for an addon older than 1.7.0."""
    port = packet.get("listen_port") if isinstance(packet, dict) else None
    return port if type(port) is int and 1024 <= port <= 65535 else None


def _valid_order(packet) -> bool:
    session, sequence = packet.get("session_id"), packet.get("update_seq")
    return (isinstance(session, str) and 1 <= len(session) <= 128 and '|' not in session
            and type(sequence) is int and 1 <= sequence <= 9007199254740991)


def character_key(state):
    """(character casefolded, server) for a published state; server is None when unknown."""
    name = state.get("player_name") if isinstance(state, dict) else None
    if not isinstance(name, str) or not name.strip():
        return None
    server = state.get("server")
    return name.strip().casefold(), server if type(server) is int and server >= 1 else None


class _Session:
    """One verified addon instance (1.7.0+). Field names match the legacy single-session fields on
    GameBridge, so snapshot assembly and publication run unchanged on either."""

    def __init__(self, session_id, challenge, port, now):
        self.session_id = session_id
        self._session_challenge = challenge
        self.move_revisions = {}
        self.field_items_sent = None
        self.overlay_look_sent = None
        self.burst_look_sent = None
        self.small_addons_sent = None
        self.overlay_fonts_sent = None
        self.addon_characters_sent = None
        self.online_order = None
        self.port = port
        self.last_seen = now
        self.connected_at = time.time()
        self.addon_state = {}
        self._addon_state_seq = 0
        self.key = None
        self.state = {}
        self._highest_update_seq = 0
        self._published_update_seq = 0
        self._pending = {}
        self._update_revision = 0
        self._last_scan_time = 0


class GameBridge(QObject):
    state_received = Signal(dict)       # the active (selected) character's state
    background_state = Signal(dict)     # another online character's state (multibox)
    connection_changed = Signal(bool)
    layout_message = Signal(dict)
    move_message = Signal(dict)         # verified move update, independent of active character
    sessions_changed = Signal()         # roster changed: a box joined/left, the selection or a job changed
    addon_state_changed = Signal()      # a session reported its Nexus-driven addon_commands map
    notice = Signal(str)                # one-line player-facing message
    _field_items_settings = None
    _overlay_look = None
    _burst_look = None
    _small_addons = None
    _parser_board = None
    _parser_board_scaled = None
    _stats_lines = None
    _bag_line = None
    _buff_caster_rows = ()
    _buff_caster_revision = 0
    _buff_caster_setting = None
    _parser_dock = None
    _g13_dock = None
    inventory_find_requested = Signal(object, int, str)
    parser_changed = Signal()
    _active_id = None                   # class default keeps legacy-only test doubles working

    def __init__(self, parent=None, *, listen_port=LISTEN_PORT):
        super().__init__(parent)
        self.connected = False
        self.state = {}
        self.listening = False
        self._legacy_connected_at = None
        self._sessions = {}             # session_id -> _Session (addon 1.7.0+)
        self._multi_challenges = {}     # session_id -> (nonce, issued, port)
        self._multi_retired = set()
        self._active_id = None
        self._full_notice_shown = False
        self.parser_store = ParserStore()
        self._parser_session = None
        self._parser_generation = 1
        self._parser_preference = "auto"
        self._parser_chunks = self._new_parser_chunks()
        self._next_online_order = 0
        self._sock = QUdpSocket(self)
        if self._sock.bind(QHostAddress(QHostAddress.LocalHost), listen_port):
            # A complete scan arrives as a burst while the GUI may be busy.
            # Windows' default UDP buffer drops even ordinary full-bag scans.
            self._sock.setSocketOption(QAbstractSocket.SocketOption.ReceiveBufferSizeSocketOption,
                                       MAX_SCAN_BYTES * 4)
            self.listening = True
            self._sock.readyRead.connect(self._read)
        self._sweep = QTimer(self)
        self._sweep.setInterval(5000)
        self._sweep.timeout.connect(self._expire_stale)
        self._sweep.start()
        self._addon_settings = getattr(parent, "settings", None)
        if self._addon_settings is not None:
            self._apply_buff_casters()
            self._addon_poll = QTimer(self, interval=250)
            self._addon_poll.timeout.connect(self._apply_addon_characters)
            self._addon_poll.start()

    def _read(self) -> None:
        while self._sock.hasPendingDatagrams():
            datagram = self._sock.receiveDatagram()
            if not datagram.senderAddress().isLoopback():
                continue
            self._handle_datagram(bytes(datagram.data()))

    def _handle_datagram(self, data: bytes) -> None:
        if len(data) > MAX_DATAGRAM:
            return
        try:
            self._handle_payload(json.loads(data.decode("utf-8")))
        except (ValueError, UnicodeError, RecursionError):
            return

    # ---- legacy single session (addon < 1.7.0, port 5018) ---------------------------------------

    def _accept_order(self, packet: dict) -> bool:
        """Accept only sessions that answered a fresh, targeted bridge challenge.

        Legacy messages cannot prove freshness and never publish inventory/state.
        Unknown identities do not retire the active session merely by arriving.
        """
        if not _valid_order(packet):
            return False
        session, sequence = packet["session_id"], packet["update_seq"]
        active = getattr(self, "_session_id", None)
        retired = getattr(self, "_retired_sessions", set())
        if session != active:
            if session in retired or len(retired) >= MAX_RETIRED:
                return False
            now = time.monotonic()
            challenges = getattr(self, "_challenges", {})
            self._challenges = challenges
            for key in list(challenges):
                if now - challenges[key][1] > SCAN_TTL:
                    del challenges[key]
            candidate = challenges.get(session)
            if candidate is None:
                if len(challenges) >= MAX_PENDING:
                    return False
                nonce = secrets.token_hex(16)
                challenges[session] = (nonce, now)
                message = f"SCAN|{nonce}|{session}"
                # An older addon always listens on 5018, even while a 1.7.0 box is the one shown.
                self.send(message) if self._active_id is None else self._send_port(message, SEND_PORT)
                return False
            if packet.get("challenge") != candidate[0]:
                return False
            if active is not None:
                retired.add(active)
            self._retired_sessions = retired
            self._session_id = session
            self._session_challenge = candidate[0]
            challenges.clear()
            self._highest_update_seq = 0
            self._published_update_seq = 0
            getattr(self, "_pending", {}).clear()
        if packet.get("challenge") != self._session_challenge:
            return False
        return self._order(self, sequence)

    @staticmethod
    def _order(holder, sequence) -> bool:
        if (sequence < holder._highest_update_seq
                or sequence <= holder._published_update_seq):
            return False
        holder._highest_update_seq = sequence
        return True

    # ---- multibox sessions (addon 1.7.0+) ------------------------------------------------------

    def _accept_multi(self, packet: dict, port: int, *, order=True):
        """The verified session this packet belongs to, or None. Starts a targeted challenge for an
        unknown session; only the answer to that challenge, from the same port, creates a session."""
        if not _valid_order(packet):
            return None
        session_id, sequence = packet["session_id"], packet["update_seq"]
        now = time.monotonic()
        session = self._sessions.get(session_id)
        if session is None:
            if session_id in self._multi_retired:
                return None
            challenges = self._multi_challenges
            for key in list(challenges):
                if now - challenges[key][1] > SCAN_TTL:
                    del challenges[key]
            candidate = challenges.get(session_id)
            if candidate is None:
                if len(challenges) >= MAX_PENDING:
                    return None
                nonce = secrets.token_hex(16)
                challenges[session_id] = (nonce, now, port)
                self._send_port(f"SCAN|{nonce}|{session_id}", port)
                return None
            if packet.get("challenge") != candidate[0] or candidate[2] != port:
                return None
            self._expire_stale()
            replaces = self._find_key(character_key(packet.get("state") or {}))
            if len(self._sessions) >= MAX_SESSIONS and replaces is None:
                if not self._full_notice_shown:
                    self._full_notice_shown = True
                    self.notice.emit(f"Vana'diel Nexus follows up to {MAX_SESSIONS} characters at once.")
                return None
            del challenges[session_id]
            session = _Session(session_id, candidate[0], port, now)
            self._sessions[session_id] = session
        if packet.get("challenge") != session._session_challenge or port != session.port:
            return None
        session.last_seen = now
        if order and not self._order(session, sequence):
            return None
        return session

    def _find_key(self, key, exclude=None):
        if key is None:
            return None
        for session in self._sessions.values():
            if session is not exclude and session.key is not None and self._same_character(session.key, key):
                return session
        return None

    @staticmethod
    def _same_character(a, b) -> bool:
        # An unknown server matches any server for the same name (older state, or info not yet ready).
        return a[0] == b[0] and (a[1] is None or b[1] is None or a[1] == b[1])

    def _retire(self, session, *, reselect=True, forever=False) -> None:
        """Drop a session. Only a newer load of the same character retires the old one `forever`; a goodbye
        (logout keeps the same addon load) or a quiet box (minimized windows stop rendering, so no heartbeat)
        can come back through a fresh challenge."""
        self._sessions.pop(session.session_id, None)
        if forever and len(self._multi_retired) < MAX_RETIRED:
            self._multi_retired.add(session.session_id)
        if self._active_id == session.session_id and not reselect:
            self._active_id = None
        elif self._active_id == session.session_id:
            self._active_id = None
            remaining = sorted(self._sessions.values(), key=lambda s: s.last_seen, reverse=True)
            for candidate in remaining:
                if candidate.state:
                    self._activate(candidate)
                    break
            else:
                if self.connected:
                    self.connected = False
                    self.connection_changed.emit(False)
        if len(self._sessions) < MAX_SESSIONS:
            self._full_notice_shown = False
        if session is self._parser_session and not forever:
            self._select_parser()
        self.sessions_changed.emit()

    def _expire_stale(self) -> None:
        now = time.monotonic()
        for session in list(self._sessions.values()):
            if now - session.last_seen > SESSION_TIMEOUT:
                self._retire(session)

    def _activate(self, session) -> None:
        self._active_id = session.session_id
        self.state = session.state
        if not self.connected:
            self.connected = True
            self.connection_changed.emit(True)
        self.state_received.emit(session.state)

    def _presence(self, packet: dict, port: int) -> None:
        if not _valid_order(packet):
            return
        session = self._sessions.get(packet["session_id"])
        if session is None:
            # A heartbeat from a box the app hasn't met (app started after the game) starts discovery.
            if packet.get("type") == "HEARTBEAT":
                self._accept_multi(packet, port, order=False)
            return
        if packet.get("challenge") != session._session_challenge or port != session.port:
            return
        if packet.get("type") == "GOODBYE":
            self._retire(session)
        else:
            session.last_seen = time.monotonic()
            self._send_addon_characters(session, refresh=True)
            self._send_buff_casters(session, refresh=True)
            self._send_party_extras(session, refresh=True)
            self._send_party_bars(session, refresh=True)
            self._send_info_pills(session, refresh=True)
            if session.state.get("parser_protocol") == 1 or session.state.get("stats_overlays_protocol") == 1:
                self._send_small_addons(session, refresh=True)

    # ---- shared --------------------------------------------------------------------------------

    def _handle_payload(self, payload: dict) -> None:
        if not isinstance(payload, dict):
            return
        port = _listen_port(payload)
        kind = payload.get("type")
        if port is not None:
            self._handle_multi(payload, port, kind)
        elif kind == "SNAPSHOT_CHUNK":
            self._chunk(payload, self, self._accept_order)
        elif kind == "STATE_UPDATE":
            state = payload.get("state")
            if isinstance(state, dict) and self._accept_order(payload):
                if self._publish(state, self) and payload.get("session_id") is not None:
                    self._published_update_seq = payload["update_seq"]
        elif kind in LAYOUT_MESSAGES:
            # Only the verified game session may ask for or change the layout.
            if getattr(self, "_session_id", None) is not None and self._accept_order(payload):
                self.layout_message.emit(payload)

    def _handle_multi(self, payload: dict, port: int, kind) -> None:
        if kind in PRESENCE_MESSAGES:
            self._presence(payload, port)
        elif kind == "INVENTORY_FIND":
            session = self._sessions.get(payload.get("session_id")) if _valid_order(payload) else None
            request_id, query = payload.get("request_id"), payload.get("query")
            if (session is not None and session.state.get("small_addons_protocol") in (1, 2, 3, 4, 5)
                    and type(request_id) is int and 0 < request_id <= 2**31
                    and isinstance(query, str) and 0 < len(query.strip()) <= 100
                    and self._accept_multi(payload, port) is session):
                self.inventory_find_requested.emit(session, request_id, query.strip())
        elif kind in MOVE_MESSAGES:
            self._handle_move_update(payload, port)
        elif kind == "ADDON_STATE":
            self._handle_addon_state(payload, port)
        elif kind == "PARSER_CHUNK":
            self._handle_parser_chunk(payload, port)
        elif kind == "SNAPSHOT_CHUNK":
            if not _valid_order(payload):
                return
            session = self._sessions.get(payload["session_id"])
            if session is None:
                # The answer to a challenge is usually a full scan, so a chunk carrying the right
                # nonce from the challenged port creates the session (as on the legacy path).
                session = self._accept_multi(payload, port)
                if session is None:
                    return
            self._chunk(payload, session, lambda p: self._accept_multi(p, port) is session)
        elif kind == "STATE_UPDATE":
            state = payload.get("state")
            if not isinstance(state, dict):
                return
            session = self._accept_multi(payload, port)
            if session is not None and self._publish(state, session):
                session._published_update_seq = payload["update_seq"]
        elif kind in LAYOUT_MESSAGES:
            session = self._accept_multi(payload, port)
            # Layout belongs to the character the player is looking at.
            if session is not None and session.session_id == self._active_id:
                self.layout_message.emit(payload)

    def _handle_move_update(self, payload: dict, port: int) -> None:
        session_id = payload.get("session_id")
        if not isinstance(session_id, str):
            return
        session = self._sessions.get(session_id)
        if (session is None or session.port != port
                or payload.get("challenge") != session._session_challenge):
            return
        state = session.state
        job, revision = payload.get("job_id"), payload.get("revision")
        if (type(state.get("move_protocol")) is not int or state["move_protocol"] != 1 or not session.key or session.key[1] is None
                or payload.get("character") != state.get("player_name")
                or type(payload.get("server")) is not int or payload["server"] != session.key[1]
                or not isinstance(job, str) or not 1 <= len(job) <= 16
                or type(revision) is not int or not 1 <= revision <= 32):
            return
        terminal = payload['type'] == 'MOVE_RESULT'
        last_revision, finished = session.move_revisions.get(job, (0, False))
        if revision < last_revision or (finished and not terminal):
            return
        if job not in session.move_revisions and len(session.move_revisions) >= 64:
            del session.move_revisions[next(iter(session.move_revisions))]
        session.move_revisions[job] = (revision, terminal)
        # Move datagrams never advance inventory ordering. Equal results can answer a status query.
        self.move_message.emit(payload)

    def _handle_addon_state(self, payload: dict, port: int) -> None:
        if not _valid_order(payload):
            return
        session = self._sessions.get(payload["session_id"])
        if (session is None or session.port != port
                or payload.get("challenge") != session._session_challenge):
            return
        seq = payload["update_seq"]
        if seq <= session._addon_state_seq:
            return
        addons = payload.get("addons")
        if not isinstance(addons, dict) or len(addons) > 256:
            return
        cleaned = {}
        for name, value in addons.items():
            if (not isinstance(name, str) or type(value) is not bool
                    or not re.fullmatch(r"[a-z0-9_][a-z0-9_.-]*", name)):
                return
            cleaned[name] = value
        session._addon_state_seq = seq
        session.last_seen = time.monotonic()
        now = time.time()
        prev = session.addon_state
        updated = {}
        for name, on in cleaned.items():
            old = prev.get(name)
            updated[name] = old if (old is not None and old[0] == on) else (on, now)
        session.addon_state = updated
        self.addon_state_changed.emit()

    def _chunk(self, packet: dict, holder, accept, on_complete=None) -> None:
        now = time.monotonic()
        pending = getattr(holder, "_pending", {})
        holder._pending = pending
        for key in list(pending):
            if now - pending[key]["started"] > SCAN_TTL:
                del pending[key]
        scan, stamp = packet.get("scan_id"), packet.get("scan_time")
        index, total, data = packet.get("index"), packet.get("total"), packet.get("data")
        if (not isinstance(scan, str) or not 1 <= len(scan) <= 96
                or type(stamp) not in (int, float) or not 0 < stamp < float('inf')
                or type(index) is not int or type(total) is not int
                or not 1 <= total <= MAX_CHUNKS or not 0 <= index < total
                or not isinstance(data, str) or len(data) > 20000):
            return
        if (packet.get("session_id") is None
                and stamp <= getattr(holder, "_last_scan_time", 0)):
            return
        try:
            fragment = bytes.fromhex(data)
        except ValueError:
            return
        if not accept(packet):
            return
        scan = (packet.get("session_id"), packet.get("update_seq"), scan)
        if scan not in pending:
            if len(pending) >= MAX_PENDING:
                del pending[min(pending, key=lambda k: pending[k]["started"])]
            pending[scan] = dict(started=now, stamp=stamp, total=total, parts={}, size=0,
                                 revision=getattr(holder, "_update_revision", 0))
        entry = pending[scan]
        if entry["stamp"] != stamp or entry["total"] != total:
            del pending[scan]
            return
        previous = entry["parts"].get(index)
        if previous is not None:
            if previous != fragment:
                del pending[scan]
            return
        entry["parts"][index] = fragment
        entry["size"] += len(fragment)
        if entry["size"] > MAX_SCAN_BYTES:
            del pending[scan]
            return
        if len(entry["parts"]) != total:
            return
        del pending[scan]
        try:
            message = json.loads(b''.join(entry["parts"][i] for i in range(total)).decode('utf-8'))
        except (ValueError, UnicodeError, RecursionError):
            return
        if not isinstance(message, dict) or (message.get("session_id"), message.get("update_seq")) != scan[:2]:
            return
        if on_complete is not None:
            if accept(message):
                on_complete(message)
            return
        if message.get("type") != "STATE_UPDATE":
            return
        state = message.get("state")
        if not isinstance(state, dict) or state.get("snapshot_complete") is not True:
            return
        if not accept(message):
            return
        if entry["revision"] != getattr(holder, "_update_revision", 0):
            return
        if self._publish(state, holder):
            if message.get("session_id") is not None:
                holder._published_update_seq = message["update_seq"]
            else:
                holder._last_scan_time = stamp

    def _publish(self, incoming: dict, holder=None) -> bool:
        holder = self if holder is None else holder
        state = dict(incoming)
        name = state.get("player_name")
        if not isinstance(name, str) or not name.strip():
            return False
        complete = state.get("snapshot_complete") is True
        # Older addons have no marker: only nonempty inventories prove a scan.
        if "snapshot_complete" not in state:
            complete = bool(state.get("inventory"))
        if complete and (not isinstance(state.get("inventory"), list)
                         or any(not isinstance(row, dict) or not isinstance(row.get("name"), str)
                                or type(row.get("count")) is not int or row["count"] <= 0
                                or (row.get("character") is not None and (
                                    not isinstance(row["character"], str)
                                    or row["character"].casefold() != name.casefold()))
                                for row in state["inventory"])):
            return False
        state["snapshot_complete"] = complete
        previous = holder.state
        if not complete:
            for key in ("inventory", "equipped", "materials"):
                state.pop(key, None)
                if previous.get("player_name", "").casefold() == name.casefold() and key in previous:
                    state[key] = previous[key]
        holder._update_revision = getattr(holder, "_update_revision", 0) + 1
        holder.state = state
        if holder is self:
            if not self.connected:
                self.connected = True
                self._legacy_connected_at = time.time()
                self.connection_changed.emit(True)
            self.state_received.emit(state)
            return True
        return self._publish_session(holder, state, previous)

    def _publish_session(self, session, state, previous) -> bool:
        key = character_key(state)
        other = self._find_key(key, exclude=session)
        if other is not None:
            # The same character on a new addon load (relog, reload): the newer session wins.
            was_active = other.session_id == self._active_id
            self._retire(other, reselect=False, forever=True)
            if was_active:
                self._active_id = session.session_id
        roster_changed = (session.key != key
                          or (previous.get("main_job"), previous.get("sub_job"))
                          != (state.get("main_job"), state.get("sub_job")))
        session.key = key
        if session.online_order is None:
            self._next_online_order += 1
            session.online_order = self._next_online_order
        self._select_parser()
        self._send_addon_characters(session)
        self._send_field_items_settings(session)
        self._send_overlay_look(session)
        self._send_burst_look(session)
        self._send_small_addons(session)
        self._send_buff_casters(session)
        self._send_overlay_fonts(session)
        self._send_party_extras(session)
        self._send_party_bars(session)
        self._send_info_pills(session)
        if self._active_id is None or self._active_id not in self._sessions:
            self._active_id = session.session_id
            roster_changed = True
        if session.session_id == self._active_id:
            self._activate(session)
        else:
            self.background_state.emit(state)
        if roster_changed:
            self.sessions_changed.emit()
        return True

    # ---- roster --------------------------------------------------------------------------------

    def sessions(self) -> list:
        """Online multibox characters in join order: dicts with session_id, character, server,
        main_job, sub_job, active. Empty for an addon older than 1.7.0."""
        rows = []
        for session in self._sessions.values():
            state = session.state
            if not state.get("player_name"):
                continue
            rows.append(dict(session_id=session.session_id, character=state["player_name"],
                             server=session.key[1] if session.key else None,
                             main_job=state.get("main_job") or "", sub_job=state.get("sub_job") or "",
                             active=session.session_id == self._active_id))
        return rows

    def running_addons(self) -> list[tuple[str, str]]:
        """(character, addon version) for each online character; "" from an addon older than 1.24.11."""
        states = [session.state for session in self._sessions.values()]
        return [(state["player_name"], str(state.get("addon_version") or "")) for state in states
                if state.get("player_name")]

    def addon_session_info(self) -> list[dict]:
        """Online sessions with wall-clock connected_at and per-session Nexus-driven addon_state."""
        rows = []
        for session in self._sessions.values():
            state = session.state
            if not state.get("player_name"):
                continue
            rows.append({
                "session_id": session.session_id,
                "character": state["player_name"],
                "server": session.key[1] if session.key else None,
                "connected_at": session.connected_at,
                "addon_state": dict(session.addon_state),
                "active": session.session_id == self._active_id,
            })
        if not rows and self.connected and self.state.get("player_name"):
            rows.append({
                "session_id": None,
                "character": self.state["player_name"],
                "server": self.state.get("server"),
                "connected_at": self._legacy_connected_at,
                "addon_state": {},
                "active": True,
            })
        return rows

    def set_active(self, session_id: str) -> bool:
        """Switch the character the app is showing (and that commands go to)."""
        session = self._sessions.get(session_id)
        if session is None or not session.state:
            return False
        if session_id != self._active_id:
            self._send_addon_characters(session, refresh=True)
            self._activate(session)
            self.sessions_changed.emit()
        return True

    def find_session(self, character: str, server=None):
        if not isinstance(character, str) or not character.strip():
            return None
        key = (character.strip().casefold(), server if type(server) is int and server >= 1 else None)
        return self._find_key(key)

    # ---- sending -------------------------------------------------------------------------------

    def _send_port(self, message: str, port: int) -> None:
        self._sock.writeDatagram(message.encode("utf-8"), QHostAddress(QHostAddress.LocalHost), port)

    def send(self, message: str) -> None:
        """Send to the character the app is showing (its own port), or to 5018 for an older addon."""
        session = self._sessions.get(self._active_id) if self._active_id else None
        self._send_port(message, session.port if session is not None else SEND_PORT)

    def send_to(self, character: str, server, message: str) -> bool:
        """Send to one online character's own addon. Never relayed through another character (§13)."""
        session = self.find_session(character, server)
        if session is None:
            return False
        self._send_port(message, session.port)
        return True

    def request_scan(self) -> None:
        active = self._sessions.get(self._active_id) if self._active_id else None
        if active is not None:
            self._send_port(f"SCAN|{active._session_challenge}|{active.session_id}", active.port)
            return
        session = getattr(self, "_session_id", None)
        if session:
            self.send(f"SCAN|{self._session_challenge}|{session}")
        else:
            self.send("SCAN")


    @property
    def active_move_session(self):
        session = self._sessions.get(self._active_id)
        if (self.connected and session is not None and session.key and session.key[1] is not None
                and session.state.get("move_protocol") == 1
                and type(session.state.get("move_zone")) is int):
            return session.session_id
        return None

    def request_move_scan(self, session_id, token) -> None:
        session = self._sessions.get(session_id)
        if session is not None:
            self._send_port(f"SCAN|{session._session_challenge}|{session_id}|{token}", session.port)

    def send_inventory_move(self, session_id, action, job_id, *fields) -> None:
        session = self._sessions.get(session_id)
        if session is None or not session.key or session.key[1] is None:
            return
        parts = (action, session_id, session._session_challenge, job_id,
                 session.state["player_name"], session.key[1], *fields)
        self._send_port("|".join(map(str, parts)), session.port)

    def configure_field_items(self, enabled: bool, put_back: bool) -> None:
        self._field_items_settings = (int(enabled), int(put_back))
        for session in self._sessions.values():
            self._send_field_items_settings(session)

    def _send_field_items_settings(self, session) -> None:
        values = self._field_items_settings
        if (values is None or session.state.get("field_items_protocol") != 1
                or session.field_items_sent == values):
            return
        enabled, put_back = values
        self._send_port(f"FIELD_ITEMS|{session.session_id}|{session._session_challenge}|{enabled}|{put_back}",
                        session.port)
        session.field_items_sent = values

    def configure_overlay_look(self, values: str) -> None:
        self._overlay_look = values
        for session in self._sessions.values():
            self._send_overlay_look(session)

    def _send_overlay_look(self, session) -> None:
        values = self._overlay_look
        version = session.state.get("overlay_protocol")
        if values is None or version not in (1, 2, 3, 4, 5, 6):
            return
        parts = values.split("|")[:{1: 7, 2: 9, 3: 11, 4: 12, 5: 15, 6: 16}[version]]
        if version < 5 and len(parts) > 3 and parts[3] in ("crystal", "brass", "runestone"):
            parts[3] = "global"
        values = "|".join(parts)
        if session.overlay_look_sent == values:
            return
        self._send_port(f"OVERLAY_LOOK|{session.session_id}|{session._session_challenge}|{values}", session.port)
        session.overlay_look_sent = values

    def configure_burst_look(self, values: str) -> None:
        self._burst_look = values
        for session in self._sessions.values():
            self._send_burst_look(session)

    def _send_burst_look(self, session) -> None:
        values = self._burst_look
        protocol = session.state.get("burst_look_protocol")
        if values is None or protocol not in (1, 2):
            return
        parts = values.split("|")
        if protocol == 1 and len(parts) == 5:
            look, motion, burst, go, _size = parts
            # The old addon has one switch for both cues. Honor either explicit off setting.
            sounds = "1" if burst == go == "1" else "0"
            values = f"{look}|{motion}|{sounds}"
        if session.burst_look_sent == values:
            return
        self._send_port(f"BURST_LOOK|{session.session_id}|{session._session_challenge}|{values}", session.port)
        session.burst_look_sent = values

    def configure_overlay_fonts(self, values: str) -> None:
        """values: target|skillchain|info|player|party[|parser] font names (F22 + parser)."""
        self._overlay_fonts = values
        for session in self._sessions.values():
            self._send_overlay_fonts(session)

    def _send_overlay_fonts(self, session) -> None:
        values = getattr(self, "_overlay_fonts", None)
        protocol = session.state.get("overlay_fonts_protocol")
        if values is None or protocol not in (1, 2):
            return
        wire = "|".join(values.split("|")[:{1: 5, 2: 6}[protocol]])
        if getattr(session, "overlay_fonts_sent", None) == wire:
            return
        self._send_port(f"OVERLAY_FONTS|{session.session_id}|{session._session_challenge}|{wire}", session.port)
        session.overlay_fonts_sent = wire

    def configure_small_addons(self, values: str) -> None:
        self._small_addons = values
        settings = self._addon_settings if self._addon_settings is not None else {}
        self._apply_buff_casters()
        themes = overlay_look.themes()
        self._parser_board = small_addons.parser_board_values(settings, themes)
        self._parser_board_scaled = small_addons.parser_board_values(settings, themes, with_scale=True)
        self._stats_lines = stats_overlay.wire_lines(settings, themes)
        self._bag_line = bag_overlay.wire_line(settings, themes)
        self._loot_line = loot_popups.wire_line(settings, themes)
        self._menus_line = overlay_look.menus_wire_line(settings)
        self._parser_dock = small_addons.dock_values(settings, "parser")
        self._g13_dock = small_addons.dock_values(settings, "g13")
        self._parser_preference = small_addons.parser_collector(settings.get("parser_collector"))
        self._select_parser()
        for session in self._sessions.values():
            self._send_small_addons(session)
            self._send_party_extras(session)
            self._send_party_bars(session)
            self._send_info_pills(session)

    def _send_info_pills(self, session, *, refresh=False) -> None:
        if session.state.get("info_pills_protocol") != 1:
            return
        settings = getattr(self, "_addon_settings", None)
        if settings is None:
            return
        values = small_addons.info_pills_values(settings)
        if not refresh and getattr(session, "info_pills_sent", None) == values:
            return
        self._send_port(f"INFO_PILLS|{session.session_id}|{session._session_challenge}|{values}", session.port)
        session.info_pills_sent = values

    def _send_party_bars(self, session, *, refresh=False) -> None:
        if session.state.get("party_bars_protocol") != 1:
            return
        settings = getattr(self, "_addon_settings", None)
        if settings is None:
            return
        design = small_addons.party_bars_settings(settings)
        values = "|".join((design["layout"], design["style"],
                           *(str(int(design[key])) for key in ("snap", "casting", "chat2")),
                           design["tp_symbol"]))
        if not refresh and getattr(session, "party_bars_sent", None) == values:
            return
        self._send_port(f"PARTY_BARS|{session.session_id}|{session._session_challenge}|{values}", session.port)
        session.party_bars_sent = values

    def _send_party_extras(self, session, *, refresh=False) -> None:
        if session.state.get("party_extras_protocol") != 1:
            return
        settings = getattr(self, "_addon_settings", None)
        values = party_extras.wire_values(
            settings if settings is not None else {},
            with_headpieces=session.state.get("party_headpieces_protocol") == 1,
        )
        if not refresh and getattr(session, "party_extras_sent", None) == values:
            return
        self._send_port(f"PARTY_EXTRAS|{session.session_id}|{session._session_challenge}|{values}", session.port)
        session.party_extras_sent = values

    def _send_small_addons(self, session, *, refresh=False) -> None:
        values = self._small_addons
        protocol = session.state.get("small_addons_protocol")
        if values is None or protocol not in (1, 2, 3, 4, 5):
            return
        if session.state.get("stats_overlays_protocol") == 1:
            self._send_stats_overlays(session, refresh=refresh)
        parts = values.split("|")
        with_font = protocol == 5 and session.state.get("g13_overlay_font") is True
        with_recasts = protocol == 5 and session.state.get("g13_overlay_recasts") is True
        with_debuff_timers = protocol == 5 and session.state.get("enemy_bar_debuff_timers") is True
        with_g13_polish = protocol == 5 and session.state.get("g13_overlay_polish") is True
        with_panel = protocol == 5 and session.state.get("status_panel_protocol") == 1
        if not with_panel:
            parts = [part for part in parts if not part.startswith(("panel,", "panelfont,"))]
        if not with_g13_polish:
            parts = [part for part in parts if not part.startswith(("g13box,", "g13marker,"))]
        if not with_debuff_timers:
            parts = [part for part in parts if not part.startswith("debufftimers,")]
        if not with_font:
            parts = [part for part in parts if not part.startswith("g13font,")]
        if not with_recasts:
            parts = [part for part in parts if not part.startswith("g13recasts,")]
        parts = parts[:protocol + 8 + int(with_font) + int(with_recasts) + int(with_debuff_timers)
                      + 2 * int(with_g13_polish) + 2 * int(with_panel)]
        size_protocol = session.state.get("overlay_sizes_protocol")
        if size_protocol != 2:
            for i, part in enumerate(parts):
                prefix = part.partition(",")[0]
                if prefix in ("panel", "g13"):
                    fields = part.split(",")
                    scale = 3 if prefix == "panel" else 5
                    fields[scale] = small_addons.legacy_overlay_scale(fields[scale])
                    parts[i] = ",".join(fields)
        with_dock = protocol == 5 and session.state.get("overlay_dock_protocol") == 1
        values = "|".join(parts)
        if session.state.get("parser_protocol") == 1:
            collector = session.key[0] if session is self._parser_session else "-"
            values += f"|parser,{collector},{self._parser_generation}"
            if collector != "-" and session.state.get("parser_board_protocol") == 1 and self._parser_board is not None:
                scaled_board = size_protocol == 2 or session.state.get("stats_overlays_protocol") == 1
                board = self._parser_board_scaled if scaled_board else None
                if board and size_protocol != 2:
                    base, _, scale = board.rpartition(",")
                    board = base + "," + small_addons.legacy_overlay_scale(scale)
                values += f"|{board or self._parser_board}"
                if with_dock and self._parser_dock:
                    values += f"|{self._parser_dock}"
        if with_dock:
            values += f"|{self._g13_dock or 'g13dock,0'}"
        if protocol == 5 and size_protocol in (1, 2):
            settings = getattr(self, "_addon_settings", None)
            values += "|" + small_addons.overlay_sizes_values(settings if settings is not None else {},
                                                            protocol=size_protocol)
        if not refresh and getattr(session, "small_addons_sent", None) == values:
            return
        self._send_port(f"SMALL_ADDONS|{session.session_id}|{session._session_challenge}|{values}", session.port)
        session.small_addons_sent = values

    def _send_stats_overlays(self, session, *, refresh=False):
        if session.state.get("stats_overlays_protocol") != 1 or self._stats_lines is None:
            return
        job = str(session.state.get("main_job", "")).upper()
        stats = self._stats_lines.get(job, self._stats_lines["*"]).split(",")
        bags = self._bag_line.split(",")
        if session.state.get("overlay_sizes_protocol") != 2:
            stats[9] = small_addons.legacy_overlay_scale(stats[9])
            bags[9] = small_addons.legacy_overlay_scale(bags[9])
        if self._addon_settings is not None:
            stats[2] = str(int(addon_characters.enabled(
                self._addon_settings, "stats_overlay", session.key[0], stats[2] == "1")))
            bags[1] = str(int(addon_characters.enabled(
                self._addon_settings, "bag_overlay", session.key[0], bags[1] == "1")))
        lines = (",".join(stats), ",".join(bags))
        if session.state.get("loot_popups_protocol") == 1:
            loot = self._loot_line.split(",")
            if self._addon_settings is not None:
                loot[1] = str(int(addon_characters.enabled(
                    self._addon_settings, "loot_popups", session.key[0], loot[1] == "1")))
            lines += (",".join(loot),)
        if session.state.get("overlay_menus_protocol") == 1:
            lines += (self._menus_line,)
        if not refresh and getattr(session, "stats_overlays_sent", None) == lines:
            return
        # Keep each line in its own datagram so the legacy SMALL_ADDONS limit still applies.
        for line in lines:
            self._send_port(f"STAT_OVERLAYS|{session.session_id}|{session._session_challenge}|{line}", session.port)
        session.stats_overlays_sent = lines

    @staticmethod
    def _new_parser_chunks():
        return SimpleNamespace(_highest_update_seq=0, _published_update_seq=0, _pending={})

    @property
    def parser_character(self):
        session = self._parser_session
        return session.state["player_name"] if session is not None else None

    def _select_parser(self):
        preference = self._parser_preference
        selected = min((session for session in self._sessions.values()
                        if session.online_order is not None
                        and (preference == "auto" or session.key[0] == preference)),
                       key=lambda session: session.online_order, default=None)
        if selected is not None and selected.state.get("parser_protocol") != 1:
            selected = None
        if selected is self._parser_session:
            return
        self._parser_session = selected
        self._parser_generation += 1
        self._parser_chunks = self._new_parser_chunks()
        self.parser_store.clear()
        for session in self._sessions.values():
            if session is not selected:
                self._send_small_addons(session)
        if selected is not None:
            self._send_small_addons(selected)
        self.parser_changed.emit()

    def _handle_parser_chunk(self, payload, port):
        session = self._parser_session
        if session is None or port != session.port:
            return
        holder = self._parser_chunks

        def accept(packet):
            return (_valid_order(packet) and packet["session_id"] == session.session_id
                    and packet.get("challenge") == session._session_challenge
                    and self._order(holder, packet["update_seq"]))

        def publish(message):
            if (message.get("type") == "PARSER_SNAPSHOT"
                    and message.get("generation") == self._parser_generation
                    and self.parser_store.update(message.get("snapshot"))):
                holder._published_update_seq = message["update_seq"]
                self.parser_changed.emit()

        self._chunk(payload, holder, accept, publish)

    def parser_command(self, action, channel=None):
        """Send one explicit command to the collector, independent of the viewed box."""
        session = self._parser_session
        if session is None:
            return False
        if action == "report" and channel in ("p", "l", "l2"):
            command = f"report|{channel}"
        elif action in ("start", "pause", "reset") and channel is None:
            command = action
        else:
            return False
        self._send_port(f"PARSER_COMMAND|{session.session_id}|{session._session_challenge}|"
                        f"{self._parser_generation}|{command}", session.port)
        return True

    def _apply_addon_characters(self) -> None:
        self._apply_buff_casters()
        for session in self._sessions.values():
            self._send_addon_characters(session)

    def _apply_buff_casters(self):
        if self._addon_settings is None:
            return
        setting = self._addon_settings.get("buff_casters")
        if setting is self._buff_caster_setting:
            return
        self._buff_caster_setting = setting
        rows = buff_casters.wire_rows(self._addon_settings)
        if rows == self._buff_caster_rows:
            return
        self._buff_caster_rows = rows
        self._buff_caster_revision += 1
        for session in self._sessions.values():
            self._send_buff_casters(session)

    def _send_buff_casters(self, session, *, refresh=False):
        if session.state.get("buff_casters_protocol") != 1:
            return
        previous = getattr(session, "buff_casters_sent", None)
        rows = self._buff_caster_rows
        revision = self._buff_caster_revision
        if not rows and previous is None:
            return
        if previous != revision:
            session.buff_casters_clear_retries = 3
        elif not refresh:
            return
        elif not rows:
            if not session.buff_casters_clear_retries:
                return
            session.buff_casters_clear_retries -= 1
        header = f"BUFF_CASTERS|{session.session_id}|{session._session_challenge}|{revision}"
        budget = 1300 - len(header.encode("utf-8")) - len("|65535|65535|")
        fragments = buff_casters.wire_parts(rows, budget) or ("-",)
        if len(fragments) > 65535:
            return
        for index, fragment in enumerate(fragments, 1):
            self._send_port(f"{header}|{index}|{len(fragments)}|{fragment}", session.port)
        session.buff_casters_sent = revision

    def _send_addon_characters(self, session, *, refresh=False) -> None:
        if self._addon_settings is None or session.state.get("addon_characters_protocol") != 1:
            return
        character = session.key[0]
        choices = addon_characters.session_choices(self._addon_settings, character)
        if session.state.get("status_panel_protocol") != 1:
            choices.pop("status_panel", None)
        fields = [f"{name},{int(on)}" for name, on in sorted(choices.items())
                  if re.fullmatch(r"[a-z0-9_][a-z0-9_.-]*", name) and name != "vanadielnexus"]
        values = (character, *fields)
        if values == session.addon_characters_sent and (not refresh or not fields):
            return
        if fields or session.addon_characters_sent:
            header = ("ADDON_CHARACTERS", session.session_id, session._session_challenge)
            self._send_port("|".join((*header, *values)), session.port)
        session.addon_characters_sent = values

    def inventory_find_reply(self, session, request_id, lines) -> None:
        most = 21 if session.state.get("find_max_lines") == 21 else 9   # older addons take 9 lines
        parts = [line[:180].encode("utf-8", "replace").hex() for line in lines[:most]]
        header = f"INVENTORY_FIND_RESULT|{session.session_id}|{session._session_challenge}|{request_id}|"
        self._send_port(header + "|".join(parts), session.port)

    def addon(self, action: str, name: str) -> None:
        """action: load | unload | reload"""
        self.send(f"ADDON|{action}|{name}")

    def show_layout(self, frames: list) -> None:
        """frames: [(id, x, y, w, h, label)] in UI pixels; the addon draws them as draggable boxes."""
        self.send("LAYOUT_BEGIN")
        for oid, x, y, w, h, text in frames:
            clean = lambda s: str(s).replace("|", "/")
            self.send(f"LAYOUT_ITEM|{clean(oid)}|{int(x)}|{int(y)}|{int(w)}|{int(h)}|{clean(text)}")
        self.send("LAYOUT_SHOW")

    def plugin(self, action: str, name: str) -> None:
        """action: load | unload"""
        self.send(f"CMD|{action} {name}")
