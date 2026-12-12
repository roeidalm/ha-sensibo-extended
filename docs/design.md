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
