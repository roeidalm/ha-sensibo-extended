# Capability evidence and verification status

The implementation uses independently written protocol handling. Vendor application code and private captures are not distributed.

| Capability | Evidence / interface | Runtime validation | Status |
| --- | --- | --- | --- |
| Account and device data | Public API v1/v2, `X-Api-Key` header | AirQ account, read only | Implemented |
| Live updates | Documented `/api/v2/stream` SSE protocol | Real `hello` event | Implemented |
| Historical measurements | Documented historicalMeasurements; time/value arrays per metric | Real import and repeat import, zero duplicates | Implemented |
| Event history | Documented events, `days_backwards` parameter | Real account events; actor data excluded from storage | Implemented |
| Filter counters | `filtersCleaning`: seconds, threshold, last cleaning, required flag | Real account values | Implemented |
| Filter reset | Official webapp client uses DELETE cleanFiltersNotification | Local transport contract tests; no real reset performed | Implemented |
| Climate, timer, schedules, calibration, Climate React | Documented API and official webapp static client | Offline contracts and real HA entity setup; no real IR tests | Implemented |
| Remote catalog and alternatives | Native app resources, acModels, remoteAlternatives | Real catalog and alternatives | Implemented |
| Remote profile write | Native app has a remote-setup flow and `/remote` fragment; complete method/body contract not yet observed | No write attempted | **Blocked pending app observation** |
| Physical remote detection | Native app references remoteRecognitionSessions; complete contract not yet observed | No recognition session started | **Blocked pending app observation** |
| Local schedules, thresholds, auto-off, window/presence, coil drying | Independent HA implementation | Restart, override, stale-data, DST and conflict tests | Implemented |
| Energy and costs | Local commanded-on time, optional W/kW sensor or user-entered estimate | Offline tests; measured and estimated totals separated | Implemented |
| Assist | Existing HA conversation agent; no custom rule tools or automatic rule application | Dispatch implementation; requires user's configured agent | Implemented; provider-dependent |
| First-time Wi-Fi / BLE setup | Excluded by agreed scope | — | Out of scope |

## REA evidence

- Installed iOS-on-Mac application: Sensibo 3.8.20 / build 6025.
- Bundle metadata evidence: `ev_c5c9842e6e0a83950b2b9ca441ce46b2663f9c3c09e85e6525b98da523270a31`.
- Native Flutter framework inspection: `ev_9badcee6991f66c91ff1bc02147d515a071663caba6a0f303ec2440c02ec9f50`.
- Official webapp bundle SHA-256: `d01ccc1380d7811f3304d0cb6a451d35e19331bf286da44e9adbe3bee7b63006`.
- REA CLI static application analysis: parent `ev_44f41760751b58043e98a8e7063db3ec683ad62207fe75f2fe9a67de0b4b800f`.
- The MCP worker referred to an old Node executable. Static JavaScript analysis was completed using the installed REA CLI and current runtime. No global configuration was changed.

Static analysis establishes request declarations, not successful cloud writes. The development build refuses remote changes until a verified cloud adapter is supplied. The transaction controller and recovery behavior are tested with offline adapters; those tests do not establish the missing vendor contract.

## Data and subscription boundaries

Only data the authenticated account returns is imported. No entitlement flags, trial flags, subscription checks or device permissions are modified. Local features are independent implementations, not the vendor's proprietary algorithms. Missing measurements remain missing. Runtime is commanded-on time, not compressor runtime. Local rules still require a working cloud connection to send commands.
