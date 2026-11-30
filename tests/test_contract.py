from datetime import datetime, timezone
from hashlib import sha256
import json
import unittest
from host import Host, Map

HOST = Host()
B = HOST.load("contracts/beacon_queue.py")
WALLETS = ["0x" + c * 40 for c in "abc"]


class BeaconTest(unittest.TestCase):
    def set_clock(self, seconds):
        HOST.message_raw["datetime"] = datetime.fromtimestamp(seconds, timezone.utc).isoformat()

    def state(self):
        return json.loads(self.contract.get_draw(self.key))

    def fixture(self, target, signature="ab"*96, round_number=None):
        url = target + B.CHAIN + "/public/" + str(self.state()["round"])
        sig_hash = sha256(bytes.fromhex(signature)).hexdigest()
        data = {"round": round_number or self.state()["round"], "randomness": sig_hash, "signature": signature}
        HOST.responses[url] = (200, json.dumps(data).encode())
        return data

    def setUp(self):
        HOST.proposed = None
        HOST.responses.clear()
        HOST.message.sender_address = WALLETS[0]
        self.set_clock(B.GENESIS + 1000)
        self.contract = B.BeaconQueue()
        self.contract.draws = Map()
        self.key = self.contract.lock("session-a", json.dumps(WALLETS[::-1]), 1)
        self.due = B.GENESIS + (self.state()["round"]-1)*B.PERIOD
        for url in B.MIRRORS:
            self.fixture(url)

    def test_no_early_rank_or_roster_replacement(self):
        self.assertGreater(self.due, B.GENESIS+1120)
        self.assertEqual(self.state()["roster"], WALLETS)
        with self.assertRaisesRegex(ValueError, "ROUND_NOT_DUE"):
            self.contract.rank(self.key)
        with self.assertRaisesRegex(ValueError, "DRAW_EXISTS"):
            self.contract.lock("session-a", json.dumps(WALLETS[:2]), 1)

    def test_mirror_conflict_and_forged_validator_output(self):
        self.set_clock(self.due)
        self.fixture(B.MIRRORS[1], "cd"*96)
        with self.assertRaisesRegex(ValueError, "MIRRORS_DISAGREE"):
            self.contract.rank(self.key)
        evidence = self.fixture(B.MIRRORS[1])
        HOST.proposed = B.pack({**evidence, "randomness":"0"*64})
        with self.assertRaisesRegex(ValueError, "NO_CONSENSUS"):
            self.contract.rank(self.key)
        self.assertEqual(self.state()["state"], "LOCKED")

    def test_wrong_round_does_not_rank(self):
        self.set_clock(self.due)
        self.fixture(B.MIRRORS[1], round_number=self.state()["round"]-1)
        with self.assertRaisesRegex(ValueError, "BEACON_MISMATCH"):
            self.contract.rank(self.key)
        self.assertEqual(self.state()["state"], "LOCKED")

    def test_expiry_then_decline_then_claim(self):
        self.set_clock(self.due)
        self.contract.rank(self.key)
        first, second, third = self.state()["order"]
        HOST.message.sender_address = second
        with self.assertRaisesRegex(ValueError, "NOT_CURRENT_OFFER"):
            self.contract.respond(self.key, True)
        with self.assertRaisesRegex(ValueError, "OFFER_STILL_VALID"):
            self.contract.advance_expired(self.key)
        self.set_clock(self.state()["deadline"])
        HOST.message.sender_address = first
        with self.assertRaisesRegex(ValueError, "OFFER_EXPIRED"):
            self.contract.respond(self.key, True)
        self.contract.advance_expired(self.key)
        HOST.message.sender_address = second
        self.contract.respond(self.key, False)
        HOST.message.sender_address = third
        self.contract.respond(self.key, True)
        self.assertEqual(self.state()["claimed"], [third])
        self.assertEqual([item["reason"] for item in self.state()["skipped"]], ["EXPIRED","DECLINED"])
        self.assertEqual(self.state()["state"], "CLOSED")
        with self.assertRaisesRegex(ValueError, "QUEUE_CLOSED"):
            self.contract.respond(self.key, True)
