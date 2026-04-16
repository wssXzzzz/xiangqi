import unittest

from engine import (
    BLACK,
    RED,
    GameState,
    Move,
    commit_move,
    create_game,
    empty_board,
    generals_face,
    generate_piece_moves,
    is_in_check,
    legal_moves_for_piece,
    play_player_turn,
)


class EngineTests(unittest.TestCase):
    def test_horse_leg_blocked(self) -> None:
        board = empty_board()
        board[7][1] = "rH"
        board[7][2] = "rP"
        moves = {(move.to_row, move.to_col) for move in generate_piece_moves(board, 7, 1)}
        self.assertNotIn((6, 3), moves)
        self.assertNotIn((8, 3), moves)

    def test_cannon_capture_requires_screen(self) -> None:
        board = empty_board()
        board[7][1] = "rC"
        board[3][1] = "bR"
        moves_without_screen = {(move.to_row, move.to_col) for move in generate_piece_moves(board, 7, 1)}
        self.assertNotIn((3, 1), moves_without_screen)

        board[5][1] = "rP"
        moves_with_screen = {(move.to_row, move.to_col) for move in generate_piece_moves(board, 7, 1)}
        self.assertIn((3, 1), moves_with_screen)

    def test_generals_face_counts_as_check(self) -> None:
        board = empty_board()
        board[0][4] = "bK"
        board[9][4] = "rK"
        self.assertTrue(generals_face(board))
        self.assertTrue(is_in_check(board, RED))
        self.assertTrue(is_in_check(board, BLACK))

    def test_play_player_turn_triggers_ai(self) -> None:
        state = create_game()
        ai_move = play_player_turn(state, Move(6, 4, 5, 4), depth=1)
        self.assertIsNotNone(ai_move)
        self.assertEqual(state.turn, RED)
        self.assertFalse(state.game_over)

    def test_illegal_move_exposing_general_is_blocked(self) -> None:
        board = empty_board()
        board[0][4] = "bK"
        board[9][4] = "rK"
        board[5][4] = "rR"
        state = GameState(board=board, turn=RED)

        legal_moves = {(move.to_row, move.to_col) for move in legal_moves_for_piece(state, 5, 4, RED)}
        self.assertNotIn((5, 3), legal_moves)
        self.assertIn((4, 4), legal_moves)


if __name__ == "__main__":
    unittest.main()
