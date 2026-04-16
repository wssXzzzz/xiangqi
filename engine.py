from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

ROWS = 10
COLS = 9
RED = "red"
BLACK = "black"
OPPONENT = {RED: BLACK, BLACK: RED}

PIECE_VALUES = {
    "K": 100_000,
    "R": 900,
    "H": 420,
    "C": 400,
    "E": 200,
    "A": 200,
    "P": 110,
}

MAX_SEARCH_MOVES = 18


@dataclass(frozen=True)
class Move:
    from_row: int
    from_col: int
    to_row: int
    to_col: int


@dataclass
class GameState:
    board: list[list[Optional[str]]] = field(default_factory=list)
    turn: str = RED
    game_over: bool = False
    winner: Optional[str] = None
    status: str = "你执红先手，点击棋子开始。"
    last_move: Optional[Move] = None
    checked_side: Optional[str] = None


def empty_board() -> list[list[Optional[str]]]:
    return [[None for _ in range(COLS)] for _ in range(ROWS)]


def create_initial_board() -> list[list[Optional[str]]]:
    board = empty_board()

    board[0] = ["bR", "bH", "bE", "bA", "bK", "bA", "bE", "bH", "bR"]
    board[2][1] = "bC"
    board[2][7] = "bC"
    for col in range(0, COLS, 2):
        board[3][col] = "bP"

    board[9] = ["rR", "rH", "rE", "rA", "rK", "rA", "rE", "rH", "rR"]
    board[7][1] = "rC"
    board[7][7] = "rC"
    for col in range(0, COLS, 2):
        board[6][col] = "rP"

    return board


def create_game() -> GameState:
    return GameState(board=create_initial_board())


def clone_board(board: list[list[Optional[str]]]) -> list[list[Optional[str]]]:
    return [row[:] for row in board]


def clone_state(state: GameState) -> GameState:
    return GameState(
        board=clone_board(state.board),
        turn=state.turn,
        game_over=state.game_over,
        winner=state.winner,
        status=state.status,
        last_move=state.last_move,
        checked_side=state.checked_side,
    )


def is_inside(row: int, col: int) -> bool:
    return 0 <= row < ROWS and 0 <= col < COLS


def piece_side(piece: str) -> str:
    return RED if piece[0] == "r" else BLACK


def piece_type(piece: str) -> str:
    return piece[1]


def same_side(left: Optional[str], right: Optional[str]) -> bool:
    return bool(left and right and piece_side(left) == piece_side(right))


def is_in_palace(side: str, row: int, col: int) -> bool:
    if col < 3 or col > 5:
        return False
    if side == BLACK:
        return 0 <= row <= 2
    return 7 <= row <= 9


def crossed_river(side: str, row: int) -> bool:
    return row >= 5 if side == BLACK else row <= 4


def find_general(board: list[list[Optional[str]]], side: str) -> Optional[tuple[int, int]]:
    target = "bK" if side == BLACK else "rK"
    for row in range(ROWS):
        for col in range(COLS):
            if board[row][col] == target:
                return row, col
    return None


def generals_face(board: list[list[Optional[str]]]) -> bool:
    red_general = find_general(board, RED)
    black_general = find_general(board, BLACK)
    if red_general is None or black_general is None:
        return False
    if red_general[1] != black_general[1]:
        return False
    col = red_general[1]
    start = black_general[0] + 1
    end = red_general[0]
    for row in range(start, end):
        if board[row][col] is not None:
            return False
    return True


def apply_move_on_board(board: list[list[Optional[str]]], move: Move) -> Optional[str]:
    piece = board[move.from_row][move.from_col]
    captured = board[move.to_row][move.to_col]
    board[move.to_row][move.to_col] = piece
    board[move.from_row][move.from_col] = None
    return captured


