# Final Acceptance — GitHub Release Copy

## Result

**PASS** for the public release copy of EvoCode v1.0.0.

| Check | Result |
|---|---|
| Console five pages | PASS |
| No-key history replay | PASS |
| Product snapshot | PASS (113 calls / 904,430 tokens / US$0.05086502) |
| Real vs Mock labels | PASS |
| Signed authorization tests | 8/8 PASS |
| Historical authorization files | excluded |
| Secret scan (release tree) | PASS |
| Markdown links | 0 missing |
| Start/check/stop | PASS |
| Git history | new single clean history |
| Paid calls | 0 |

## Authorization hardening

The release replaces the old `authorized: true` checks with
`evocode/authorization.py`:

- HMAC signature required;
- nonce + issued_at/expires_at;
- task/model/scope/caps binding;
- atomic `fcntl` consumption state;
- duplicate/expired/mismatched/tampered files rejected;
- `authorized: true` alone rejected;
- V2-P1, V3-P2B, V3-P2C runners updated;
- historical `authorization.json` files excluded.

Offline test command:

```bash
python3 -m unittest tests.security.test_authorization -v
```

## Security notes

- Console binds `127.0.0.1:8010`.
- No write API / no host-shell endpoint.
- Provider/master keys are not in the repository.
- Historical hashed virtual-key identifiers from the development repo are not
  included in this release copy.
- The original development repository still contains that historical artifact;
  do not publish it without redaction.
- Rootful Docker / writable rootfs / open egress / soft LiteLLM budget remain.

## License

Recommended: MIT for EvoCode original code. See `LICENSE` and `NOTICE`; the owner
may choose Apache-2.0. Upstream licenses remain with their projects.
