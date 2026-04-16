from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import threading
import uuid
from typing import Optional

from engine import (
    BLACK,
    RED,
    GameState,
    Move,
    clone_state,
    create_game,
    legal_moves_for_piece,
    play_move_for_side,
    play_player_turn,
    state_to_dict,
)

AI_DEPTH = 2
USERNAME_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{2,20}$")


@dataclass
class SessionData:
    username: Optional[str] = None
    solo_state: Optional[GameState] = None
    solo_history: list[GameState] = field(default_factory=list)


@dataclass
class MultiplayerGame:
    game_id: str
    red_player: str
    black_player: str
    state: GameState = field(default_factory=create_game)
    history: list[GameState] = field(default_factory=list)
    undo_request: Optional[str] = None
    dismissed_by: set[str] = field(default_factory=set)

    def player_side(self, username: str) -> str:
        if username == self.red_player:
            return RED
        if username == self.black_player:
            return BLACK
        raise ValueError("用户不在当前对局中。")

    def opponent_of(self, username: str) -> str:
        if username == self.red_player:
            return self.black_player
        if username == self.black_player:
            return self.red_player
        raise ValueError("用户不在当前对局中。")

    def includes(self, username: str, *, include_dismissed: bool = False) -> bool:
        if username not in {self.red_player, self.black_player}:
            return False
        if include_dismissed:
            return True
        return username not in self.dismissed_by


