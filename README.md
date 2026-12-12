# Sensibo Extended

A standalone Home Assistant custom integration with a bundled dashboard, local history, filter maintenance and local climate rules.

**Beta status:** account reads, SSE, history import, native entities and local rules are implemented and tested. Remote catalog browsing, profile selection and recovery are implemented; switching to an alternative and restoring the original were verified through the installed HA wizard on AirQ. A live migration preserved all 17 existing entity IDs and the original device ID. **Physical remote recognition is implemented:** its recovered native protocol and live session start/status have been checked; physical recognition and user-observed HA power control were verified on AirQ. No alternative profile's physical IR compatibility has been certified.

![Hebrew dashboard preview with demonstration data](docs/images/dashboard.png)

## Features

- Native climate, temperature, humidity, air quality, calibration, timer, Climate React, filter and firmware-availability entities, based on device capabilities.
- A bundled English/Hebrew dashboard with RTL, mobile layout, history charts, CSV export, filter counters and an energy view.
- Local SQLite history: one year of detailed readings by default; hourly summaries are retained. Re-imports are idempotent. Actor emails and account credentials are excluded from the history database.
- Local schedules, threshold reactions, auto-off, presence/window reactions and fan-only drying after cooling. Manual changes cancel pending sequences. Stale readings suspend rules. An open-window rule prevents competing rules from turning the AC on.
- Separate estimated and measured energy counters. Estimates require an explicitly configured power rating; measurements require a power sensor in W or kW.
- Your existing HA conversation agent for questions and advice. This integration does not register tools that apply its local rules automatically. The conversation agent retains its own existing HA permissions.
- API key setup, reuse of an official Sensibo config entry, or account login. Passwords are used only during login; only session cookies are retained.

Local features do not require a Sensibo subscription. Vendor cloud features remain subject to the account's access. Commands still travel through Sensibo's cloud. Only AirQ has been checked live; other models are discovered by capabilities and remain unverified.

## Installation through HACS

Requires Home Assistant 2026.12 or newer.

Add `https://github.com/roeidalm/ha-sensibo-extended` as a **Custom repository → Integration** in HACS. Select the beta release if HACS asks whether to show prereleases. You can also copy `custom_components/sensibo_extended` into your HA configuration's `custom_components` directory.

1. Download Sensibo Extended from HACS, or copy the component directory manually.
2. Restart Home Assistant and add **Sensibo Extended** under Settings → Devices & services.
3. Choose **Reuse an existing Sensibo connection**, an API key, or account login. Reusing an existing connection defaults to read-only observation; device writes stay blocked until this option is changed.
4. Open **Sensibo Extended** in the sidebar. The existing integration is not changed by setup.

The remote wizard saves the original profile before applying a candidate, refreshes capabilities, and supports restoring the original. Physical recognition opens a preparation step and starts only after you confirm you are beside Sensibo with the remote. The wizard shows when to press the handheld remote, counts received signals and preserves recovery until the session stops. Power tests first ask whether the AC is actually on or off. If Sensibo reports a different state, explicit confirmation corrects the reported state before sending the opposite power command. Saving asks whether the AC actually responded. Manual profile selection is a separate, collapsed option. A missing start response is never replayed.

## Setup without a physical remote

Choose **I don’t have a remote → manufacturer**. You can select a known catalog profile or try the manufacturer’s profiles in order. Catalog names may differ from the model number printed on the AC.

For each candidate, confirm the AC’s actual power state and approve one test. The wizard temporarily applies that profile and sends one opposite-power command. **Yes** saves the tested profile. **No** restores the previous profile and offers the next candidate; it never sends the next test automatically. Exhausting the list, cancellation or a ten-minute idle timeout restores the original profile. Progress survives HA restarts; an uncertain write requires recovery rather than a replay.

## Local rules and history

Rules are created in the dashboard. Cloud schedules and Climate React can coexist; inspect them before creating an overlapping local rule. Pending local timer decisions are saved before a command is sent. An ambiguous command result is reported rather than replayed.

Detailed retention is configurable in the integration's options (0 keeps measurements and operational logs indefinitely). Completed hourly environmental measurements are also published through HA's Recorder external-statistics API under `sensibo_extended:*`, without replacing existing entity statistics. Cloud history and event imports run independently and fall back to the account's accessible window; collection is repeated every 12 hours to recover short outages. Hourly summaries survive raw-data pruning. Numeric sensors also participate in HA Recorder/statistics when Recorder is configured. Available cloud history can be imported from the dashboard or the `import_history` action. Missing historical data is not synthesized.

Energy counters start when this integration is running. AC on-time is based on reported control state and is not a compressor measurement. Estimated and measured counters never share a cumulative total. The dashboard selects the active source and labels it.

## Migration and rollback

Migration is separate from adding the integration. A complete switch is gated on remote setup and installation acceptance tests.

The offline helper `scripts/migrate_official.py` previews a transfer between two entries for the same account. It refuses a transfer if any existing entity is missing from the target. With HA stopped, `--apply --home-assistant-stopped` backs up private registries and transfers the original entity and registry IDs. The official entry is disabled and retained. The helper does not send device commands.

Before applying, review the source account's `sensibo.*` service calls. Entity and device targets remain unchanged; service domains must use equivalent `sensibo_extended.*` actions. Rollback restores the backed-up registries with HA stopped and restarts HA. Backups contain credentials and belong in private storage.

