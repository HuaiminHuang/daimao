import json
import unittest
from pathlib import Path
from unittest.mock import patch

from daimao.motion import Director, Frame
from daimao.state import View

NEW = set("""
    Wash CupEar Hesitate Hush ReachHop Boxer Dizzy Trail Shuffle Encore
    Toss Fumble Row Duckling Harvest Bloom FanStrike Parasol Nibble Potion Horn DozePeek
""".split())
IDLE = View("idle", "", 0, False)


def player(version):
    path = Path(__file__).parents[1] / f"daimao/albums/v{version}.json"
    frames = {c["name"]: c["frames"] for c in json.loads(path.read_bytes())["clips"]}
    return Director(frames, 0)


class ExpandedLibraryTest(unittest.TestCase):
    def test_shows_for_the_loaded_album_only(self):
        old, new = player("0.4"), player("0.5")
        self.assertEqual(set(new.shows) - set(old.shows), NEW)
        self.assertEqual(old.shows["Foxtail"], 150)
        self.assertEqual(new.shows["Foxtail"], 300)
        self.assertEqual(new.shows["FoxtailIdle"], 144)
        self.assertEqual(new.shows["Nibble"], 240)
        for name in NEW:
            with self.assertRaises(ValueError):
                old.set_routine("loop", name)
            with self.assertRaises(ValueError):
                old.request(name)

    def test_new_performances_can_be_pinned_played_and_interrupted(self):
        for name in NEW:
            p = player("0.5")
            self.assertIn(name, p.shows)
            p.set_routine("loop", name)
            n = p.shows[name]
            self.assertEqual([p.advance(IDLE, i/30) for i in range(n+1)],
                             [Frame(name, i+1) for i in range(n)] + [Frame(name, 1)])
            p.request("Wave")
            for i in range(n+1, 2*n):
                p.advance(IDLE, i/30)
            self.assertEqual(p.advance(IDLE, 2*n/30), Frame("Wave", 1))
            thinking = View("thinking", "", 1, True)
            for i in range(2*n+1, 2*n+55):
                p.advance(thinking, i/30)
            self.assertEqual(p.advance(thinking, (2*n+55)/30), Frame("ThinkingIn", 1))

    def test_quiet_pool_adds_grooming_but_leaves_big_camera_moves_for_manual_play(self):
        observed = set()

        def choose(options):
            observed.update(options)
            return options[0]

        with patch("daimao.motion.choice", choose):
            for version in ("0.4", "0.5"):
                observed.clear()
                p = player(version)
                for i in range(1800):
                    p.advance(IDLE, i/30)
                self.assertTrue({"Listen", "Rub", "FoxtailIdle"} <= observed)
                self.assertEqual(observed & NEW,
                                 set() if version == "0.4" else {"Wash", "CupEar", "Hesitate", "Hush"})