class UserStore:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.path = data_dir / "users.json"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.users = self._load()

    def _load(self) -> dict[str, dict[str, str]]:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def _save(self) -> None:
        self.path.write_text(
            json.dumps(self.users, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _normalize_username(self, username: str) -> str:
        normalized = username.strip()
        if not USERNAME_RE.fullmatch(normalized):
            raise ValueError("账号需为 2-20 位，可使用中文、字母、数字、下划线或中划线。")
        return normalized

    def _validate_password(self, password: str) -> str:
        if len(password) < 4 or len(password) > 64:
            raise ValueError("密码长度需在 4 到 64 位之间。")
        return password

    def _hash_password(self, password: str, salt: str) -> str:
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            120_000,
        )
        return digest.hex()

    def register(self, username: str, password: str) -> str:
        normalized = self._normalize_username(username)
        secret = self._validate_password(password)
        if normalized in self.users:
            raise ValueError("账号已存在，请直接登录。")

        salt = secrets.token_hex(16)
        self.users[normalized] = {
            "salt": salt,
            "password_hash": self._hash_password(secret, salt),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save()
        return normalized

    def authenticate(self, username: str, password: str) -> str:
        normalized = self._normalize_username(username)
        secret = self._validate_password(password)
        record = self.users.get(normalized)
        if record is None:
            raise ValueError("账号不存在，请先注册。")

        expected = self._hash_password(secret, record["salt"])
        if not hmac.compare_digest(expected, record["password_hash"]):
            raise ValueError("账号或密码不正确。")
        return normalized


class XiangqiService:
    def __init__(self, data_dir: Path):
        self.lock = threading.RLock()
        self.users = UserStore(data_dir)
        self.games: dict[str, MultiplayerGame] = {}
        self.waiting_queue: list[str] = []

    def register(self, session: SessionData, username: str, password: str) -> dict[str, object]:
        with self.lock:
            account = self.users.register(username, password)
            self._switch_account(session, account)
            return self._build_app_state(session)

    def login(self, session: SessionData, username: str, password: str) -> dict[str, object]:
        with self.lock:
            account = self.users.authenticate(username, password)
            self._switch_account(session, account)
            return self._build_app_state(session)

    def logout(self, session: SessionData) -> dict[str, object]:
        with self.lock:
            if session.username is not None:
                self._remove_from_queue(session.username)
            session.username = None
            session.solo_state = None
            session.solo_history.clear()
            return self._build_app_state(session)

    def start_solo_game(self, session: SessionData) -> dict[str, object]:
        with self.lock:
            username = self._require_auth(session)
            self._remove_from_queue(username)
            self._ensure_player_game_not_blocking(username, auto_close_finished=True)

            session.solo_state = create_game()
            session.solo_history.clear()
            return self._build_app_state(session)

    def join_matchmaking(self, session: SessionData) -> dict[str, object]:
        with self.lock:
            username = self._require_auth(session)
            self._ensure_player_game_not_blocking(username, auto_close_finished=True)
            session.solo_state = None
            session.solo_history.clear()

            if username in self.waiting_queue:
                return self._build_app_state(session)

            candidate = self._pop_match_candidate(username)
            if candidate is None:
                self.waiting_queue.append(username)
                return self._build_app_state(session)

            game_id = uuid.uuid4().hex
            self.games[game_id] = MultiplayerGame(
                game_id=game_id,
                red_player=candidate,
                black_player=username,
            )
            return self._build_app_state(session)

    def cancel_matchmaking(self, session: SessionData) -> dict[str, object]:
        with self.lock:
            username = self._require_auth(session)
            self._remove_from_queue(username)
            return self._build_app_state(session)

    def leave_finished_game(self, session: SessionData) -> dict[str, object]:
        with self.lock:
            username = self._require_auth(session)
            game = self._find_game_for_user(username, include_dismissed=True)
            if game is None or not game.state.game_over:
                raise ValueError("当前没有可返回大厅的已结束对局。")
            self._dismiss_finished_game(game, username)
            return self._build_app_state(session)

    def get_app_state(self, session: SessionData) -> dict[str, object]:
        with self.lock:
            return self._build_app_state(session)

    def get_legal_moves(self, session: SessionData, row: int, col: int) -> list[list[int]]:
        with self.lock:
            state, side, mode, game = self._current_play_context(session)
            if state.game_over or state.turn != side:
                return []
            if mode == "multiplayer" and game is not None and game.undo_request is not None:
                return []
            return [[move.to_row, move.to_col] for move in legal_moves_for_piece(state, row, col, side)]

    def make_move(self, session: SessionData, move: Move) -> dict[str, object]:
        with self.lock:
            _, _, mode, game = self._current_play_context(session)
            if mode == "solo":
                assert session.solo_state is not None
                snapshot = clone_state(session.solo_state)
                session.solo_history.append(snapshot)
                try:
                    play_player_turn(session.solo_state, move, depth=AI_DEPTH)
                except ValueError:
                    session.solo_history.pop()
                    raise
                return self._build_app_state(session)

            username = self._require_auth(session)
            assert game is not None
            if game.undo_request is not None:
                raise ValueError("请先处理当前悔棋请求。")

            side = game.player_side(username)
            snapshot = clone_state(game.state)
            game.history.append(snapshot)
            try:
                play_move_for_side(game.state, move, side)
            except ValueError:
                game.history.pop()
                raise
            game.undo_request = None
            return self._build_app_state(session)

    def request_undo(self, session: SessionData) -> dict[str, object]:
        with self.lock:
            _, _, mode, game = self._current_play_context(session)
            if mode == "solo":
                if not session.solo_history:
                    raise ValueError("当前没有可悔的棋。")
                session.solo_state = clone_state(session.solo_history.pop())
                return self._build_app_state(session)

            username = self._require_auth(session)
            assert game is not None
            if game.state.game_over:
                raise ValueError("对局已结束，无法发起悔棋。")
            if not game.history:
                raise ValueError("当前没有可悔的棋。")
            if game.undo_request is not None:
                raise ValueError("已有待处理的悔棋请求。")

            game.undo_request = username
            return self._build_app_state(session)

    def respond_undo(self, session: SessionData, accept: bool) -> dict[str, object]:
        with self.lock:
            username = self._require_auth(session)
            game = self._require_multiplayer_game(username)
            if game.undo_request is None:
                raise ValueError("当前没有待处理的悔棋请求。")
            if game.undo_request == username:
                raise ValueError("请等待对手回应你的悔棋请求。")

            if accept:
                if not game.history:
                    raise ValueError("当前没有可悔的棋。")
                game.state = clone_state(game.history.pop())

            game.undo_request = None
            return self._build_app_state(session)

    def _build_app_state(self, session: SessionData) -> dict[str, object]:
        if session.username is None:
            return {
                "authenticated": False,
                "mode": "guest",
                "user": None,
                "status": "登录后即可选择与电脑对战，或通过账号和其他玩家对战。",
                "game": None,
            }

        username = session.username
        game = self._find_game_for_user(username)
        if session.solo_state is not None:
            solo_payload = self._serialize_solo(session)
            return {
                "authenticated": True,
                "mode": "solo",
                "user": username,
                "status": solo_payload["status"],
                "game": solo_payload,
            }

        if username in self.waiting_queue:
            return {
                "authenticated": True,
                "mode": "queue",
                "user": username,
                "status": f"正在匹配玩家，排队中第 {self.waiting_queue.index(username) + 1} 位。",
                "game": None,
            }

        if game is not None:
            multiplayer_payload = self._serialize_multiplayer(username, game)
            return {
                "authenticated": True,
                "mode": "multiplayer",
                "user": username,
                "status": multiplayer_payload["status"],
                "game": multiplayer_payload,
            }

        return {
            "authenticated": True,
            "mode": "lobby",
            "user": username,
            "status": "已登录，选择与电脑对战或开始玩家匹配。",
            "game": None,
        }

    def _serialize_solo(self, session: SessionData) -> dict[str, object]:
        assert session.solo_state is not None
        payload = state_to_dict(session.solo_state)
        payload.update(
            {
                "type": "solo",
                "playerSide": RED,
                "opponent": "电脑",
                "yourTurn": session.solo_state.turn == RED and not session.solo_state.game_over,
                "undo": {
                    "canRequest": bool(session.solo_history),
                    "waitingForYou": False,
                    "waitingForOpponent": False,
                    "pendingFrom": None,
                    "autoApprove": True,
                },
            }
        )
        return payload

    def _serialize_multiplayer(self, username: str, game: MultiplayerGame) -> dict[str, object]:
        side = game.player_side(username)
        payload = state_to_dict(game.state)
        payload.update(
            {
                "type": "multiplayer",
                "playerSide": side,
                "opponent": game.opponent_of(username),
                "players": {
                    RED: game.red_player,
                    BLACK: game.black_player,
                },
                "yourTurn": (
                    game.state.turn == side
                    and not game.state.game_over
                    and game.undo_request is None
                ),
                "undo": {
                    "canRequest": bool(game.history) and game.undo_request is None and not game.state.game_over,
                    "waitingForYou": game.undo_request not in {None, username},
                    "waitingForOpponent": game.undo_request == username,
                    "pendingFrom": game.undo_request,
                    "autoApprove": False,
                },
                "status": self._format_multiplayer_status(username, game),
            }
        )
        return payload

    def _format_multiplayer_status(self, username: str, game: MultiplayerGame) -> str:
        side = game.player_side(username)
        opponent = game.opponent_of(username)

        if game.state.game_over:
            if game.state.winner == side:
                return f"你赢了，对手是 {opponent}。"
            if game.state.winner is None:
                return "对局结束。"
            return f"你输了，对手 {opponent} 获胜。"

        if game.undo_request == username:
            return "已向对手发起悔棋请求，等待回应。"
        if game.undo_request == opponent:
            return f"{opponent} 请求悔棋，请选择是否同意。"

        if game.state.turn == side:
            if game.state.checked_side == side:
                return "轮到你走棋，你当前正被将军。"
            return "轮到你走棋。"

        if game.state.checked_side == game.state.turn:
            return "你刚刚将军，等待对手应对。"
        return f"等待 {opponent} 走棋。"

    def _switch_account(self, session: SessionData, username: str) -> None:
        if session.username is not None and session.username != username:
            self._remove_from_queue(session.username)
        session.username = username
        session.solo_state = None
        session.solo_history.clear()

    def _require_auth(self, session: SessionData) -> str:
        if session.username is None:
            raise ValueError("请先登录。")
        return session.username

    def _find_game_for_user(
        self,
        username: str,
        *,
        include_dismissed: bool = False,
    ) -> Optional[MultiplayerGame]:
        for game in self.games.values():
            if game.includes(username, include_dismissed=include_dismissed):
                return game
        return None

    def _require_multiplayer_game(self, username: str) -> MultiplayerGame:
        game = self._find_game_for_user(username)
        if game is None:
            raise ValueError("当前没有玩家对战中的对局。")
        return game

    def _ensure_player_game_not_blocking(self, username: str, *, auto_close_finished: bool) -> None:
        game = self._find_game_for_user(username, include_dismissed=True)
        if game is None:
            return
        if game.state.game_over and auto_close_finished:
            self._dismiss_finished_game(game, username)
            return
        if username in game.dismissed_by:
            return
        raise ValueError("你当前仍在玩家对战中，请先完成这局。")

    def _dismiss_finished_game(self, game: MultiplayerGame, username: str) -> None:
        game.dismissed_by.add(username)
        if game.dismissed_by == {game.red_player, game.black_player}:
            self.games.pop(game.game_id, None)

    def _pop_match_candidate(self, username: str) -> Optional[str]:
        remaining: list[str] = []
        candidate: Optional[str] = None
        for queued in self.waiting_queue:
            if queued == username:
                continue
            if self._find_game_for_user(queued) is not None:
                continue
            if candidate is None:
                candidate = queued
                continue
            remaining.append(queued)
        self.waiting_queue = remaining
        return candidate

    def _remove_from_queue(self, username: str) -> None:
        self.waiting_queue = [queued for queued in self.waiting_queue if queued != username]

    def _current_play_context(
        self,
        session: SessionData,
    ) -> tuple[GameState, str, str, Optional[MultiplayerGame]]:
        username = self._require_auth(session)
        if session.solo_state is not None:
            return session.solo_state, RED, "solo", None

        game = self._require_multiplayer_game(username)
        return game.state, game.player_side(username), "multiplayer", game
