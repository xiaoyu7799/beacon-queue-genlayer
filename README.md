# Beacon Queue

A public waitlist for oversubscribed workshops and other non-monetary,
limited-capacity events. Organizers register an immutable wallet list and
seat count before the selected drand round is available. GenLayer establishes
a common external seed; the contract assigns a deterministic order and offers
seats to the waitlist one at a time. Declined and expired offers are recorded.

## Consensus and states

- `lock(reference, roster_json, seats)` creates a `LOCKED` draw under the
  organizer's wallet. It accepts 2–32 distinct wallets; capacity must be
  positive and smaller than the roster. The round is the first default
  drand round scheduled more than 120 seconds after the transaction timestamp.
- When the round is due, anyone may `rank(key)`. The leader and each
  validator fetch that exact round from two pinned HTTPS endpoints of the
  default drand chain. Both must agree on round, signature bytes and
  randomness; the contract also recomputes `SHA-256(signature bytes)`.
  The independently fetched canonical evidence must match the leader exactly.
  On error or disagreement, the draw remains retryable without choosing a
  new round.
- The contract ranks normalized addresses by
  `SHA256(randomness + "|" + key + "|" + address)`, with address as the tie
  breaker, and enters `OFFERING`. Only the current wallet can call
  `respond(key, true)` to claim or `respond(key, false)` to decline.
- Anyone may call `advance_expired(key)` at or after the current 15-minute
  deadline. The queue closes when seats fill or the roster is exhausted.

Publish the selected key and roster before the beacon round. Eligibility and
Sybil resistance are the organizer's responsibility; this contract cannot
force an organizer to honor a queue or prevent them from creating several draws.
The two endpoints mirror one beacon and are not independent entropy sources.
The contract checks hash integrity and independently observed responses; it
does not perform on-chain BLS verification. It covers queue allocation and has
no payment or ticket-delivery functionality.

## Calls and verification

The key is `lowercaseOrganizer:reference`. Use `get_draw(key)` at latest-final
to obtain the round, current cursor, deadline, admitted wallets and skip reasons.

Stable Studionet 61999 with `genlayer-js@2.0.0`.
See [deployment](deployment.json), [live operations](evidence/live.json),
[finalized receipts and state](evidence/verification.json) and
[GenVM lint of the deployed source](evidence/lint-deployed.json).
The live scenario closes a one-seat draw after the first wallet declines and the
second takes the seat. Timeout boundaries are covered by local clock fixtures.

```sh
npm ci
npm test
node examples/usage.mjs
npm run verify
python -m pip install genvm-linter==0.11.0
node scripts/lint-deployed.mjs
```

To deploy and run the chain scenario, use a fresh working copy without the
generated deployment and evidence files, then run `node scripts/deploy.mjs`,
`npm run live`, the deployed-source lint, and `npm run verify`. Keep the
local journal and disposable signers until completion to resume recorded hashes.