## Development

```sh
python3.14 -m venv .venv
.venv/bin/pip install -r requirements_dev.txt
.venv/bin/pytest -q
.venv/bin/ruff check custom_components tests scripts
npm ci
npm test
```

Tests use local HTTP servers, fake devices and temporary databases. They do not send commands to real devices. `scripts/check_live_readonly.py` is a separate, explicit read-only account check that reads credentials from stdin, never command-line arguments.

See [capability evidence](docs/capabilities.md), [validation and limitations](docs/validation.md), and [dashboard design](docs/design.md). Private artifacts, credentials, source bundles from the vendor and real account captures are excluded from Git and release archives.

---

## עברית

רכיב עצמאי ל־Home Assistant עם דשבורד מובנה בעברית ובאנגלית, היסטוריה מקומית, ניהול מסננים וכללי אקלים מקומיים.

**גרסת בטא:** קריאת החשבון, עדכונים חיים, ייבוא היסטוריה, הישויות והכללים המקומיים מומשו ונבדקו. החלפת פרופיל שלט ושחזור הפרופיל המקורי אומתו מתוך אשף HA מול מכשיר AirQ. במעבר חי נשמרו כל 17 מזהי הישויות ומזהה ההתקן המקורי. **זיהוי שלט פיזי מומש**, כולל מונה אותות, שמירת הפרופיל הקודם ושחזור לאחר ביטול. פתיחת זיהוי ותשאול אומתו מול החשבון; קליטת אות פיזי וזיהוי השלט אומתו, וגם תגובת המזגן לכיבוי ולהפעלה מתוך HA. התאמת IR של פרופיל חלופי למזגן עצמו עדיין לא אושרה.

להתקנה דרך HACS הוסיפו את כתובת המאגר כ־Custom repository מסוג Integration ובחרו בגרסת הבטא. אפשר גם להתקין ידנית. התמונה למעלה מציגה נתוני הדגמה בלבד.

הוספת הרכיב אינה משנה את האינטגרציה הקיימת. בעת ההגדרה אפשר להשתמש במפתח שכבר שמור ב־HA, להזין מפתח API, או להתחבר לחשבון. הסיסמה אינה נשמרת.

בדשבורד אפשר לצפות בנתונים ובהיסטוריה, לייצא CSV, לנהל תחזוקת מסנן, להגדיר הערכת אנרגיה או חיישן חשמל, וליצור כללים מקומיים. מונה מדידה ומונה הערכה נשמרים בנפרד. שינוי ידני מבטל רצפים ממתינים, וכלל חלון פתוח גובר על כללים שמבקשים להפעיל את המזגן.

המידע שזמין לחשבון מיובא ללא שינוי הרשאות או מנוי. שליחת פקודות ממשיכה דרך ענן Sensibo. שיוך ראשוני ל־Wi-Fi אינו כלול בגרסה הזאת.

### הגדרה ללא שלט פיזי

באשף בחרו **״אין לי שלט — בחירת יצרן״**. אפשר לבחור פרופיל מוכר או להשאיר ״לא ידוע״ ולעבור על פרופילי היצרן לפי הסדר. שמות הקטלוג אינם בהכרח מספרי הדגם שעל המזגן.

אחרי אישור נשלחת פקודת בדיקה אחת. ״כן, הגיב כראוי״ שומר את הפרופיל; ״לא הגיב״ משחזר את הפרופיל הקודם ומציע את הבא. כל בדיקה נוספת מחכה ללחיצה שלכם.


### Alerts and firmware

The **Alerts** tab configures a Companion App notification action, thresholds and optional window/presence sensors. Debounced alerts cover filter maintenance, offline/stale data, sustained humidity/CO₂/TVOC, poor temperature progress, continuous operation, rule/import failures, session renewal and firmware availability. Episodes and delivery attempts survive restarts; a failed phone delivery retains the HA notification. These are reminders and estimates, not hardware fault diagnoses, and never issue AC commands.

Firmware remains **availability monitoring only**. Static inspection of the native app's provisioning flow found a wait loop comparing installed and available versions, not an install request; no firmware-write contract is documented in the vendor API. No speculative install endpoint is used. The tested AirQ currently reports SKY40157 for both installed and available firmware.

For the built-in HA intent agent, factual temperature/humidity/status/filter questions can fall back to a clearly labeled local summary without forwarding the factual query to a control agent. Other advice requires the user's configured conversation agent. No settings are applied by the local summary.

### התראות ושמירת היסטוריה

בלשונית **התראות** בחרו את פעולת ההתראה של האייפון, הגדירו ספים והוסיפו חיישני חלון/נוכחות אם יש כאלה. ההתראות נשמרות ב־HA וביומן המקומי, וכוללות מניעת כפילויות והשהיה לתקלות זמניות. הן אינן מכבות או מפעילות את המזגן.

בהגדרות האינטגרציה אפשר לבחור **0 ימים — ללא מחיקה** למדידות וליומן. "ייבוא כל העבר הזמין" מייבא בנפרד מדידות ואירועים לפי הרשאות החשבון. לאחר מכן האיסוף נשמר ב־HA, וסיכומים שעתיים זמינים גם בסטטיסטיקות הרגילות. מידע שהענן אינו מחזיר אינו ניתן לשחזור. התקנה ידנית של קושחה עדיין אינה ממומשת; זמינות העדכון מנוטרת ונשלחת בהתראה.