def generate_piece_moves(
    board: list[list[Optional[str]]],
    row: int,
    col: int,
) -> Iterable[Move]:
    piece = board[row][col]
    if piece is None:
        return

    side = piece_side(piece)
    kind = piece_type(piece)

    if kind == "K":
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr = row + dr
            nc = col + dc
            if not is_inside(nr, nc) or not is_in_palace(side, nr, nc):
                continue
            target = board[nr][nc]
            if not same_side(piece, target):
                yield Move(row, col, nr, nc)

        step = 1 if side == BLACK else -1
        scan = row + step
        enemy_general = "rK" if side == BLACK else "bK"
        while 0 <= scan < ROWS:
            target = board[scan][col]
            if target is None:
                scan += step
                continue
            if target == enemy_general:
                yield Move(row, col, scan, col)
            break
        return

    if kind == "A":
        for dr, dc in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            nr = row + dr
            nc = col + dc
            if not is_inside(nr, nc) or not is_in_palace(side, nr, nc):
                continue
            target = board[nr][nc]
            if not same_side(piece, target):
                yield Move(row, col, nr, nc)
        return

    if kind == "E":
        for dr, dc in ((2, 2), (2, -2), (-2, 2), (-2, -2)):
            nr = row + dr
            nc = col + dc
            mr = row + dr // 2
            mc = col + dc // 2
            if not is_inside(nr, nc) or board[mr][mc] is not None:
                continue
            if side == BLACK and nr > 4:
                continue
            if side == RED and nr < 5:
                continue
            target = board[nr][nc]
            if not same_side(piece, target):
                yield Move(row, col, nr, nc)
        return

    if kind == "H":
        horse_steps = (
            (-1, 0, -2, -1),
            (-1, 0, -2, 1),
            (1, 0, 2, -1),
            (1, 0, 2, 1),
            (0, -1, -1, -2),
            (0, -1, 1, -2),
            (0, 1, -1, 2),
            (0, 1, 1, 2),
        )
        for leg_dr, leg_dc, dr, dc in horse_steps:
            leg_row = row + leg_dr
            leg_col = col + leg_dc
            nr = row + dr
            nc = col + dc
            if not is_inside(leg_row, leg_col) or board[leg_row][leg_col] is not None:
                continue
            if not is_inside(nr, nc):
                continue
            target = board[nr][nc]
            if not same_side(piece, target):
                yield Move(row, col, nr, nc)
        return

    if kind == "R":
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr = row + dr
            nc = col + dc
            while is_inside(nr, nc):
                target = board[nr][nc]
                if target is None:
                    yield Move(row, col, nr, nc)
                else:
                    if not same_side(piece, target):
                        yield Move(row, col, nr, nc)
                    break
                nr += dr
                nc += dc
        return

    if kind == "C":
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr = row + dr
            nc = col + dc
            jumped = False
            while is_inside(nr, nc):
                target = board[nr][nc]
                if not jumped:
                    if target is None:
                        yield Move(row, col, nr, nc)
                    else:
                        jumped = True
                else:
                    if target is not None:
                        if not same_side(piece, target):
                            yield Move(row, col, nr, nc)
                        break
                nr += dr
                nc += dc
        return

    if kind == "P":
        forward = 1 if side == BLACK else -1
        candidate_steps = [(forward, 0)]
        if crossed_river(side, row):
            candidate_steps.extend(((0, -1), (0, 1)))
        for dr, dc in candidate_steps:
            nr = row + dr
            nc = col + dc
            if not is_inside(nr, nc):
                continue
            target = board[nr][nc]
            if not same_side(piece, target):
                yield Move(row, col, nr, nc)


def is_in_check(board: list[list[Optional[str]]], side: str) -> bool:
    general = find_general(board, side)
    if general is None:
        return True
    if generals_face(board):
        return True

    enemy = OPPONENT[side]
    for row in range(ROWS):
        for col in range(COLS):
            piece = board[row][col]
            if piece is None or piece_side(piece) != enemy:
                continue
            for move in generate_piece_moves(board, row, col):
                if move.to_row == general[0] and move.to_col == general[1]:
                    return True
    return False


