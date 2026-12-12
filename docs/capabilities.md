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
| Remote profile write | Public client contract: PUT v2/pods/{id}, JSON acModel; native app has the corresponding setup flow | AirQ live HA wizard: alternative profile read back, original restored; no IR test command | Implemented and verified on AirQ |
| Physical remote detection | [Recovered native start/status and cleanup contracts](protocols.md) | One physical signal was received, the profile was confirmed, and the cloud session stopped | Verified live on AirQ |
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

Static analysis establishes request declarations, not successful cloud writes. The transaction controller and recovery behavior are tested with offline adapters. The model-write adapter has also been checked live through the installed HA wizard; physical-signal verification is tracked separately in [validation](validation.md).

The remote model adapter was subsequently implemented from the explicit request in [colin-stubbs/sensibo-stuff/test.sh](https://github.com/colin-stubbs/sensibo-stuff/blob/main/test.sh). It changes the model with a separate PUT before any AC-state command. Physical recognition was subsequently implemented from the recovered native request declarations and verified session start/status. Live profile changes are exercised only through the HA setup wizard.

On 12 December 2026, the installed AirQ wizard selected one suggested alternative, confirmed it with a fresh device read, and restored and confirmed the original profile. No AC-state/IR test was requested. This verifies model selection and recovery, not physical compatibility of the alternative.

## Data and subscription boundaries

Only data the authenticated account returns is imported. No entitlement flags, trial flags, subscription checks or device permissions are modified. Local features are independent implementations, not the vendor's proprietary algorithms. Missing measurements remain missing. Runtime is commanded-on time, not compressor runtime. Local rules still require a working cloud connection to send commands.

Manual matching without a physical handset uses the same verified catalog, profile-write and AC-state contracts. Manufacturer/profile choice is read-only until an explicit test confirmation. The server persists the queue and accepts yes/no only for the tested candidate. A negative answer restores the original before offering another candidate; it never sends another test autonomously. The positive path was subsequently verified live through the HA interface using the original profile: the user confirmed the OFF response, the wizard saved it, and normal HA ON control was also confirmed. Rejection/exhaustion paths remain covered offline; no hardware-compatibility claims are made for alternative profiles.


## Firmware investigation (3.8.20 / build 6025)

The shipped Dart AOT methods `StartProvisioningScreenBloc.checkDeviceVersionAndUpdateFirmware` (0x3ddd68), `._waitForDeviceToUpdateFirmware` (0x3de07c), and `Device.isUpdatingFirmware` (0x34a0d8) initiate a wait and compare reported firmware versions. The API implementation's method inventory and official web client expose firmware reads but no install action. This is negative evidence, not proof that no private vendor endpoint exists. Installation remains unimplemented until an actual supported write contract is established; no write probes or firmware flash were attempted.

## Local alerts and archive

Persistent local alerts and mobile notifications, independent event/measurement backfills, unlimited detailed retention (option 0), and hourly Recorder external statistics were added in beta.10. Imported statistics use a separate `sensibo_extended:*` namespace so that historical data from the preserved official entities cannot be overwritten by an incomplete cloud import. Native entities continue their existing Recorder statistics.
