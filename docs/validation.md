# Beta validation and limitations

Validated on Home Assistant 2026.12.2 with one existing AirQ device on 12 December 2026.

- Setup reused an existing API key in read-only mode before migration.
- The installed wizard selected a suggested remote profile, verified the selected name with a fresh cloud read, and restored and verified the original. No IR test command was sent; physical compatibility of the alternative is not established.
- Cloud history for one day was imported. Repeated imports update or insert by measurement identity. A longer requested range was unavailable for this account; this error is shown rather than filled with invented data.
- The migration preserved all 17 legacy entity IDs, registry IDs and the original device ID. All four related automations remained byte-for-byte unchanged because their actions already used `climate.*`.
- The original integration is disabled and retained. Private configuration and registry backups are kept on the HA host for rollback.
- Native entities, live SSE, the bundled dashboard and local history were checked after restart. The target exposes 33 entities.
- Offline checks: 51 Python tests, 10 interface tests, Ruff, actionlint and hassfest. Automated tests use fake devices and send no commands to actual ACs.

Physical remote recognition remains unavailable until the native application's session-start, polling and cancellation contracts can be observed. Cloud filter-reset transport is covered by offline contract tests; an actual dirty filter was not marked clean during validation. Local rule behavior is tested for restart recovery, stale inputs, manual override, daylight saving time and command conflicts. A provider-backed Assist session and device models other than AirQ have not been checked live.

API-key and session permissions are respected. Subscription-only cloud features are not unlocked. Local runtime is based on reported AC on-state; it does not measure compressor operation. Energy estimates require the user's power rating, and measured energy requires a selected power sensor.
