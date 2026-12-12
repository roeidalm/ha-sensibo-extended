# Dashboard design

Use HA's existing font, surfaces and theme variables. The only strong visual motif is a climate dial beside a compact room measurement table. Navigation, history, maintenance and configuration use ordinary controls rather than repeated decorative cards.

- Cooling / action accent: `#087f8c`.
- Heating: `#b66a1b`.
- Fallback text: `#192c33`; muted text: `#596b73`.
- Fallback background: `#f5f7f8`; surface: `#ffffff`.
- 23px page title, 20px section titles, 16px form controls, 14px secondary copy; all inherit HA typography.
- Desktop: room selector, tabs, two-column control/information view. Mobile: single column, horizontally scrollable room/tab navigation, at least 44px buttons.
- RTL uses logical CSS properties. No remote fonts, analytics, images or JavaScript dependencies.
- Polling preserves unsaved inputs and focus. A profile selection never sends IR; the separate test button asks for confirmation.

The desktop overview and mobile history were rendered in isolated Chromium through REA with demo data and visually inspected. Numeric units and chart time direction are isolated from RTL text. The installed HA dashboard was also checked against a live AirQ for overview, history, filter data and remote-profile selection/recovery. DOM behavior, unsaved-input preservation, RTL structure and all eight tabs are covered by local tests.

## Guided remote setup

The physical-remote path is the primary entry point, also linked directly from the overview. Manual catalog selection is collapsed beneath it and requires a review before writing a profile. The wizard uses the existing six HA-compatible colors above, inherited typography, a single 700px content column, logical alignment for RTL, 48px minimum action targets and a three-step list: preparation, physical reception and AC response. The steps represent the actual procedure. The active step uses text and underline as well as color.

Listening starts only after the user confirms they are beside Sensibo with the remote. The instruction to press power appears after a fresh, successful listening status. A press acknowledgement only checks reception. Command buttons appear after a profile is confirmed; ON/OFF tests use an explicit inline confirmation, then ask the user whether the AC responded before saving. Recovery also uses inline confirmation rather than a browser dialog.

Reception status is read from HA each second while the wizard is active. An unchanged status does not replace controls, and meaningful updates retain keyboard focus when possible. A local language switch selects Hebrew or English for this panel without changing the HA profile. Native details, buttons, lists, live status and alert semantics are retained.

Power-test preparation asks for the actual AC state. A mismatch with Sensibo’s reported power is explained in the confirmation. After explicit confirmation, the backend corrects reported power only when it differs, then sends the opposite power command under the same per-device lock. A correction failure stops the test; no IR request is replayed. Status polling also discovers attempts started from another client. Selected tabs scroll into view on navigation, and an obsolete focused button yields focus to the next wizard heading.
