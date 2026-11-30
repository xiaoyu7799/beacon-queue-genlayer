# Beacon Queue

A reusable GenLayer contract for non-monetary waitlists at oversubscribed workshops and other limited-capacity events. An organizer registers an immutable wallet list and seat count before the selected drand round is available. GenLayer validators independently verify the beacon response, after which the contract deterministically orders participants and offers seats one at a time.

## Consensus and state transitions

- `lock(reference, roster_json, seats)` creates a `LOCKED` draw under the organizer's wallet. It accepts 2–32 distinct wallets; capacity must be positive and smaller than the roster. The selected round is the first default drand round scheduled more than 120 seconds after the transaction timestamp.
- When the round is due, anyone may call `rank(key)`. The leader and validators fetch that exact round from two pinned HTTPS endpoints of the default drand chain. Both responses must agree on the round, signature bytes and randomness; the contract recomputes `SHA-256(signature bytes)`. Independently fetched canonical evidence must match the leader's result. Unavailable or inconsistent data fails closed, leaving the draw retryable without changing its round.
- Participants are ordered by `SHA256(randomness + "|" + key + "|" + address)`, with the address as a tie-breaker. The draw then enters `OFFERING`.
- Only the current wallet can call `respond(key, true)` to claim a seat or `respond(key, false)` to decline. Anyone may call `advance_expired(key)` at or after the current 15-minute deadline.
- The queue closes when all seats are filled or the roster is exhausted. Declined and expired offers remain in the final record.

Publish the selected key and roster before the beacon round. Eligibility and Sybil resistance remain the organizer's responsibility; the contract cannot force an organizer to honor a queue or prevent multiple draws. The two endpoints mirror one beacon and are not independent entropy sources. The contract checks hash integrity and independently observed responses; it does not perform on-chain BLS signature verification. It provides queue allocation only, with no payment or ticket-delivery functionality.

## Calls and verification

The draw key is `lowercaseOrganizer:reference`. Use `get_draw(key)` at latest-final state to inspect the round, cursor, deadline, admitted wallets and skip reasons.

Deployed on Stable Studionet (Chain ID 61999) with `genlayer-js@2.0.0`.

- [Deployment record](deployment.json)
- [Finalized transactions, validator votes, beacon evidence and state read-back](evidence/verification.json)
- [GenVM lint of the deployed source](evidence/lint-deployed.json)

The committed chain scenario closes a one-seat draw after the first wallet declines and the second claims the seat. Timeout boundaries, mirror disagreement and invalid validator output are covered by local clock and response fixtures; those tests do not replace the committed chain evidence.

```sh
npm ci
npm test
npm run verify
python -m pip install genvm-linter==0.11.0
node scripts/lint-deployed.mjs
node examples/usage.mjs
```

To deploy a fresh instance and reproduce the chain scenario, run `node scripts/deploy.mjs`, `npm run live`, `node scripts/lint-deployed.mjs` and `npm run verify` on Stable Studionet. Use test GEN only. The live runner keeps its resumable journal and temporary signer material in the ignored `artifacts/` directory; these local files are not part of the published evidence.
