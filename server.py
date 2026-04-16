from __future__ import annotations

import argparse
import json
import socket
from http import HTTPStatus, cookies
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import uuid
from urllib.parse import parse_qs, urlparse

from engine import Move
from service import SessionData, XiangqiService

ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"
DATA_DIR = ROOT_DIR / "data"
SESSION_COOKIE = "xiangqi_session"

SERVICE = XiangqiService(DATA_DIR)
SESSIONS: dict[str, SessionData] = {}
SESSIONS_LOCK = threading.Lock()


def resolve_local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


class XiangqiHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def end_headers(self) -> None:
        session_id = getattr(self, "_new_session_id", None)
        if session_id is not None:
            self.send_header(
                "Set-Cookie",
                f"{SESSION_COOKIE}={session_id}; Path=/; HttpOnly; SameSite=Lax",
            )
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in {"/api/app-state", "/api/state"}:
            self.handle_app_state()
            return
        if parsed.path == "/api/legal-moves":
            self.handle_legal_moves(parsed.query)
            return

        self.get_session()
        self.path = "/index.html" if parsed.path == "/" else parsed.path
        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        routes = {
            "/api/register": self.handle_register,
            "/api/login": self.handle_login,
            "/api/logout": self.handle_logout,
            "/api/new-game": self.handle_new_game,
            "/api/match/join": self.handle_match_join,
            "/api/match/cancel": self.handle_match_cancel,
            "/api/game/leave": self.handle_leave_game,
            "/api/move": self.handle_move,
            "/api/undo/request": self.handle_undo_request,
            "/api/undo/respond": self.handle_undo_respond,
        }
        handler = routes.get(parsed.path)
        if handler is None:
            self.send_error(HTTPStatus.NOT_FOUND, "未找到接口。")
            return
        handler()

    def parse_json_body(self) -> dict[str, object]:
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"
        try:
            return json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError("请求体不是有效的 JSON。") from exc

    def send_json(self, payload: dict[str, object], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def get_session(self) -> tuple[str, SessionData]:
        if hasattr(self, "_session_tuple"):
            return self._session_tuple

        jar = cookies.SimpleCookie(self.headers.get("Cookie"))
        candidate = jar.get(SESSION_COOKIE)
        session_id = candidate.value if candidate is not None else None

        with SESSIONS_LOCK:
            if session_id is None or session_id not in SESSIONS:
                session_id = uuid.uuid4().hex
                SESSIONS[session_id] = SessionData()
                self._new_session_id = session_id

            session = SESSIONS[session_id]
        self._session_tuple = (session_id, session)
        return self._session_tuple

    def respond_with_service(self, callback) -> None:
        _, session = self.get_session()
        try:
            payload = callback(session)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, status=400)
            return
        self.send_json(payload)

    def handle_app_state(self) -> None:
        self.respond_with_service(lambda session: SERVICE.get_app_state(session))

    def handle_register(self) -> None:
        try:
            body = self.parse_json_body()
            username = str(body.get("username", ""))
            password = str(body.get("password", ""))
        except ValueError as exc:
            self.send_json({"error": str(exc)}, status=400)
            return
        self.respond_with_service(lambda session: SERVICE.register(session, username, password))

    def handle_login(self) -> None:
        try:
            body = self.parse_json_body()
            username = str(body.get("username", ""))
            password = str(body.get("password", ""))
        except ValueError as exc:
            self.send_json({"error": str(exc)}, status=400)
            return
        self.respond_with_service(lambda session: SERVICE.login(session, username, password))

    def handle_logout(self) -> None:
        self.respond_with_service(lambda session: SERVICE.logout(session))

    def handle_new_game(self) -> None:
        self.respond_with_service(lambda session: SERVICE.start_solo_game(session))

    def handle_match_join(self) -> None:
        self.respond_with_service(lambda session: SERVICE.join_matchmaking(session))

    def handle_match_cancel(self) -> None:
        self.respond_with_service(lambda session: SERVICE.cancel_matchmaking(session))

    def handle_leave_game(self) -> None:
        self.respond_with_service(lambda session: SERVICE.leave_finished_game(session))

    def handle_legal_moves(self, query: str) -> None:
        _, session = self.get_session()
        params = parse_qs(query)
        try:
            row = int(params.get("row", [""])[0])
            col = int(params.get("col", [""])[0])
            moves = SERVICE.get_legal_moves(session, row, col)
        except (IndexError, ValueError) as exc:
            self.send_json({"error": str(exc)}, status=400)
            return

        self.send_json({"moves": moves})

    def handle_move(self) -> None:
        try:
            body = self.parse_json_body()
            from_pos = body.get("from")
            to_pos = body.get("to")
            if not isinstance(from_pos, list) or not isinstance(to_pos, list):
                raise ValueError("走子参数缺失。")
            move = Move(
                from_row=int(from_pos[0]),
                from_col=int(from_pos[1]),
                to_row=int(to_pos[0]),
                to_col=int(to_pos[1]),
            )
        except (TypeError, ValueError, IndexError) as exc:
            self.send_json({"error": str(exc)}, status=400)
            return

        self.respond_with_service(lambda session: SERVICE.make_move(session, move))

    def handle_undo_request(self) -> None:
        self.respond_with_service(lambda session: SERVICE.request_undo(session))

    def handle_undo_respond(self) -> None:
        try:
            body = self.parse_json_body()
            accept = bool(body.get("accept"))
        except ValueError as exc:
            self.send_json({"error": str(exc)}, status=400)
            return
        self.respond_with_service(lambda session: SERVICE.respond_undo(session, accept))


def run_server(host: str, port: int) -> None:
    server = ThreadingHTTPServer((host, port), XiangqiHandler)
    display_ip = resolve_local_ip() if host == "0.0.0.0" else host
    print("中国象棋服务已启动")
    print(f"本机访问: http://127.0.0.1:{port}")
    print(f"局域网访问: http://{display_ip}:{port}")
    print("按 Ctrl+C 停止服务")
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="中国象棋局域网对战服务")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址，默认 0.0.0.0")
    parser.add_argument("--port", type=int, default=8000, help="监听端口，默认 8000")
    args = parser.parse_args()

    try:
        run_server(args.host, args.port)
    except KeyboardInterrupt:
        print("\n服务已停止。")


if __name__ == "__main__":
    main()
