## Why
The signing-key cache is only an optimization, but `EntraIdClient` lets its failures break the login (#16):
- `_fetch_keys` removes and then adds the keys; with a cache shared between workers, two concurrent logins on a cold key make the second `add` raise `ConflictError`.
- With a cache full of live entries, `add` raises `OverflowError` and every login fails although the keys were fetched correctly.
- A cached element of an unexpected type makes `get` raise `TypeCastError`.
All of them reach the router as an internal error.

## What Changes
- A failed cache write (`ConflictError`, `OverflowError`) is logged with a fixed warning and the keys just fetched are used.
- A cached element of an unexpected type is treated as a cache miss.

## Impact
- Affected capability: `oauth-entra-id` (1 modified requirement).
- Affected code: `nexora/oauth/clients/entra_id_client.py`, its tests and the project documents.
- Behaviour change: no cache failure makes a login fail any more.
- Closes #16.
