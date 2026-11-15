# 0005: Answer key isolated from agent-facing code

**Context.** Agents will be evaluated on root cause analysis; the fault schedule must not leak.
**Decision.** `generate` writes the answer key only to `runs/<name>/key/answer_key.json`. The replay store and
the `Historian` client never read or contain it. The viewer has no fault overlay.
**Consequences.** Evaluate agents with access to the run folder minus `key/`, or to the SQLite store only.
`test_historian_client.py` checks the store has no key content and the client is read-only.