def generate_legal_moves(state: GameState, side: Optional[str] = None) -> list[Move]:
    active_side = side or state.turn
    if state.game_over:
        return []

    legal_moves: list[Move] = []
    for row in range(ROWS):
        for col in range(COLS):
            piece = state.board[row][col]
            if piece is None or piece_side(piece) != active_side:
                continue
            for move in generate_piece_moves(state.board, row, col):
                next_board = clone_board(state.board)
                apply_move_on_board(next_board, move)
                if not is_in_check(next_board, active_side):
                    legal_moves.append(move)
    return legal_moves


def legal_moves_for_piece(state: GameState, row: int, col: int, side: Optional[str] = None) -> list[Move]:
    if not is_inside(row, col):
        return []
    piece = state.board[row][col]
    active_side = side or state.turn
    if piece is None or piece_side(piece) != active_side:
        return []

    legal_moves = []
    for move in generate_legal_moves(state, active_side):
        if move.from_row == row and move.from_col == col:
            legal_moves.append(move)
    return legal_moves


def pawn_position_bonus(side: str, row: int, col: int) -> int:
    advance = row if side == BLACK else 9 - row
    score = advance * 10
    if crossed_river(side, row):
        score += 30
    score += max(0, 10 - abs(4 - col) * 3)
    return score


def activity_bonus(kind: str, row: int, col: int) -> int:
    center_file = 4 - abs(4 - col)
    center_rank = 4 - abs(4 - row)
    if kind == "R":
        return center_file * 8 + center_rank * 3
    if kind == "H":
        return center_file * 10 + center_rank * 6
    if kind == "C":
        return center_file * 9 + center_rank * 5
    if kind in {"A", "E"}:
        return center_file * 2
    return 0


def evaluate_state(state: GameState) -> int:
    if state.game_over:
        if state.winner == BLACK:
            return 1_000_000
        if state.winner == RED:
            return -1_000_000
        return 0

    score = 0
    for row in range(ROWS):
        for col in range(COLS):
            piece = state.board[row][col]
            if piece is None:
                continue
            side = piece_side(piece)
            kind = piece_type(piece)
            piece_score = PIECE_VALUES[kind]

            if kind == "P":
                piece_score += pawn_position_bonus(side, row, col)
            else:
                piece_score += activity_bonus(kind, row, col)

            if side == BLACK:
                score += piece_score
            else:
                score -= piece_score

    if state.checked_side == RED:
        score += 35
    if state.checked_side == BLACK:
        score -= 35

    return score


def order_moves(board: list[list[Optional[str]]], moves: list[Move], side: str) -> list[Move]:
    def move_score(move: Move) -> int:
        piece = board[move.from_row][move.from_col]
        target = board[move.to_row][move.to_col]
        score = 0
        if target is not None:
            score += PIECE_VALUES[piece_type(target)] * 20
            score -= PIECE_VALUES[piece_type(piece)] // 2
        if piece is not None and piece_type(piece) == "P":
            score += move.to_row * 4 if side == BLACK else (9 - move.to_row) * 4
        score += 6 - abs(4 - move.to_col)
        return score

    return sorted(moves, key=move_score, reverse=True)


def refresh_game_status(state: GameState, mover: str) -> None:
    opponent = OPPONENT[mover]
    if find_general(state.board, opponent) is None:
        state.game_over = True
        state.winner = mover
        state.checked_side = None
        state.status = "红方获胜。" if mover == RED else "黑方获胜。"
        return

    state.turn = opponent
    state.checked_side = opponent if is_in_check(state.board, opponent) else None
    opponent_moves = generate_legal_moves(state, opponent)
    if not opponent_moves:
        state.game_over = True
        state.winner = mover
        state.status = "黑方无子可应，你赢了。" if mover == RED else "红方无子可应，电脑赢了。"
        return

    if opponent == RED:
        state.status = "轮到你走棋。"
    else:
        state.status = "电脑思考中。"


def commit_move(state: GameState, move: Move, mover: Optional[str] = None) -> None:
    piece = state.board[move.from_row][move.from_col]
    if piece is None:
        raise ValueError("起点没有棋子。")

    current_side = mover or piece_side(piece)
    apply_move_on_board(state.board, move)
    state.last_move = move
    state.game_over = False
    state.winner = None
    refresh_game_status(state, current_side)


