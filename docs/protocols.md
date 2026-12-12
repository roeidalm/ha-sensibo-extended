# Physical remote recognition protocol

The Python implementation is independent. Vendor code, decompiler output, credentials, account captures and temporary certificates are not distributed.

## Static evidence

Inspected Sensibo iOS-on-Mac 3.8.20, build 6025. `App.framework/App` SHA-256: `7802e1144d3cf069dadfca5bcb76dc219ac8a59d284a535371a553c41127121b`. The existing REA artifact investigation established the bundle identity. When its native provider could not decode this Dart Mach-O, a read-only DAE 0.1.17 analysis matched the embedded Dart 3.13.0 snapshot hash. No application code was executed or patched by that analyzer.

| Operation | Recovered contract | Supporting procedure / constant |
| --- | --- | --- |
| Start | `POST /api/v1/pods/{device}/remote`, with no request data | `SensiboApiImpl.setRemoteWithDevice` at `0x3d1950`; URL builder at `0x3d19ec`; method pool entry `0x1480` is POST |
| Session identity | Read `result.id` from the response | Success closure at `0x3d1a54`, string pool entries `0xaa58` and `0x19b8` |
| Status | `GET /api/v2/pods/{device}/remoteRecognitionSessions/{session}` | API method at `0x3d1e3c`; URL builder at `0x3d1ee4`; method pool entry `0xbf20` is GET |
| Result | `remoteFound` and `isRunning` booleans, `signalCount` integer, optional `startTime` | `RemoteConnectivityResponse.fromJson` at `0x3d213c` |
| Native cleanup | Cancel the local polling timer | `cancelRemoteConnectivityTimer` at `0x1e9a4c`; bloc disposal at `0x643894` |

The native instruction asks for **one** power-button press, aimed at Sensibo's front face. This can also change the actual AC's power state.

The native client constructor at `0x3f3068` sets an explicit content type and `Accept: application/json`. The independent client also declares `Content-Type: application/json` for requests without a body, including recognition start.

Static declarations establish the request contract, not account authorization or successful physical recognition. Live verification is recorded separately in [validation](validation.md). Account and subscription rejections are preserved.

## Recovery decisions

A verified cloud cancellation request was not found in the inspected native cleanup path. The integration therefore does not invent a DELETE endpoint. Cancellation restores the previous profile and retains its recovery record while the known session is running. A background task follows the native one-second polling cadence while learning (duration pool entry `0x938`, used at `0x3d1c18`). Cancelled sessions are checked with a 30-second idle interval. Read failures honor retry backoff, including an uncertain start without a session ID. Recovery resumes after HA restarts and restores again if learning selects a later profile. The success callback at `0x3d23ec` treats `remoteFound` as terminal even when `isRunning` remains true; the integration follows that precedence. It never sends an AC-state test automatically. Local rules cannot send commands during remote setup.

An uncertain start is never replayed. If no session ID was returned, its recovery record remains visible. After a ten-minute local guard period, an administrator can explicitly restore the previous profile and close an unverified recovery record; the interface warns that cloud completion could not be confirmed. This guard period is a local policy, not a claim about Sensibo's server timeout.

A missing signal count remains unknown. Missing status booleans fail the read; they never mean recognition succeeded or stopped. Only a fresh device read confirms the selected profile before it can be retained.

## Observable power tests

The native single-property method at `0x258bf0` uses `/api/v2/pods/{device}/acStates/{property}` with `newValue`; pool entries `0xab50` and `0xab58` identify `reason` and `StateCorrectionByUser`. The independent client already separates reported-state correction from actual commands. The [single-property API](https://support.sensibo.com/api/operations/podsdevice_idacstatesproperty/) documents the PATCH transport.

During live acceptance, Sensibo reported ON while the user observed OFF. After an explicit correction to the user-confirmed physical state, the user confirmed an actual HA ON response; an actual HA OFF response was also confirmed. This observation does not establish the provider’s internal duplicate-command policy. The wizard now requests actual power, explains a mismatch before confirmation, and corrects only that mismatch before sending an observable opposite-power test. Provider success is not treated as physical confirmation.
