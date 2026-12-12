# Beta validation and limitations

Validated on Home Assistant 2026.12.2 with one existing AirQ device on 12 December 2026.

- Setup reused an existing API key in read-only mode before migration. Account reconfiguration subsequently completed through HA’s normal flow, preserving the entry and entities; only session cookies are stored, with no password retained.
- The installed wizard selected a suggested remote profile, verified the selected name with a fresh cloud read, and restored and verified the original. No IR test command was sent; physical compatibility of the alternative is not established.
- Cloud history for one day was imported. Repeated imports update or insert by measurement identity. A longer requested range was unavailable for this account; this error is shown rather than filled with invented data.
- The migration preserved all 17 legacy entity IDs, registry IDs and the original device ID. All four related automations remained byte-for-byte unchanged because their actions already used `climate.*`.
- The original integration is disabled and retained. Private configuration and registry backups are kept on the HA host for rollback.
- Native entities, live SSE, the bundled dashboard and local history were checked after restart. The target exposes 33 entities.
- Offline checks: 65 Python tests, 24 interface tests, Ruff, hassfest and HACS validation. Automated tests use fake devices and send no commands to actual ACs.

Physical remote recognition uses the [recovered native protocol](protocols.md). Session start and live status have been verified through the installed HA wizard with the existing API-key connection. Physical-signal acceptance is in progress. The guided interface is tested for explicit readiness, fresh listening status, command confirmation, a separate user response before saving, duplicate-start prevention, focus retention and panel-only language selection. Cancellation, uncertain responses, expiry, restart recovery and disabled IR tests are covered offline. Cloud filter-reset transport is covered by offline contract tests; an actual dirty filter was not marked clean during validation. Local rule behavior is tested for restart recovery, stale inputs, manual override, daylight saving time and command conflicts. A provider-backed Assist session and device models other than AirQ have not been checked live.

API-key and session permissions are respected. Subscription-only cloud features are not unlocked. Local runtime is based on reported AC on-state; it does not measure compressor operation. Energy estimates require the user's power rating, and measured energy requires a selected power sensor.