def alpha_beta(state: GameState, depth: int, alpha: int, beta: int) -> int:
    if depth == 0 or state.game_over:
        return evaluate_state(state)

    moves = generate_legal_moves(state, state.turn)
    if not moves:
        return evaluate_state(state)

    ordered_moves = order_moves(state.board, moves, state.turn)[:MAX_SEARCH_MOVES]
    if state.turn == BLACK:
        value = -10**9
        for move in ordered_moves:
            child = clone_state(state)
            commit_move(child, move, BLACK)
            value = max(value, alpha_beta(child, depth - 1, alpha, beta))
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value

    value = 10**9
    for move in ordered_moves:
        child = clone_state(state)
        commit_move(child, move, RED)
        value = min(value, alpha_beta(child, depth - 1, alpha, beta))
        beta = min(beta, value)
        if alpha >= beta:
            break
    return value


def choose_ai_move(state: GameState, depth: int = 2) -> Optional[Move]:
    if state.turn != BLACK or state.game_over:
        return None

    legal_moves = generate_legal_moves(state, BLACK)
    if not legal_moves:
        return None

    best_score = -10**9
    best_move: Optional[Move] = None
    for move in order_moves(state.board, legal_moves, BLACK)[:MAX_SEARCH_MOVES]:
        child = clone_state(state)
        commit_move(child, move, BLACK)
        score = alpha_beta(child, depth - 1, -10**9, 10**9)
        if score > best_score:
            best_score = score
            best_move = move
    return best_move


def human_status(state: GameState) -> str:
    if state.game_over:
        if state.winner == RED:
            return "你赢了，点击“重新开局”再来一盘。"
        if state.winner == BLACK:
            return "电脑赢了，点击“重新开局”重新挑战。"
        return "本局结束。"

    if state.turn == RED:
        if state.checked_side == RED:
            return "轮到你走棋，你当前正被将军。"
        return "轮到你走棋。"

    if state.checked_side == BLACK:
        return "你刚刚将军，电脑正在应对。"
    return "电脑思考中。"


def play_move_for_side(state: GameState, move: Move, side: str) -> None:
    if state.game_over:
        raise ValueError("对局已经结束。")
    if state.turn != side:
        raise ValueError("当前不是你的回合。")

    piece = state.board[move.from_row][move.from_col]
    if piece is None or piece_side(piece) != side:
        raise ValueError("请选择己方棋子。")

    legal_moves = legal_moves_for_piece(state, move.from_row, move.from_col, side)
    if move not in legal_moves:
        raise ValueError("这一步不合法。")

    commit_move(state, move, side)


def play_player_turn(state: GameState, move: Move, depth: int = 2) -> Optional[Move]:
    if state.game_over:
        raise ValueError("对局已经结束，请重新开局。")
    if state.turn != RED:
        raise ValueError("当前不是你的回合。")

    piece = state.board[move.from_row][move.from_col]
    if piece is None or piece_side(piece) != RED:
        raise ValueError("请选择红方棋子。")

    legal_moves = legal_moves_for_piece(state, move.from_row, move.from_col, RED)
    if move not in legal_moves:
        raise ValueError("这一步不合法。")

    commit_move(state, move, RED)
    if state.game_over:
        state.status = human_status(state)
        return None

    ai_move = choose_ai_move(state, depth=depth)
    if ai_move is None:
        state.game_over = True
        state.winner = RED
        state.status = human_status(state)
        return None

    commit_move(state, ai_move, BLACK)
    state.status = human_status(state)
    return ai_move


def move_to_dict(move: Optional[Move]) -> Optional[dict[str, list[int]]]:
    if move is None:
        return None
    return {
        "from": [move.from_row, move.from_col],
        "to": [move.to_row, move.to_col],
    }


def state_to_dict(state: GameState) -> dict[str, object]:
    return {
        "board": state.board,
        "turn": state.turn,
        "gameOver": state.game_over,
        "winner": state.winner,
        "status": state.status,
        "lastMove": move_to_dict(state.last_move),
        "checkedSide": state.checked_side,
    }
