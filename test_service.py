from pathlib import Path
import tempfile
import unittest

from engine import Move, create_game, state_to_dict
from service import SessionData, XiangqiService


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.service = XiangqiService(Path(self.tempdir.name))
        self.session_one = SessionData()
        self.session_two = SessionData()

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_register_and_login_flow(self) -> None:
        registered = self.service.register(self.session_one, "alice", "pass1234")
        self.assertTrue(registered["authenticated"])
        self.assertEqual(registered["user"], "alice")

        logged_out = self.service.logout(self.session_one)
        self.assertFalse(logged_out["authenticated"])

        logged_in = self.service.login(self.session_one, "alice", "pass1234")
        self.assertTrue(logged_in["authenticated"])
        self.assertEqual(logged_in["mode"], "lobby")

    def test_solo_undo_restores_previous_position(self) -> None:
        self.service.register(self.session_one, "solo_player", "pass1234")
        self.service.start_solo_game(self.session_one)

        self.service.make_move(self.session_one, Move(6, 4, 5, 4))
        current = self.service.get_app_state(self.session_one)
        self.assertEqual(current["mode"], "solo")
        self.assertNotEqual(current["game"]["board"], state_to_dict(create_game())["board"])

        reverted = self.service.request_undo(self.session_one)
        self.assertEqual(reverted["game"]["board"], state_to_dict(create_game())["board"])
        self.assertEqual(reverted["game"]["turn"], "red")

    def test_multiplayer_matchmaking_and_undo_acceptance(self) -> None:
        self.service.register(self.session_one, "red_player", "pass1234")
        self.service.register(self.session_two, "black_player", "pass1234")

        queued = self.service.join_matchmaking(self.session_one)
        self.assertEqual(queued["mode"], "queue")

        matched = self.service.join_matchmaking(self.session_two)
        self.assertEqual(matched["mode"], "multiplayer")

        red_view = self.service.get_app_state(self.session_one)
        self.assertEqual(red_view["mode"], "multiplayer")
        self.assertEqual(red_view["game"]["playerSide"], "red")

        self.service.make_move(self.session_one, Move(6, 4, 5, 4))

        requester = self.service.request_undo(self.session_one)
        self.assertTrue(requester["game"]["undo"]["waitingForOpponent"])

        responder_view = self.service.get_app_state(self.session_two)
        self.assertTrue(responder_view["game"]["undo"]["waitingForYou"])

        reverted = self.service.respond_undo(self.session_two, True)
        self.assertEqual(reverted["game"]["turn"], "red")
        self.assertEqual(reverted["game"]["board"], state_to_dict(create_game())["board"])


if __name__ == "__main__":
    unittest.main()
