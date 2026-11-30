# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
from datetime import datetime
from hashlib import sha256
import json

CHAIN = "8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce"
MIRRORS = ("https://api.drand.sh/", "https://api2.drand.sh/")
GENESIS = 1595431050
PERIOD = 30


def demand(ok, error):
    if not ok:
        raise ValueError(error)


def pack(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def now():
    return int(datetime.fromisoformat(gl.message_raw["datetime"].replace("Z", "+00:00")).timestamp())


def hexstr(value, length):
    return type(value) is str and len(value) == length and all(c in "0123456789abcdef" for c in value)


def beacon(round_number):
    observed = []
    for host in MIRRORS:
        url = host + CHAIN + "/public/" + str(round_number)
        response = gl.nondet.web.get(url)
        demand(response.status == 200 and len(response.body) <= 4096, "BEACON_UNAVAILABLE")
        data = json.loads(response.body)
        signature = data["signature"]
        demand(type(data["round"]) is int and data["round"] == round_number and hexstr(signature, 192),
               "BEACON_MISMATCH")
        value = sha256(bytes.fromhex(signature)).hexdigest()
        demand(value == data["randomness"], "BEACON_HASH_MISMATCH")
        observed.append({"round": round_number, "randomness": value, "signature": signature})
    demand(observed[0] == observed[1], "MIRRORS_DISAGREE")
    return pack(observed[0])


def consensus(round_number):
    def fetch():
        return beacon(round_number)

    def validate(candidate):
        if not isinstance(candidate, gl.vm.Return):
            return False
        try:
            return candidate.calldata == fetch()
        except Exception:
            return False

    return json.loads(gl.vm.run_nondet_unsafe(fetch, validate))


class BeaconQueue(gl.Contract):
    draws: TreeMap[str, str]
    count: u256

    def __init__(self):
        self.count = u256(0)

    @gl.public.write
    def lock(self, reference: str, roster_json: str, seats: int) -> str:
        demand(3 <= len(reference) <= 40 and all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in reference),
               "BAD_REFERENCE")
        owner = str(gl.message.sender_address).lower()
        key = owner + ":" + reference
        demand(not self.draws.get(key, ""), "DRAW_EXISTS")
        demand(len(roster_json) <= 1600, "ROSTER_TOO_LARGE")
        roster = json.loads(roster_json)
        demand(type(roster) is list and 2 <= len(roster) <= 32 and all(
            type(x) is str and x.startswith("0x") and hexstr(x[2:], 40) and x != "0x" + "0"*40 for x in roster
        ) and len(set(roster)) == len(roster), "BAD_ROSTER")
        demand(1 <= seats < len(roster), "BAD_CAPACITY")
        # First round strictly after the next full 120 seconds.
        round_number = (now() + 120 - GENESIS) // PERIOD + 2
        self.draws[key] = pack({"state": "LOCKED", "roster": sorted(roster), "seats": seats,
                                "round": round_number, "claimed": [], "skipped": [], "cursor": 0})
        return key

    def _get(self, key):
        record = self.draws.get(key, "")
        demand(bool(record), "DRAW_NOT_FOUND")
        return json.loads(record)

    @gl.public.write
    def rank(self, key: str) -> None:
        draw = self._get(key)
        demand(draw["state"] == "LOCKED", "DRAW_ALREADY_RANKED")
        demand(now() >= GENESIS + (draw["round"]-1)*PERIOD, "ROUND_NOT_DUE")
        evidence = consensus(draw["round"])
        seed = evidence["randomness"] + "|" + key + "|"
        draw["order"] = sorted(draw["roster"], key=lambda address:
                               (sha256((seed + address).encode()).hexdigest(), address))
        draw.update({"state": "OFFERING", "beacon": evidence, "deadline": now()+900})
        self.draws[key] = pack(draw)

    @gl.public.write
    def respond(self, key: str, take_seat: bool) -> None:
        draw = self._get(key)
        demand(draw["state"] == "OFFERING", "QUEUE_CLOSED")
        current = draw["order"][draw["cursor"]]
        demand(current == str(gl.message.sender_address).lower(), "NOT_CURRENT_OFFER")
        demand(now() < draw["deadline"], "OFFER_EXPIRED")
        if take_seat:
            draw["claimed"].append(current)
        else:
            draw["skipped"].append({"wallet": current, "reason": "DECLINED"})
        self._advance(key, draw)

    @gl.public.write
    def advance_expired(self, key: str) -> None:
        draw = self._get(key)
        demand(draw["state"] == "OFFERING", "QUEUE_CLOSED")
        demand(now() >= draw["deadline"], "OFFER_STILL_VALID")
        draw["skipped"].append({"wallet": draw["order"][draw["cursor"]], "reason": "EXPIRED"})
        self._advance(key, draw)

    def _advance(self, key, draw):
        draw["cursor"] += 1
        if len(draw["claimed"]) == draw["seats"] or draw["cursor"] == len(draw["order"]):
            draw["state"] = "CLOSED"
            draw["deadline"] = 0
        else:
            draw["deadline"] = now()+900
        self.draws[key] = pack(draw)

    @gl.public.view
    def get_draw(self, key: str) -> str:
        return pack(self._get(key))
