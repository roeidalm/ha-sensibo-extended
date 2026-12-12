/* Sensibo Extended. Native web component; no external resources or frontend install. */
export const escapeHtml = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
export const formatValue = (v, digits = 1) =>
  v == null || !Number.isFinite(Number(v))
    ? "—"
    : Number(v).toLocaleString(undefined, { maximumFractionDigits: digits });
export function chartSegments(rows, width = 800, height = 200) {
  const data = rows
    .filter((r) => Number.isFinite(r.ts) && Number.isFinite(r.value))
    .sort((a, b) => a.ts - b.ts);
  if (!data.length) return { paths: [], min: null, max: null };
  const low = Math.min(...data.map((x) => x.value)),
    high = Math.max(...data.map((x) => x.value));
  const start = data[0].ts,
    end = data.at(-1).ts;
  const gaps = data
    .slice(1)
    .map((r, i) => r.ts - data[i].ts)
    .filter((x) => x > 0)
    .sort((a, b) => a - b);
  const cadence = gaps.length ? gaps[Math.floor(gaps.length / 2)] : 60;
  const threshold = Math.max(cadence * 2.5, 180);
  const paths = [];
  let path = "",
    previous = null;
  for (const row of data) {
    const x = 10 + ((row.ts - start) / Math.max(1, end - start)) * (width - 20);
    const y =
      height -
      12 -
      ((row.value - low) / Math.max(0.1, high - low)) * (height - 24);
    if (previous !== null && row.ts - previous > threshold) {
      paths.push(path);
      path = "";
    }
    path += (path ? " L" : "M") + x.toFixed(1) + "," + y.toFixed(1);
    previous = row.ts;
  }
  if (path) paths.push(path);
  return { paths, min: low, max: high, start, end };
}

const words = {
  mode: ["AC mode", "מצב מזגן"],
  title: ["Sensibo Extended", "Sensibo Extended"],
  overview: ["Overview", "סקירה"],
  control: ["Control", "שליטה"],
  history: ["History", "היסטוריה"],
  filters: ["Filters", "מסננים"],
  alerts: ["Alerts", "התראות"],
  energy: ["Energy", "אנרגיה"],
  rules: ["Local rules", "כללים מקומיים"],
  remote: ["Remote setup", "הגדרת שלט"],
  assist: ["Assist", "עוזר חכם"],
  online: ["Connected", "מחובר"],
  offline: ["Disconnected", "מנותק"],
  live: ["Live updates", "עדכונים חיים"],
  poll: ["Checking periodically", "בדיקה תקופתית"],
  loading: ["Loading…", "טוען…"],
  refresh: ["Refresh", "רענון"],
  off: ["Off", "כבוי"],
  on: ["On", "פועל"],
  cool: ["Cool", "קירור"],
  heat: ["Heat", "חימום"],
  fan: ["Fan only", "אוורור"],
  dry: ["Dry", "ייבוש"],
  auto: ["Auto", "אוטומטי"],
  temperature: ["Temperature", "טמפרטורה"],
  humidity: ["Humidity", "לחות"],
  co2: ["CO₂", "פחמן דו־חמצני"],
  tvoc: ["TVOC", "תרכובות אורגניות"],
  feelsLike: ["Feels like", "טמפרטורה מורגשת"],
  pm25: ["PM2.5", "חלקיקים עדינים"],
  iaq: ["Air quality", "איכות אוויר"],
  etoh: ["Ethanol", "אתנול"],
  save: ["Save changes", "שמירת שינויים"],
  cancel: ["Cancel", "ביטול"],
  saved: ["Changes saved", "השינויים נשמרו"],
  error: ["Could not complete the action", "לא ניתן להשלים את הפעולה"],
  choose: ["Choose", "בחירה"],
  noRemote: [
    "I don’t have a remote — choose a manufacturer",
    "אין לי שלט — בחירת יצרן",
  ],
  manualTitle: ["Set up without a physical remote", "הגדרה ללא שלט פיזי"],
  manualIntro: [
    "Choose the AC manufacturer. If you do not know the remote profile, we will try the manufacturer’s profiles one at a time. Each command needs your confirmation.",
    "בחרו את יצרן המזגן. אם אינכם יודעים את פרופיל השלט, נעבור על פרופילי היצרן בזה אחר זה. כל פקודה תישלח רק באישורכם.",
  ],
  manualProfile: ["Remote profile, if known", "פרופיל שלט, אם ידוע"],
  manualAny: [
    "I don’t know — try the manufacturer’s profiles",
    "לא ידוע — ניסיון פרופילי היצרן לפי הסדר",
  ],
  manualProfileNote: [
    "Sensibo may use catalog names instead of the model number printed on your AC. Leave the profile unknown if you do not recognize it.",
    "Sensibo עשוי להציג שמות מהקטלוג במקום מספר הדגם שעל המזגן. אם אינכם מזהים את הפרופיל, השאירו אותו על ״לא ידוע״.",
  ],
  manualNoProfiles: [
    "This manufacturer has no available profiles in the catalog.",
    "לא נמצאו פרופילים זמינים ליצרן הזה בקטלוג.",
  ],
  manualStart: [
    "I’m beside the AC — begin matching",
    "אני ליד המזגן — התחלת התאמה",
  ],
  manualReady: ["Check this remote profile", "בדיקת פרופיל שלט"],
  manualTestIntro: [
    "First tell us the AC’s actual power state. Confirming the test will temporarily select this profile and send one opposite-power command.",
    "בחרו תחילה את מצב המזגן בפועל. אישור הבדיקה יבחר זמנית את הפרופיל הזה וישלח פקודת הפעלה או כיבוי אחת, בהתאם למצב שבחרתם.",
  ],
  manualAttempt: ["Profile", "פרופיל"],
  manualOf: ["of", "מתוך"],
  manualStepBrand: ["Manufacturer", "בחירת יצרן"],
  manualStepTest: ["Send one test", "שליחת בדיקה"],
  manualStepResponse: ["Confirm the response", "אישור התגובה"],
  manualSendOn: [
    "Select this profile and send ON",
    "בחירת הפרופיל ושליחת הפעלה",
  ],
  manualSendOff: [
    "Select this profile and send OFF",
    "בחירת הפרופיל ושליחת כיבוי",
  ],
  manualApplying: [
    "Selecting the profile and sending your test…",
    "בוחר פרופיל ושולח את הבדיקה שאישרתם…",
  ],
  manualWait: [
    "Wait for this test to finish before continuing.",
    "המתינו לסיום הבדיקה הנוכחית לפני שממשיכים.",
  ],
  manualOnSent: [
    "An ON command was sent. Did the AC turn on?",
    "נשלחה פקודת הפעלה. האם המזגן נדלק?",
  ],
  manualOffSent: [
    "An OFF command was sent. Did the AC turn off?",
    "נשלחה פקודת כיבוי. האם המזגן כבה?",
  ],
  manualYes: [
    "Yes, it responded — save this profile",
    "כן, הגיב כראוי — שמירת הפרופיל",
  ],
  manualNo: ["No response — next profile", "לא הגיב — לפרופיל הבא"],
  manualNoLast: ["No response — finish and restore", "לא הגיב — סיום ושחזור"],
  manualResponseNote: [
    "Choose yes only after observing the AC itself. After saving, check temperature and mode controls too. Choosing no restores your previous profile before offering another test.",
    "בחרו ״כן״ רק לאחר שראיתם תגובה במזגן עצמו. אחרי השמירה, בדקו גם טמפרטורה ומצב. בחירת ״לא״ תשחזר את הפרופיל הקודם לפני בדיקה נוספת.",
  ],
  manualExhausted: [
    "No matching profile was confirmed",
    "לא נמצא פרופיל מתאים",
  ],
  manualExhaustedText: [
    "All selected profiles were tried. Your previous profile was restored. You can choose another manufacturer or a specific profile.",
    "כל הפרופילים שנבחרו נבדקו. הפרופיל הקודם שוחזר. אפשר לבחור יצרן אחר או פרופיל מסוים.",
  ],
  manualAnother: [
    "Choose another manufacturer or profile",
    "בחירת יצרן או פרופיל אחרים",
  ],
  manualUncertain: ["This test was not confirmed", "הבדיקה לא אושרה"],
  manualUncertainText: [
    "Do not repeat an uncertain command. Restore your previous profile before starting again.",
    "אין לחזור על פקודה שתוצאתה אינה ידועה. שחזרו את הפרופיל הקודם לפני ניסיון חדש.",
  ],
  noDevices: [
    "Add Sensibo Extended in Settings → Devices & services to get started.",
    "להתחלה, הוסיפו Sensibo Extended דרך הגדרות ← מכשירים ושירותים.",
  ],
  source: ["Source", "מקור"],
  cloud: ["Sensibo", "Sensibo"],
  local: ["Local", "מקומי"],
  estimated: ["Estimated", "הערכה"],
  measured: ["Power sensor", "חיישן חשמל"],
  days: ["Days", "ימים"],
  export: ["Export CSV", "ייצוא CSV"],
  import: ["Import cloud history", "ייבוא היסטוריה מהענן"],
  noHistory: [
    "No readings in this period. Import available history or allow new readings to collect.",
    "אין מדידות בתקופה זו. אפשר לייבא היסטוריה זמינה או להמתין למדידות חדשות.",
  ],
  gap: ["Missing readings are shown as gaps.", "מדידות חסרות מוצגות כפערים."],
  truncated: [
    "The result is limited. Choose a shorter period.",
    "התוצאה מוגבלת. בחרו תקופה קצרה יותר.",
  ],
  events: ["Activity", "יומן פעילות"],
  needsCleaning: ["The AC filter needs cleaning", "מסנן המזגן דורש ניקוי"],
  filterText: [
    "After cleaning the filter, reset its usage counter.",
    "לאחר ניקוי המסנן, אפשר לאפס את מונה השימוש.",
  ],
  reset: ["I cleaned the filter", "ניקיתי את המסנן"],
  resetConfirm: [
    "Reset the filter counter after cleaning?",
    "לאפס את מונה המסנן לאחר הניקוי?",
  ],
  sinceClean: ["Hours since cleaning", "שעות מאז הניקוי"],
  interval: ["Cleaning interval (hours)", "מרווח ניקוי בשעות"],
  lastClean: ["Last cleaned", "ניקוי אחרון"],
  filterUsage: ["Filter usage", "שימוש במסנן"],
  localInterval: ["Local fallback interval (hours)", "מרווח מקומי חלופי בשעות"],
  runtime: ["AC on time", "זמן פקודת הפעלה"],
  runtimeNote: [
    "This tracks commanded AC state, not compressor operation.",
    "הנתון מתאר מצב הפעלה מדווח, ולא את פעולת המדחס.",
  ],
  energyNote: [
    "Choose a power sensor, or enter running power and a tariff to estimate energy and cost.",
    "בחרו חיישן חשמל, או הזינו הספק ותעריף לחישוב הערכת אנרגיה ועלות.",
  ],
  powerSensor: ["Power sensor (W or kW)", "חיישן הספק ב־W או kW"],
  ratedPower: ["Estimated running power (W)", "הספק מוערך בזמן הפעלה בוואט"],
  tariff: ["Price per kWh", "מחיר לקוט״ש"],
  cost: ["Cost", "עלות"],
  usage: ["Energy use", "צריכת אנרגיה"],
  target: ["Target temperature", "טמפרטורת יעד"],
  fanLevel: ["Fan speed", "מהירות מאוורר"],
  swing: ["Vertical swing", "תנועת תריס אנכית"],
  horizontalSwing: ["Horizontal swing", "תנועת תריס אופקית"],
  light: ["AC light", "תאורת המזגן"],
  timer: ["Timer (minutes)", "טיימר בדקות"],
  setTimer: ["Start off timer", "התחלת טיימר כיבוי"],
  cancelTimer: ["Cancel timer", "ביטול טיימר"],
  sync: ["Correct reported power state", "תיקון מצב ההפעלה המדווח"],
  syncNote: [
    "Updates the reported state without sending infrared.",
    "מעדכן את המצב המדווח בלי לשלוח פקודת אינפרה־אדום.",
  ],
  schedule: ["Schedule", "לוח זמנים"],
  threshold: ["Climate reaction", "תגובה לאקלים"],
  auto_off: ["Automatic off", "כיבוי אוטומטי"],
  presence: ["Presence", "נוכחות"],
  window: ["Open window", "חלון פתוח"],
  anti_mold: ["Dry after cooling", "ייבוש לאחר קירור"],
  newRule: ["Add a local rule", "הוספת כלל מקומי"],
  ruleName: ["Rule name", "שם הכלל"],
  kind: ["Rule type", "סוג כלל"],
  minutes: ["Minutes", "דקות"],
  time: ["Local time", "שעה מקומית"],
  weekdays: ["Weekdays (0=Monday, 6=Sunday)", "ימי שבוע (0=שני, 6=ראשון)"],
  metric: ["Measurement", "מדד"],
  low: ["Lower threshold", "סף תחתון"],
  high: ["Upper threshold", "סף עליון"],
  entity: ["Presence or window entity", "ישות נוכחות או חלון"],
  delete: ["Delete", "מחיקה"],
  disable: ["Disable", "השבתה"],
  enable: ["Enable", "הפעלה"],
  noRules: [
    "No local rules yet. Add a rule to automate this room.",
    "עדיין אין כללים מקומיים. הוסיפו כלל כדי להפוך את החדר לאוטומטי.",
  ],
  rulesNote: [
    "Local rules run in Home Assistant. Cloud schedules and Climate React may also be active.",
    "כללים מקומיים רצים ב־Home Assistant. גם לוחות זמנים ו־Climate React בענן עשויים להיות פעילים.",
  ],
  cloudRules: ["Cloud schedules", "לוחות זמנים בענן"],
  cloudReact: ["Cloud Climate React", "Climate React בענן"],
  language: ["עברית", "English"],
  remoteStartTitle: ["Set up AC control", "הגדרת שליטה במזגן"],
  remoteStartText: [
    "Choose physical remote recognition, or match profiles by manufacturer without a handset.",
    "בחרו זיהוי של השלט שבידכם, או התאמה לפי יצרן ללא שלט פיזי.",
  ],
  remotePrepare: ["Set up with my physical remote", "התחלה עם השלט שבידי"],
  remoteReadyTitle: ["Before we start", "לפני שמתחילים"],
  remoteReadyText: [
    "Stand beside Sensibo with the physical remote in your hand. After listening starts, aim at Sensibo’s front face and press power once. The AC may turn on or off.",
    "עמדו ליד מכשיר Sensibo עם השלט הפיזי ביד. לאחר שתתחיל ההאזנה, כוונו אל חזית ה־Sensibo ולחצו פעם אחת על כפתור ההפעלה. המזגן עשוי להידלק או להיכבות.",
  ],
  remoteReady: [
    "I’m beside Sensibo with the remote — start listening",
    "אני ליד Sensibo עם השלט — התחלת האזנה",
  ],
  remoteBack: ["Back", "חזרה"],
  remoteStepReady: ["Get ready", "הכנה"],
  remoteStepSignal: ["Send a signal", "לחיצה על השלט"],
  remoteStepTest: ["Check the AC", "בדיקת המזגן"],
  remotePressTitle: [
    "Now press power on your physical remote once",
    "עכשיו לחצו פעם אחת על ההפעלה בשלט שבידכם",
  ],
  remotePressText: [
    "Aim at the front of Sensibo. Use the physical remote’s power button; you do not need to send a command from this screen.",
    "כוונו אל חזית מכשיר Sensibo. לחצו על כפתור ההפעלה בשלט הפיזי שבידכם. אין צורך לשלוח פקודה מהמסך הזה.",
  ],
  remotePressed: [
    "I pressed power on the physical remote",
    "לחצתי על ההפעלה בשלט הפיזי",
  ],
  remoteStartingText: [
    "Wait for Sensibo to confirm it is listening. This screen will tell you when to press the physical remote.",
    "המתינו לאישור ש־Sensibo מאזין. המסך יגיד לכם מתי ללחוץ על השלט הפיזי.",
  ],
  remoteStatusUnavailable: [
    "Reception status is unavailable. Wait before pressing the remote.",
    "מצב הקליטה אינו זמין כרגע. המתינו לפני לחיצה על השלט.",
  ],
  remoteWaitTitle: ["Checking what Sensibo received", "בודק מה ה־Sensibo קלט"],
  remoteWaitText: [
    "Do not press again yet. Reception updates automatically. If the count stays at zero, no signal has been confirmed.",
    "אין ללחוץ שוב כרגע. הקליטה מתעדכנת אוטומטית. אם המונה נשאר על אפס, עדיין לא אושרה קליטה של אות.",
  ],
  remoteFoundTitle: ["Your remote was identified", "השלט זוהה"],
  remoteFoundText: [
    "Sensibo selected this profile. Next, check that the AC responds to commands from Home Assistant.",
    "Sensibo בחר את הפרופיל הזה. כעת בדקו שהמזגן מגיב לפקודות מתוך Home Assistant.",
  ],
  remoteCandidate: ["Selected profile", "הפרופיל שנבחר"],
  remoteActualQuestion: [
    "Is the AC actually on or off right now?",
    "המזגן עצמו כרגע פועל או כבוי?",
  ],
  remoteActualOn: [
    "The AC is on — test turning it off",
    "המזגן פועל — בדיקת כיבוי",
  ],
  remoteActualOff: [
    "The AC is off — test turning it on",
    "המזגן כבוי — בדיקת הפעלה",
  ],
  remoteSyncTestText: [
    "Sensibo’s reported state differs from what you selected. Confirming will correct the reported state first, then send the real test command.",
    "החיווי ב־Sensibo שונה מהמצב שבחרתם. באישור, החיווי יסונכרן תחילה ואז תישלח פקודת הבדיקה האמיתית.",
  ],
  remoteSyncOn: ["Correct the state and send ON", "סנכרון המצב ושליחת הפעלה"],
  remoteSyncOff: ["Correct the state and send OFF", "סנכרון המצב ושליחת כיבוי"],
  remoteTestText: [
    "These buttons send real commands to the AC. Choose a test, confirm it, then check the AC’s actual response.",
    "הכפתורים האלה שולחים פקודה אמיתית למזגן. בחרו בדיקה, אשרו את השליחה ובדקו את תגובת המזגן עצמו.",
  ],
  remoteTestOn: ["Test: turn the AC on", "בדיקה: הפעלת המזגן"],
  remoteTestOff: ["Test: turn the AC off", "בדיקה: כיבוי המזגן"],
  remoteSendOn: ["Send ON to the AC now", "שליחת פקודת הפעלה למזגן עכשיו"],
  remoteSendOff: ["Send OFF to the AC now", "שליחת פקודת כיבוי למזגן עכשיו"],
  remoteConfirmOn: [
    "This will turn the AC on using its current settings.",
    "הפקודה תפעיל את המזגן עם ההגדרות הנוכחיות.",
  ],
  remoteConfirmOff: ["This will turn the AC off.", "הפקודה תכבה את המזגן."],
  remoteResponse: [
    "Did the AC respond as expected?",
    "המזגן הגיב כפי שציפיתם?",
  ],
  remoteKeep: [
    "Yes, the AC responded — save this remote",
    "כן, המזגן הגיב — שמירת השלט",
  ],
  remoteRestore: ["Restore my previous remote", "שחזור השלט הקודם שלי"],
  remoteManual: [
    "Choose a brand or profile manually",
    "בחירת יצרן או פרופיל באופן ידני",
  ],
  remoteManualText: [
    "Use this only if you want to choose the AC’s profile yourself. This is separate from physical remote recognition.",
    "כאן אפשר לבחור בעצמכם את פרופיל המזגן. האפשרות הזאת נפרדת מזיהוי השלט הפיזי.",
  ],
  remoteChooseProfile: ["Review this profile", "סקירת הפרופיל הזה"],
  remoteApplyTitle: [
    "Use this profile temporarily?",
    "להחיל את הפרופיל הזה לניסיון?",
  ],
  remoteApplyText: [
    "This changes the profile Sensibo uses. It does not send an infrared command or identify your physical remote. You can restore the previous profile.",
    "הפעולה תשנה את הפרופיל שבו Sensibo משתמש. היא אינה שולחת פקודת אינפרה־אדום ואינה מזהה את השלט הפיזי. אפשר לשחזר את הפרופיל הקודם.",
  ],
  remoteApply: ["Use this profile temporarily", "החלת הפרופיל לניסיון"],
  remoteManualActive: [
    "A manual profile is selected",
    "נבחר פרופיל באופן ידני",
  ],
  remoteManualActiveText: [
    "This profile was selected manually. Physical remote recognition has not run in this attempt.",
    "הפרופיל הזה נבחר ידנית. בניסיון הזה לא בוצע זיהוי של השלט הפיזי.",
  ],
  remoteRecoveryTitle: [
    "The previous attempt needs closing",
    "צריך לסגור את הניסיון הקודם",
  ],
  remoteRecoveryText: [
    "Restore your previous profile before starting again. Sensibo has not confirmed that its listening session stopped; closing recovery does not send an AC command.",
    "לפני ניסיון חדש, שחזרו את הפרופיל הקודם. Sensibo עדיין לא אישר שההאזנה הסתיימה. סגירת השחזור אינה שולחת פקודה למזגן.",
  ],
  remoteRecoveryConfirm: [
    "Restore the previous profile and close this attempt",
    "שחזור הפרופיל הקודם וסגירת הניסיון",
  ],
  remoteRecoveryReview: ["Close the previous attempt", "סגירת הניסיון הקודם"],
  remoteOpen: ["Set up or check AC control", "הגדרה או בדיקה של השליטה במזגן"],
  remoteCommandSent: [
    "Command sent. Check the AC’s response.",
    "הפקודה נשלחה. בדקו את תגובת המזגן.",
  ],
  currentRemote: ["Current remote profile", "פרופיל השלט הנוכחי"],
  remoteIntro: [
    "Choose a brand or a suggested alternative. Test only when you are near the AC. Cancel restores the previous profile.",
    "בחרו יצרן או חלופה מומלצת. בדקו כשאתם ליד המזגן. ביטול ישחזר את הפרופיל הקודם.",
  ],
  brand: ["AC brand", "יצרן המזגן"],
  profile: ["Remote profile", "פרופיל שלט"],
  alternatives: ["Suggested alternatives", "חלופות מומלצות"],
  tryProfile: ["Review this profile", "סקירת הפרופיל הזה"],
  sendTest: ["Send an off command to test", "שליחת פקודת כיבוי לבדיקה"],
  testConfirm: [
    "This will send a real OFF command to the AC. Continue?",
    "תישלח פקודת כיבוי אמיתית למזגן. להמשיך?",
  ],
  keepRemote: ["This profile works — keep it", "הפרופיל עובד — שמירה"],
  restoreRemote: ["Restore previous profile", "שחזור הפרופיל הקודם"],
  detect: ["Detect my physical remote", "זיהוי השלט הפיזי"],
  detectionUnavailable: [
    "Physical remote recognition is not available in this beta. Choose a brand or a suggested profile.",
    "זיהוי שלט פיזי אינו זמין בגרסת הבטא הזאת. אפשר לבחור יצרן או פרופיל מומלץ.",
  ],
  detectInstruction: [
    "Point your physical remote at Sensibo and press the power button once. This may turn the AC on or off.",
    "כוונו את השלט הפיזי אל Sensibo ולחצו פעם אחת על כפתור ההפעלה. הלחיצה עשויה להדליק או לכבות את המזגן.",
  ],
  closeRecovery: ["Restore and close recovery", "שחזור וסגירת רשומת השחזור"],
  closeRecoveryConfirm: [
    "Sensibo could not confirm that recognition stopped. Stop using the physical remote. Restore the previous profile and close this recovery record?",
    "Sensibo לא אישר שהזיהוי הסתיים. הפסיקו להשתמש בשלט הפיזי. לשחזר את הפרופיל הקודם ולסגור את רשומת השחזור?",
  ],
  detectionStatus: ["Remote recognition", "זיהוי שלט"],
  detectionSignals: ["Signals received", "אותות שנקלטו"],
  detectionStarting: ["Starting recognition…", "פותח זיהוי…"],
  detectionListening: ["Listening for your remote", "ממתין לאות מהשלט"],
  detectionFound: [
    "Remote detected — review the selected profile",
    "השלט זוהה — בדקו את הפרופיל שנבחר",
  ],
  detectionFailed: [
    "No remote was identified. Restore the previous profile before trying again.",
    "לא זוהה שלט. שחזרו את הפרופיל הקודם לפני ניסיון נוסף.",
  ],
  detectionUncertain: [
    "The start was not confirmed. Do not start another recognition; restore the previous profile.",
    "פתיחת הזיהוי לא אושרה. אין להתחיל זיהוי נוסף; שחזרו את הפרופיל הקודם.",
  ],
  detectionCancelling: [
    "Restoring the previous profile and waiting for recognition to stop…",
    "משחזר את הפרופיל הקודם וממתין לסיום הזיהוי…",
  ],
  detectionCancelNote: [
    "Sensibo may select a profile while listening. Cancellation keeps recovery active until recognition stops.",
    "Sensibo עשוי לבחור פרופיל בזמן ההאזנה. ביטול ישמור את אפשרות השחזור עד לסיום הזיהוי.",
  ],
  checkDetection: ["Check detection", "בדיקת הזיהוי"],
  testing: ["Temporary profile active", "פרופיל זמני פעיל"],
  question: [
    "Ask about this room or saving energy",
    "שאלה על החדר או על חיסכון באנרגיה",
  ],
  ask: ["Ask Assist", "שליחה ל־Assist"],
  assistNote: [
    "Uses your configured Home Assistant conversation agent. Recommendations are shown as text; rules are changed only using their controls.",
    "משתמש בסוכן השיחה המוגדר ב־Home Assistant. ההמלצות מוצגות כטקסט; שינוי כללים נעשה רק דרך מסכי ההגדרה.",
  ],
  agent: ["Conversation agent (optional)", "סוכן שיחה, לא חובה"],
};
Object.assign(words, {
  runtime_hours: ["AC on time", "זמן פקודת הפעלה"],
  energy_kwh: ["Estimated energy", "אנרגיה מוערכת"],
  measured_energy_kwh: ["Measured energy", "אנרגיה נמדדת"],
});
const css = `
:host{display:block;height:100%;overflow:auto;color:var(--primary-text-color,#192c33);background:var(--primary-background-color,#f5f7f8);font:var(--ha-font-body-m-font,16px/1.5 var(--paper-font-body1_-_font-family,Arial,sans-serif));--accent:#087f8c;--muted:var(--secondary-text-color,#596b73);--line:var(--divider-color,#dbe3e6);--surface:var(--card-background-color,#fff)}
*{box-sizing:border-box}button,input,select,textarea{font:inherit;color:inherit}button,select,input,textarea{border:1px solid var(--line);border-radius:8px;background:var(--surface);padding:10px 13px}button{cursor:pointer;min-height:44px;transition:background .12s}button:hover{background:var(--secondary-background-color,#edf4f5)}button:disabled{opacity:.5;cursor:wait}button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid var(--accent);outline-offset:2px}.primary{background:var(--accent);color:white;border-color:var(--accent)}.primary:hover{background:#096b76}.danger{color:var(--error-color,#b24c33)}.quiet{background:transparent;border-color:transparent}.shell{max-width:1240px;margin:auto;padding:28px 34px 70px}.top{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:24px}.top h1{font-size:23px;font-weight:600;margin:0}.status{color:var(--muted);font-size:13px;display:flex;align-items:center;gap:7px}.dot{width:7px;height:7px;border-radius:50%;background:var(--accent)}.dot.offline{background:#b24c33}.rooms{display:flex;gap:10px;overflow:auto;margin-bottom:24px}.room{min-width:180px;text-align:start;display:grid;grid-template-columns:1fr auto;gap:6px 20px;padding:14px 18px;border-radius:12px}.room.active{border:2px solid var(--accent);padding:13px 17px}.room .room-name{font-weight:600}.room .reading{font-size:24px;grid-row:span 2;align-self:center}.room small{color:var(--muted)}.tabs{display:flex;gap:5px;border-bottom:1px solid var(--line);overflow:auto;margin-bottom:30px}.tabs button{border:0;border-radius:0;background:transparent;white-space:nowrap;padding:12px 16px;border-bottom:3px solid transparent}.tabs button[aria-selected=true]{border-color:var(--accent);color:var(--accent);font-weight:600}.layout{display:grid;grid-template-columns:minmax(260px,1fr) minmax(320px,1.2fr);gap:40px}.section{margin-bottom:30px}.section h2,h2{font-size:20px;margin:0 0 18px;font-weight:600}.muted,.hint{color:var(--muted)}.hint{font-size:14px;max-width:70ch;margin:8px 0 18px}.dial{width:230px;height:230px;margin:12px auto 25px;border:9px solid var(--line);border-top-color:var(--accent);border-inline-end-color:var(--accent);border-radius:50%;display:flex;flex-direction:column;align-items:center;justify-content:center}.dial.heat{border-top-color:#b66a1b;border-inline-end-color:#b66a1b}.dial .degree{font-size:62px;font-weight:400;line-height:1.15}.dial small{color:var(--muted)}.dial .degree small{font-size:30px}.stepper{display:flex;justify-content:center;gap:14px;align-items:center}.stepper button{width:54px;font-size:24px}.power{display:flex;gap:10px;justify-content:center;margin-bottom:22px}.modes{display:flex;flex-wrap:wrap;gap:7px;justify-content:center}.modes .selected{border-color:var(--accent);color:var(--accent)}.readings{display:grid;grid-template-columns:1fr 1fr;column-gap:24px}.measure{padding:16px 0;border-bottom:1px solid var(--line);display:flex;flex-direction:column;gap:5px}.measure span{color:var(--muted);font-size:14px}.measure strong{font-size:26px;font-weight:500}.measure small{font-size:14px;font-weight:400;color:var(--muted)}.banner{padding:15px 18px;background:var(--secondary-background-color,#edf4f5);border-inline-start:4px solid var(--accent);margin-bottom:24px;border-radius:0 8px 8px 0}.banner.warn{border-color:#b66a1b}.banner p{margin:5px 0 10px}.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin-bottom:22px}label{display:flex;flex-direction:column;gap:6px;margin-bottom:16px;font-size:14px}label input,label select,label textarea{width:100%;font-size:16px}form{max-width:650px}textarea{min-height:100px;resize:vertical}.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:0 18px}.actions{display:flex;gap:10px;flex-wrap:wrap}.chart{width:100%;height:230px;overflow:visible;display:block}.chart path{stroke:var(--accent);stroke-width:2;fill:none;vector-effect:non-scaling-stroke}.chart-frame{border-block:1px solid var(--line);padding:20px 0;margin:12px 0}.chart-range{direction:ltr;display:flex;justify-content:space-between;color:var(--muted);font-size:13px}.empty{padding:40px 16px;color:var(--muted);text-align:center}.activity{display:grid;gap:0}.event,.rule-row{padding:16px 0;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:18px}.event small,.rule-row small{color:var(--muted);display:block}.event code{font:inherit;font-size:13px;overflow-wrap:anywhere}.rule-row .actions{flex-shrink:0;align-items:center}.rule-row.off{opacity:.65}.stat-list{margin:0 0 25px}.stat-list div{display:flex;justify-content:space-between;gap:30px;padding:14px 0;border-bottom:1px solid var(--line)}.stat-list dt{color:var(--muted)}.stat-list dd{margin:0;font-weight:600}.progress{height:8px;overflow:hidden;border-radius:5px;background:var(--line);margin:18px 0 25px}.progress span{display:block;height:100%;background:var(--accent)}.profile-list{display:flex;flex-wrap:wrap;gap:8px;margin:15px 0 25px}.toast{position:fixed;bottom:28px;inset-inline:24px;max-width:700px;margin:auto;background:var(--primary-text-color,#192c33);color:var(--primary-background-color,#fff);padding:14px 20px;border-radius:8px;z-index:10;white-space:pre-wrap}.answer{white-space:pre-wrap;max-width:75ch;padding:20px 0}.native-settings{display:flex;gap:10px;flex-wrap:wrap;margin-top:28px}a{color:var(--accent)}.switch-row{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:15px 0;border-bottom:1px solid var(--line)}
.remote-wizard{max-width:700px;padding:24px;border:1px solid var(--line);border-inline-start:5px solid var(--accent);background:var(--surface);margin-bottom:20px}.remote-wizard h2{font-size:24px;line-height:1.4;margin:18px 0 12px}.remote-wizard p{max-width:60ch;line-height:1.7}.remote-wizard .actions{margin-block:20px}.remote-wizard button{min-height:48px;white-space:normal;text-align:start}.remote-steps{display:flex;gap:16px;list-style-position:inside;padding:0;margin:0 0 24px;color:var(--muted);font-size:14px;flex-wrap:wrap}.remote-steps li[aria-current=step]{color:var(--primary-text-color,#192c33);font-weight:700;text-decoration:underline;text-underline-offset:6px}.remote-reception{display:flex;align-items:center;gap:18px;padding-block:18px;border-block:1px solid var(--line);margin-block:24px}.remote-reception strong{font-size:32px}.remote-confirm{border:2px solid var(--accent);padding:16px}.remote-response{margin-block:24px}.remote-manual{max-width:700px;border-top:1px solid var(--line);margin-top:30px;padding-top:14px}.remote-manual summary{cursor:pointer;padding:12px 0;min-height:48px}.remote-manual summary:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
@media(max-width:760px){.remote-wizard{padding:18px}.remote-wizard .actions{flex-direction:column}.remote-wizard .actions button{width:100%}.remote-wizard h2{font-size:21px}.shell{padding:18px 16px 70px}.top h1{font-size:20px}.top{align-items:start}.layout{grid-template-columns:1fr;gap:30px}.tabs{margin-inline:-16px;padding-inline:5px}.tabs button{padding:12px}.room{min-width:155px}.dial{width:210px;height:210px}.form-grid{grid-template-columns:1fr}.rule-row{flex-direction:column;gap:10px}.toolbar label{flex:1;min-width:130px}.status{font-size:11px}.chart{height:190px}}@media(prefers-reduced-motion:reduce){*{transition:none!important}}`;

export class SensiboExtendedPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.tab = "overview";
    this.entries = [];
    this.selected = null;
    this.isAdmin = false;
    this.editing = false;
    this.busy = false;
    this.days = 7;
    this.metric = "temperature";
    this.hist = null;
    this.remoteData = null;
    this.remoteChoice = "";
    this.brand = "";
    this.remoteManual = false;
    this.manualBrand = "";
    this.manualProfile = "";
    this.manualTestConfirm = null;
    this.answer = "";
    this.remotePreparing = false;
    this.remotePressed = false;
    this.remoteTestPending = null;
    this.remoteTestSent = false;
    try {
      this.languageOverride = localStorage.getItem("sensibo_extended_language");
    } catch {}
  }
  set hass(value) {
    this._hass = value;
    this.he = (
      this.languageOverride ||
      value?.language ||
      value?.locale?.language ||
      ""
    ).startsWith("he");
    if (this.isConnected && !this.started) {
      this.started = true;
      this.load();
    }
  }
  get hass() {
    return this._hass;
  }
  connectedCallback() {
    this.shadowRoot.addEventListener("click", (e) => this.click(e));
    this.shadowRoot.addEventListener("submit", (e) => this.submit(e));
    this.shadowRoot.addEventListener("input", () => {
      this.editing = true;
    });
    this.shadowRoot.addEventListener("change", (e) => this.change(e));
    this.interval = setInterval(() => this.load(true), 10000);
    this.remoteInterval = setInterval(() => {
      if (this.remoteData?.transaction?.detection) this.remoteStatusLoad();
    }, 1000);
    if (this.hass && !this.started) {
      this.started = true;
      this.load();
    }
    this.render();
  }
  disconnectedCallback() {
    clearInterval(this.interval);
    clearInterval(this.remoteInterval);
    clearTimeout(this.toastTimer);
  }
  t(key) {
    return words[key]?.[this.he ? 1 : 0] || key;
  }
  stateValue(key, value) {
    if (key === "fanLevel") {
      const levels = {
        low: ["Low", "נמוכה"],
        medium: ["Medium", "בינונית"],
        high: ["High", "גבוהה"],
        auto: ["Auto", "אוטומטי"],
        quiet: ["Quiet", "שקטה"],
        strong: ["Strong", "חזקה"],
      };
      return levels[value]?.[this.he ? 1 : 0] || value;
    }
    return typeof value === "boolean"
      ? this.t(value ? "on" : "off")
      : this.t(value);
  }
  h(value) {
    return escapeHtml(value);
  }
  get pair() {
    for (const entry of this.entries) {
      const device = entry.devices.find((d) => d.id === this.selected);
      if (device) return { entry, device };
    }
    return null;
  }
  async load(poll = false) {
    if (!this.hass || this.fetching) return;
    this.fetching = true;
    try {
      const data = await this.hass.callWS({ type: "sensibo_extended/entries" });
      this.entries = data.entries;
      this.isAdmin = data.is_admin;
      this.selected ||= this.entries[0]?.devices[0]?.id;
      if (poll && this.tab === "remote" && this.remoteData && !this.busy) {
        await this.remoteStatusLoad();
      } else if (
        !poll ||
        (!this.editing && !this.busy && !this.remoteData?.transaction)
      )
        this.render();
    } catch (e) {
      if (!poll) this.toast(e.message || this.t("error"));
    } finally {
      this.fetching = false;
    }
  }
  async req(operation, data = {}, deviceId = this.selected) {
    const pair = this.pair;
    if (!pair) throw new Error(this.t("noDevices"));
    return this.hass.callWS({
      type: "sensibo_extended/request",
      entry_id: pair.entry.entry_id,
      device_id: deviceId,
      operation,
      data,
    });
  }
  toast(message) {
    this.shadowRoot.querySelector(".toast")?.remove();
    const el = document.createElement("div");
    el.className = "toast";
    el.setAttribute("role", "status");
    el.textContent = String(message);
    this.shadowRoot.append(el);
    clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => el.remove(), 7000);
  }
  async action(operation, data = {}) {
    if (this.busy) return;
    this.busy = true;
    const remote = operation.startsWith("remote_");
    this.remoteOperation = remote ? operation : null;
    if (remote) {
      this.remoteError = "";
      this.render();
    }
    const busyButtons = [
      ...this.shadowRoot.querySelectorAll(
        "button[data-op],button[data-action],button[data-profile],button[type=submit]",
      ),
    ].filter((b) => !b.disabled);
    busyButtons.forEach((b) => (b.disabled = true));
    try {
      const result = await this.req(operation, data);
      this.editing = false;
      await this.load();
      if (result?.error) throw new Error(result.error);
      if (!remote) this.toast(this.t("saved"));
      return result;
    } catch (e) {
      if (remote) this.remoteError = e.message || this.t("error");
      this.toast(e.message || this.t("error"));
      throw e;
    } finally {
      this.busy = false;
      this.remoteOperation = null;
      busyButtons.forEach((b) => {
        if (b.isConnected) b.disabled = false;
      });
      if (remote) await this.remoteLoad();
    }
  }
  label(key, input) {
    return `<label>${this.h(this.t(key))}${input}</label>`;
  }
  input(name, value = "", type = "text", extra = "") {
    return `<input name="${this.h(name)}" type="${type}" value="${this.h(value)}" ${extra}>`;
  }
  options(values, selected, translate = false) {
    return values
      .map(
        (v) =>
          `<option value="${this.h(v)}" ${v === selected ? "selected" : ""}>${this.h(translate ? this.t(v) : v)}</option>`,
      )
      .join("");
  }
  fmtTime(ts) {
    return ts
      ? new Intl.DateTimeFormat(this.he ? "he-IL" : "en-GB", {
          dateStyle: "medium",
          timeStyle: "short",
          timeZone: this.hass?.config?.time_zone,
        }).format(new Date(ts * 1000))
      : "—";
  }
  render() {
    const focusAction = this.shadowRoot.activeElement?.dataset?.action;
    const manualOpen = this.shadowRoot.querySelector(".remote-manual")?.open;
    const pair = this.pair;
    const tabs = [
      "overview",
      "control",
      "history",
      "filters",
      "energy",
      "rules",
      "remote",
      "assist",
      "alerts",
    ];
    this.shadowRoot.innerHTML = `<style>${css}</style><main class="shell" dir="${this.he ? "rtl" : "ltr"}"><header class="top"><h1>${this.h(this.t("title"))}</h1><div class="status"><button class="quiet" data-action="language" lang="${this.he ? "en" : "he"}">${this.t("language")}</button><span class="dot ${pair?.device.online ? "" : "offline"}"></span>${this.h(pair ? this.t(pair.entry.stream_connected ? "live" : "poll") : this.t("loading"))}<button class="quiet" data-action="refresh" aria-label="${this.h(this.t("refresh"))}">↻</button></div></header><div class="rooms" aria-label="${this.he ? "מכשירים" : "Devices"}">${this.entries
      .flatMap((e) => e.devices)
      .map(
        (d) =>
          `<button class="room ${d.id === this.selected ? "active" : ""}" data-device="${this.h(d.id)}"><span class="room-name">${this.h(d.name)}</span><span class="reading">${formatValue(d.measurements.temperature)}°</span><small>${this.h(this.t(d.online ? (d.ac_state.on ? "on" : "off") : "offline"))}</small></button>`,
      )
      .join("")}</div>${
      pair
        ? `<nav class="tabs" role="tablist">${tabs
            .filter(
              (t) =>
                this.isAdmin ||
                !["rules", "remote", "assist", "alerts"].includes(t),
            )
            .map(
              (t) =>
                `<button role="tab" aria-selected="${this.tab === t}" data-tab="${t}">${this.h(this.t(t))}</button>`,
            )
            .join(
              "",
            )}</nav>${pair.entry.read_only ? `<aside class="banner">${this.he ? "החיבור פועל במצב צפייה. שינוי הגדרות ושליחת פקודות מושבתים." : "This connection is in observation mode. Settings changes and device commands are disabled."}</aside>` : ""}<div role="tabpanel">${this.content(pair.device, pair.entry)}</div>`
        : `<p class="empty">${this.h(this.t("noDevices"))}</p>`
    }</main>`;
    this.renderedRemoteSignature = this.remoteSignature(
      this.remoteData?.transaction,
    );
    if (manualOpen && this.shadowRoot.querySelector(".remote-manual"))
      this.shadowRoot.querySelector(".remote-manual").open = true;
    if (focusAction) {
      const button = [
        ...this.shadowRoot.querySelectorAll("[data-action]"),
      ].find((b) => b.dataset.action === focusAction && !b.disabled);
      if (button) button.focus({ preventScroll: true });
      else if (this.tab === "remote")
        this.shadowRoot
          .querySelector("#remote-heading")
          ?.focus({ preventScroll: true });
    }
  }
  content(d, entry) {
    switch (this.tab) {
      case "overview":
        return this.overview(d);
      case "control":
        return this.controls(d);
      case "history":
        return this.historyView();
      case "filters":
        return this.filtersView(d);
      case "energy":
        return this.energyView(d);
      case "rules":
        return this.rulesView(d, entry);
      case "remote":
        return this.remoteView(d);
      case "assist":
        return this.assistView(d);
      case "alerts":
        return this.alertsView(d, entry);
    }
    return "";
  }
  maintenance(d) {
    return d.filter.required
      ? `<aside class="banner warn"><strong>${this.h(this.t("needsCleaning"))}</strong><p>${this.h(this.t("filterText"))}</p><button data-tab="filters">${this.h(this.t("filters"))}</button></aside>`
      : "";
  }
  overview(d) {
    return `${this.maintenance(d)}${this.isAdmin ? `<p><button data-tab="remote">${this.h(this.t("remoteOpen"))}</button></p>` : ""}<div class="layout"><section>${this.climate(d)}</section><section><h2>${this.h(d.name)}</h2><div class="readings">${[
      "temperature",
      "humidity",
      "co2",
      "tvoc",
      "feelsLike",
      "pm25",
      "etoh",
      "iaq",
    ]
      .filter((k) => d.measurements[k] != null)
      .map(
        (k) =>
          `<div class="measure"><span>${this.h(this.t(k))}</span><strong><bdi dir="ltr">${formatValue(d.measurements[k])} <small>${this.h({ temperature: "°C", humidity: "%", co2: "ppm", tvoc: "ppb", feelsLike: "°C", pm25: "µg/m³", etoh: "ppm" }[k] || "")}</small></bdi></strong></div>`,
      )
      .join(
        "",
      )}</div><p class="hint">${this.fmtTime(d.measurement_time)}</p><dl class="stat-list"><div><dt>${this.h(this.t("currentRemote"))}</dt><dd>${this.h(d.remote_flavor || "—")}</dd></div><div><dt>${this.h(this.t("runtime"))}</dt><dd>${formatValue((d.local.runtime_seconds || 0) / 3600)} h</dd></div></dl><p class="hint">${this.h(this.t("runtimeNote"))}</p></section></div>`;
  }
  climate(d) {
    const state = d.ac_state;
    return `<div class="dial ${state.mode === "heat" ? "heat" : ""}"><small>${this.h(this.t("target"))}</small><div class="degree">${formatValue(state.targetTemperature, 0)}<small>°${this.h(state.temperatureUnit || "C")}</small></div><small>${this.h(this.t(state.on ? state.mode : "off"))}</small></div><div class="stepper"><button data-action="temperature" data-direction="-1" aria-label="${this.he ? "הורדת טמפרטורה" : "Decrease temperature"}">−</button><button class="${state.on ? "primary" : ""}" data-op="power">${this.h(this.t(state.on ? "off" : "on"))}</button><button data-action="temperature" data-direction="1" aria-label="${this.he ? "העלאת טמפרטורה" : "Increase temperature"}">+</button></div><div class="modes" style="margin-top:20px">${Object.keys(
      d.capabilities.modes || {},
    )
      .map(
        (m) =>
          `<button data-mode="${this.h(m)}" class="${state.on && state.mode === m ? "selected" : ""}">${this.h(this.t(m))}</button>`,
      )
      .join("")}</div>`;
  }
  controls(d) {
    const state = d.ac_state,
      cap = d.capabilities.modes?.[state.mode] || {};
    return `<div class="layout"><section>${this.climate(d)}</section><section><form data-form="controls"><div class="form-grid">${Object.entries(
      {
        fanLevel: cap.fanLevels,
        swing: cap.swing,
        horizontalSwing: cap.horizontalSwing,
        light: cap.light,
      },
    )
      .filter(([, v]) => v?.length)
      .map(([k, v]) =>
        this.label(
          k,
          `<select name="${k}">${this.options(v, state[k])}</select>`,
        ),
      )
      .join(
        "",
      )}</div><button class="primary" type="submit">${this.h(this.t("save"))}</button></form><hr style="border:0;border-top:1px solid var(--line);margin:28px 0"><form data-form="timer">${this.label("timer", this.input("minutes", 30, "number", 'min="1" max="1440" required'))}<div class="actions"><button type="submit">${this.h(this.t("setTimer"))}</button>${d.timer ? `<button type="button" data-action="cancel-timer">${this.h(this.t("cancelTimer"))}</button>` : ""}</div></form><p class="hint">${this.h(this.t("syncNote"))}</p><button data-action="assume">${this.h(this.t("sync"))}</button><div class="native-settings"><a href="/config/integrations/integration/sensibo_extended">${this.he ? "כיול והגדרות המכשיר" : "Calibration and device settings"}</a></div></section></div>`;
  }
  historyView() {
    const metrics = [
      "temperature",
      "humidity",
      "co2",
      "tvoc",
      "feelsLike",
      "pm25",
      "etoh",
      "iaq",
      "runtime_hours",
      "energy_kwh",
      "measured_energy_kwh",
    ];
    let body = `<div class="toolbar">${this.label("days", `<select data-select="days">${this.options([1, 7, 30, 90, 365].map(String), String(this.days))}</select>`)}${this.label("metric", `<select data-select="metric">${this.options(metrics, this.metric, true)}</select>`)}<button data-action="export">${this.h(this.t("export"))}</button>${this.isAdmin ? `<button data-action="import">${this.h(this.t("import"))}</button><button data-action="import-all">${this.he ? "ייבוא כל העבר הזמין" : "Import all available history"}</button>` : ""}</div>`;
    const imported = this.pair.entry.import;
    const archive = imported?.archives?.[this.pair.device.id];
    if (archive)
      body += `<p class="hint">${this.he ? "ארכיון מקומי ב־HA החל מ־" : "Local HA archive since "}${this.fmtTime(archive.first_sample)} · ${this.h(archive.samples)} ${this.he ? "דגימות" : "samples"} · ${this.h(archive.events)} ${this.he ? "אירועים" : "events"}. ${archive.retention_days === 0 ? (this.he ? "שמירה ללא מחיקה." : "Retained indefinitely.") : ""}</p>`;
    if (
      Object.values(
        this.pair.entry.full_import?.sources || imported?.sources || {},
      ).some((s) => s.limited)
    )
      body += `<p class="banner">${this.he ? "יובא כל מה שהחשבון מאפשר. נתונים ישנים יותר שהענן אינו מחזיר אינם זמינים; איסוף מקומי ממשיך ב־HA." : "Imported within the account's available access. Older data not returned by the cloud is unavailable; local HA collection continues."}</p>`;
    if (imported?.running)
      body += `<p role="status">${this.h(this.t("loading"))}</p>`;
    else if (imported?.error)
      body += `<p class="banner warn" role="status">${this.h(imported.error)} ${this.he ? "אפשר לנסות טווח קצר יותר לפי הרשאות החשבון." : "Try a shorter range within your account's access."}</p>`;
    else if (imported?.last_import)
      body += `<p class="hint">${this.he ? "ייבוא אחרון" : "Last import"}: ${this.fmtTime(imported.last_import)} · ${this.h(imported.samples)} ${this.he ? "דגימות חדשות או מעודכנות" : "new or updated samples"}</p>`;
    if (!this.hist)
      return body + `<p class="empty">${this.h(this.t("loading"))}</p>`;
    const rows = this.hist.measurements.filter((r) => r.metric === this.metric),
      chart = chartSegments(rows);
    body += rows.length
      ? `<div class="chart-frame"><div class="chart-range"><span>${formatValue(chart.max)}</span><span>${this.h(this.t(this.metric))}</span></div><svg class="chart" viewBox="0 0 800 200" preserveAspectRatio="none" role="img" aria-label="${this.h(this.t(this.metric))}">${chart.paths.map((p) => `<path d="${p}"></path>`).join("")}</svg><div class="chart-range"><span>${this.fmtTime(chart.start)}</span><span>${this.fmtTime(chart.end)}</span></div></div><p class="hint">${this.h(this.t("gap"))}</p>`
      : `<p class="empty">${this.h(this.t("noHistory"))}</p>`;
    if (this.hist.truncated)
      body += `<p class="banner warn">${this.h(this.t("truncated"))}</p>`;
    return (
      body +
      `<h2>${this.h(this.t("events"))}</h2><div class="activity">${this.hist.events
        .map(
          (e) =>
            `<div class="event"><div><strong>${this.h(this.eventName(e))}</strong><small>${this.h(e.source)}</small>${
              e.details?.acState
                ? `<code>${this.h(
                    Object.entries(e.details.acState)
                      .filter(
                        ([k, v]) =>
                          [
                            "on",
                            "mode",
                            "targetTemperature",
                            "temperatureUnit",
                            "fanLevel",
                            "swing",
                            "horizontalSwing",
                            "light",
                          ].includes(k) &&
                          ["boolean", "number", "string"].includes(typeof v),
                      )
                      .map(([k, v]) => `${this.t(k)}: ${this.stateValue(k, v)}`)
                      .join(" · "),
                  )}</code>`
                : ""
            }</div><small>${this.fmtTime(e.ts)}</small></div>`,
        )
        .join("")}</div>`
    );
  }
  eventName(e) {
    return (
      {
        1000000: this.he ? "שינוי מצב מזגן" : "AC state changed",
        1010000: this.he ? "החלפת שלט" : "Remote changed",
        command: this.he ? "פקודה נשלחה" : "Command sent",
        state_changed: this.he ? "שינוי חיצוני" : "External change",
        filter_reset: this.he ? "מונה המסנן אופס" : "Filter counter reset",
        command_failed: this.he ? "הפקודה לא אושרה" : "Command not confirmed",
      }[e.kind] || e.kind
    );
  }
  alertsView(d, entry) {
    const a = {
      enabled: true,
      language: this.he ? "he" : "en",
      performance_minutes: 30,
      long_run_hours: 6,
      humidity_limit: 70,
      co2_limit: 1200,
      tvoc_limit: 500,
      ...d.local.alerts,
    };
    const labels = {
      notify_service: ["Phone notification action", "פעולת ההתראה לטלפון"],
      performance_minutes: [
        "Check temperature progress after (minutes)",
        "בדיקת התקדמות הטמפרטורה לאחר דקות",
      ],
      long_run_hours: [
        "Continuous operation reminder (hours)",
        "תזכורת פעולה רצופה לאחר שעות",
      ],
      humidity_limit: ["Humidity threshold (%)", "סף לחות (%)"],
      co2_limit: ["CO₂ threshold (ppm)", "סף CO₂ (ppm)"],
      tvoc_limit: ["TVOC threshold (ppb)", "סף TVOC (ppb)"],
      window_entity: ["Window sensor (optional)", "חיישן חלון (אופציונלי)"],
      presence_entity: [
        "Presence sensor (optional)",
        "חיישן נוכחות (אופציונלי)",
      ],
    };
    const label = (key, input) =>
      `<label>${this.h(labels[key][this.he ? 1 : 0])}${input}</label>`;
    const target = a.notify_service || "";
    const targets = [...new Set(["", target, ...(this.notifyTargets || [])])];
    const active = Object.entries(entry.alerts?.[d.id] || {}).filter(
      ([, e]) => e.active,
    );
    return `<h2>${this.h(this.t("alerts"))}</h2><p class="hint">${this.he ? "התראות על מסנן, ניתוק, נתונים חסרים, קושחה, פעולה ממושכת, התקדמות חימום/קירור, לחות ואיכות אוויר. חיישני חלון ונוכחות הם לבחירתך. ההתראות אינן מפעילות או מכבות את המזגן." : "Filter, connectivity, stale data, firmware, long runs, temperature progress, humidity and air quality alerts. Window and presence sensors are optional. Alerts do not control the AC."}</p><form data-form="alerts"><label>${this.he ? "התראות פעילות" : "Alerts enabled"}<select name="enabled"><option value="true" ${a.enabled ? "selected" : ""}>${this.h(this.t("on"))}</option><option value="false" ${!a.enabled ? "selected" : ""}>${this.h(this.t("off"))}</option></select></label>${label("notify_service", `<select name="notify_service">${targets.map((t) => `<option value="${this.h(t)}" ${target === t ? "selected" : ""}>${this.h(t || (this.he ? "התראות ב־HA בלבד" : "HA notifications only"))}</option>`).join("")}</select>`)}<div class="form-grid">${["performance_minutes", "long_run_hours", "humidity_limit", "co2_limit", "tvoc_limit"].map((k) => label(k, this.input(k, a[k], "number", 'min="1" required'))).join("")}${["window_entity", "presence_entity"].map((k) => label(k, this.input(k, a[k] || "", "text"))).join("")}</div><button class="primary" type="submit">${this.h(this.t("save"))}</button></form><p><button data-action="test-alert" ${!target || this.busy ? "disabled" : ""}>${this.he ? "שליחת התראת בדיקה" : "Send test notification"}</button></p><h2>${this.he ? "התראות פעילות" : "Active alerts"}</h2>${active.length ? active.map(([kind, e]) => `<p>${this.h(kind)} · ${this.fmtTime(e.since)}${e.delivery_error ? ` · ${this.he ? "שליחה לטלפון נכשלה; ההתראה נשמרה ב־HA" : "Phone delivery failed; retained in HA"}` : ""}</p>`).join("") : `<p class="hint">${this.he ? "אין התראות פעילות" : "No active alerts"}</p>`}<h2>${this.he ? "קושחה" : "Firmware"}</h2><p><bdi>${this.h(d.firmware || "—")} → ${this.h(d.available_firmware || d.firmware || "—")}</bdi></p><p class="hint">${this.he ? "בדיקת זמינות ומעקב מקומיים. עדיין לא אומתה פעולת התקנה ב־Sensibo; אין כפתור התקנה שאינו פועל." : "Local availability monitoring. A Sensibo installation action has not been verified."}</p><button data-action="refresh">${this.h(this.t("refresh"))}</button>`;
  }
  filtersView(d) {
    const f = d.filter;
    return `${this.maintenance(d)}<div class="layout"><section><h2>${this.h(this.t("filterUsage"))}</h2><div class="progress"><span style="width:${Math.max(0, Math.min(100, f.percent || 0))}%"></span></div><dl class="stat-list">${[
      ["sinceClean", formatValue(f.hours) + " h"],
      ["interval", formatValue(f.threshold_hours) + " h"],
      ["lastClean", this.fmtTime(f.last_cleaned)],
      ["source", this.t(f.source === "sensibo" ? "cloud" : "estimated")],
    ]
      .map(
        ([k, v]) =>
          `<div><dt>${this.h(this.t(k))}</dt><dd>${this.h(v)}</dd></div>`,
      )
      .join(
        "",
      )}</dl>${this.isAdmin ? `<button class="primary" data-action="reset-filter">${this.h(this.t("reset"))}</button>` : ""}</section><section>${this.isAdmin ? `<form data-form="filter">${this.label("localInterval", this.input("filter_hours", d.local.filter_hours ?? "", "number", 'min="1" max="100000" required'))}<p class="hint">${this.he ? "המרווח המקומי משמש כשנתוני המסנן אינם זמינים בענן." : "The local interval is used when cloud filter data is unavailable."}</p><button type="submit">${this.h(this.t("save"))}</button></form>` : ""}</section></div>`;
  }
  energyView(d) {
    const local = {
      ...d.local,
      energy_kwh: d.local.power_entity
        ? d.local.measured_energy_kwh
        : d.local.energy_kwh,
    };
    return `<div class="layout"><section><h2>${this.h(this.t("usage"))}</h2><dl class="stat-list"><div><dt>${this.h(this.t("usage"))}</dt><dd>${formatValue(local.energy_kwh, 3)} kWh</dd></div><div><dt>${this.h(this.t("cost"))}</dt><dd>${local.energy_kwh != null && local.tariff != null ? formatValue(local.energy_kwh * local.tariff, 2) : "—"} ${this.h(this.hass?.config?.currency || "")}</dd></div><div><dt>${this.h(this.t("source"))}</dt><dd>${this.h(this.t(local.power_entity ? "measured" : "estimated"))}</dd></div><div><dt>${this.h(this.t("runtime"))}</dt><dd>${formatValue((local.runtime_seconds || 0) / 3600)} h</dd></div></dl><p class="hint">${this.h(this.t("runtimeNote"))}</p></section><section><p class="hint">${this.h(this.t("energyNote"))}</p>${this.isAdmin ? `<form data-form="energy">${this.label("powerSensor", this.input("power_entity", local.power_entity || "", "text", 'placeholder="sensor.ac_power"'))}${this.label("ratedPower", this.input("rated_watts", local.rated_watts ?? "", "number", 'min="0" max="100000"'))}${this.label("tariff", this.input("tariff", local.tariff ?? "", "number", 'min="0" max="10000" step="0.001"'))}<button type="submit" class="primary">${this.h(this.t("save"))}</button></form>` : ""}</section></div>`;
  }
  rulesView(d, entry) {
    const rules = entry.rules.filter((r) => r.device_id === d.id);
    const kind = this.ruleKind || "schedule";
    return `<p class="hint">${this.h(this.t("rulesNote"))}</p>${d.schedules.length || d.cloud_react?.enabled ? `<aside class="banner warn">${this.h(this.t("cloudRules"))}: ${d.schedules.length} · ${this.h(this.t("cloudReact"))}: ${this.h(this.t(d.cloud_react?.enabled ? "on" : "off"))}</aside>` : ""}<div class="section">${rules.length ? rules.map((r) => `<div class="rule-row ${r.enabled ? "" : "off"}"><div><strong>${this.h(r.name)}</strong><small>${this.h(this.t(r.kind))} ${r.time ? this.h(r.time) : r.minutes ? formatValue(r.minutes) + " " + this.h(this.t("minutes")) : ""}</small>${entry.rule_errors?.[r.id] ? `<small class="danger">${this.h(entry.rule_errors[r.id])}</small>` : ""}</div><div class="actions"><button data-toggle-rule="${this.h(r.id)}">${this.h(this.t(r.enabled ? "disable" : "enable"))}</button><button class="quiet danger" data-delete-rule="${this.h(r.id)}">${this.h(this.t("delete"))}</button></div></div>`).join("") : `<p>${this.h(this.t("noRules"))}</p>`}</div><h2>${this.h(this.t("newRule"))}</h2><form data-form="rule">${this.label("ruleName", this.input("name", "", "text", 'required maxlength="100"'))}${this.label("kind", `<select data-select="rule-kind" name="kind">${this.options(["schedule", "threshold", "auto_off", "presence", "window", "anti_mold"], kind, true)}</select>`)}<div class="form-grid">${kind === "schedule" ? this.label("time", this.input("time", "08:00", "time", "required")) + this.label("weekdays", this.input("weekdays", "0,1,2,3,4,5,6")) : ""}${kind === "threshold" ? this.label("metric", `<select name="metric">${this.options(["temperature", "humidity", "feelsLike", "co2", "tvoc"], "temperature", true)}</select>`) + this.label("low", this.input("low", 20, "number", 'step="any" required')) + this.label("high", this.input("high", 26, "number", 'step="any" required')) : ""}${["auto_off", "anti_mold"].includes(kind) ? this.label("minutes", this.input("minutes", kind === "anti_mold" ? 10 : 30, "number", 'min="1" max="1440" required')) : ""}${["presence", "window"].includes(kind) ? this.label("entity", this.input("entity_id", "", "text", 'required placeholder="binary_sensor.window"')) : ""}${["schedule", "presence"].includes(kind) ? this.label("mode", `<select name="mode"><option value="on">${this.h(this.t("on"))}</option>${this.options(["off", ...Object.keys(d.capabilities.modes || {})], "", true)}</select>`) : ""}</div><button type="submit" class="primary">${this.h(this.t("save"))}</button></form>`;
  }
  remoteSteps(step) {
    return `<ol class="remote-steps" aria-label="${this.he ? "שלבי הגדרת השלט" : "Remote setup steps"}">${((this.remoteData?.transaction ? !!this.remoteData.transaction.manual : this.remoteManual) ? ["manualStepBrand", "manualStepTest", "manualStepResponse"] : ["remoteStepReady", "remoteStepSignal", "remoteStepTest"]).map((key, i) => `<li ${i === step ? 'aria-current="step"' : ""}>${this.h(this.t(key))}</li>`).join("")}</ol>`;
  }
  remoteView(d) {
    const r = this.remoteData;
    const busy = this.busy || this.pair?.entry.read_only ? "disabled" : "";
    const button = (action, key, primary = false) =>
      `<button data-action="${action}" class="${primary ? "primary" : ""}" ${busy}>${this.h(this.t(key))}</button>`;
    const section = (title, text, body, step = 0) =>
      `<section class="remote-wizard" aria-labelledby="remote-heading">${this.remoteSteps(step)}<h2 id="remote-heading" tabindex="-1" aria-live="polite">${this.h(this.t(title))}</h2><p>${this.h(this.t(text))}</p>${body}</section>`;
    const current = `<p class="hint">${this.h(this.t("currentRemote"))}: <bdi>${this.h(d.remote_flavor || "—")}</bdi></p>`;
    const error = this.remoteError
      ? `<p class="banner danger" role="alert">${this.h(this.remoteError)}</p>`
      : "";
    if (!r)
      return `<h2>${this.h(this.t("remoteStartTitle"))}</h2><p>${this.h(this.t("loading"))}</p>`;
    if (r.transaction?.manual || (this.remoteManual && !r.transaction))
      return error + this.manualRemoteView(d, r, button, section) + current;
    if (this.remoteOperation === "remote_detect_start")
      return (
        section(
          "detectionStarting",
          "remoteStartingText",
          `<p role="status">${this.h(this.t("loading"))}</p>`,
          1,
        ) + current
      );
    const tx = r.transaction;
    if (tx) {
      const detection = tx.detection;
      if (
        detection &&
        (tx.cancel_requested ||
          Date.now() / 1000 >= tx.expires ||
          ["failed", "uncertain", "cancelling"].includes(detection.state))
      ) {
        const expired = Date.now() / 1000 >= tx.expires;
        const closing = this.remoteRecoveryConfirm && expired;
        return (
          error +
          section(
            "remoteRecoveryTitle",
            "remoteRecoveryText",
            closing
              ? `<div class="remote-confirm"><p>${this.h(this.t("closeRecoveryConfirm"))}</p><div class="actions">${button("remote-recover-confirm", "remoteRecoveryConfirm", true)}${button("remote-back", "remoteBack")}</div></div>`
              : `<div class="actions">${expired ? button("remote-recover", "remoteRecoveryReview", true) : button("remote-cancel", "remoteRestore", true)}</div>`,
          ) +
          current
        );
      }
      if (detection && detection.state !== "found") {
        const pressed = this.remotePressed;
        const listening =
          detection.is_running === true &&
          !detection.error &&
          !this.remoteStatusError &&
          detection.polled_at &&
          Date.now() / 1000 - detection.polled_at < 10;
        return (
          error +
          section(
            pressed
              ? "remoteWaitTitle"
              : listening
                ? "remotePressTitle"
                : "detectionStarting",
            pressed
              ? "remoteWaitText"
              : listening
                ? "remotePressText"
                : "remoteStartingText",
            `${detection.error || this.remoteStatusError ? `<p role="alert">${this.h(this.t("remoteStatusUnavailable"))}</p>` : ""}<div class="remote-reception" role="status" aria-live="polite"><span>${this.h(this.t("detectionSignals"))}</span><strong>${detection.signal_count == null ? "—" : this.h(detection.signal_count)}</strong></div><div class="actions">${pressed || !listening ? "" : button("remote-pressed", "remotePressed", true)}${button("remote-cancel", "remoteRestore")}</div>`,
            1,
          ) +
          current
        );
      }
      const ready =
        !!tx.candidate &&
        !tx.cancel_requested &&
        (!detection || detection.state === "found");
      const candidate = `<p>${this.h(this.t("remoteCandidate"))}: <strong><bdi>${this.h(tx.candidate || tx.original)}</bdi></strong></p>`;
      let testing = "";
      if (ready) {
        testing = `<p>${this.h(this.t("remoteTestText"))}</p>`;
        if (this.remoteTestPending !== null) {
          const sync = this.remoteActualPower !== d.ac_state.on;
          testing += `<div class="remote-confirm" role="group" aria-label="${this.h(this.t("remoteStepTest"))}"><p>${this.h(this.t(this.remoteTestPending ? "remoteConfirmOn" : "remoteConfirmOff"))}</p>${sync ? `<p>${this.h(this.t("remoteSyncTestText"))}</p>` : ""}<div class="actions">${button("remote-test-confirm", this.remoteTestPending ? (sync ? "remoteSyncOn" : "remoteSendOn") : sync ? "remoteSyncOff" : "remoteSendOff", true)}${button("remote-test-back", "cancel")}</div></div>`;
        } else {
          testing += `<h3>${this.h(this.t("remoteActualQuestion"))}</h3><div class="actions">${button("remote-actual-on", "remoteActualOn")}${button("remote-actual-off", "remoteActualOff")}</div>`;
        }
        if (this.remoteTestSent)
          testing += `<div class="remote-response" role="status"><p>${this.h(this.t("remoteCommandSent"))}</p><h3>${this.h(this.t("remoteResponse"))}</h3>${button("remote-commit", "remoteKeep", true)}</div>`;
      }
      return (
        error +
        section(
          detection ? "remoteFoundTitle" : "remoteManualActive",
          detection ? "remoteFoundText" : "remoteManualActiveText",
          candidate +
            testing +
            `<p>${button("remote-cancel", "remoteRestore")}</p>`,
          2,
        ) +
        current
      );
    }
    if (this.pendingProfile)
      return (
        error +
        section(
          "remoteApplyTitle",
          "remoteApplyText",
          `<p><strong><bdi>${this.h(this.pendingProfile)}</bdi></strong></p><div class="actions">${button("remote-profile-confirm", "remoteApply", true)}${button("remote-back", "remoteBack")}</div>`,
        ) +
        current
      );
    if (this.remotePreparing)
      return (
        error +
        section(
          "remoteReadyTitle",
          "remoteReadyText",
          `<div class="actions">${button("detect-ready", "remoteReady", true)}${button("manual-open", "noRemote")}${button("remote-back", "remoteBack")}</div>`,
        ) +
        current
      );
    const profiles = this.brand ? r.catalog.brands?.[this.brand] || [] : [];
    const startButton = `<button class="primary" data-action="detect" ${r.supports_detection && !this.busy && !this.pair?.entry.read_only ? "" : "disabled"}>${this.h(this.t("remotePrepare"))}</button>`;
    return (
      error +
      section(
        "remoteStartTitle",
        "remoteStartText",
        `<div class="actions">${startButton}${button("manual-open", "noRemote")}</div>` +
          (r.supports_detection
            ? ""
            : `<p class="hint">${this.h(this.t("detectionUnavailable"))}</p>`),
      ) +
      current +
      `<details class="remote-manual"><summary>${this.h(this.t("remoteManual"))}</summary><p class="hint">${this.h(this.t("remoteManualText"))}</p><h3>${this.h(this.t("alternatives"))}</h3><div class="profile-list">${r.alternatives.map((a) => `<button data-profile="${this.h(a.name)}">${this.h(a.name)}</button>`).join("")}</div><form data-form="remote">${this.label("brand", `<select data-select="brand"><option value="">${this.h(this.t("choose"))}</option>${this.options(Object.keys(r.catalog.brands || {}).sort(), this.brand)}</select>`)}${this.label("profile", `<select name="profile" required><option value="">${this.h(this.t("choose"))}</option>${this.options(profiles, this.remoteChoice)}</select>`)}<button type="submit">${this.h(this.t("remoteChooseProfile"))}</button></form></details>`
    );
  }
  manualRemoteView(d, r, button, section) {
    const tx = r.transaction,
      m = tx?.manual;
    if (!m) {
      const profiles = this.manualBrand
        ? r.catalog.brands?.[this.manualBrand] || []
        : [];
      return section(
        "manualTitle",
        "manualIntro",
        `<form data-form="manual-remote">${this.label(
          "brand",
          `<select name="manual_brand" data-select="manual-brand" required><option value="">${this.h(this.t("choose"))}</option>${this.options(
            Object.keys(r.catalog.brands || {})
              .filter(Boolean)
              .sort(),
            this.manualBrand,
          )}</select>`,
        )}${this.label("manualProfile", `<select name="manual_profile" data-select="manual-profile" ${profiles.length ? "" : "disabled"}><option value="">${this.h(this.t("manualAny"))}</option>${this.options(profiles, this.manualProfile)}</select>`)}<p class="hint">${this.h(this.t(this.manualBrand && !profiles.length ? "manualNoProfiles" : "manualProfileNote"))}</p><button class="primary" type="submit" ${profiles.length && !this.busy && !this.pair?.entry.read_only ? "" : "disabled"}>${this.h(this.t("manualStart"))}</button></form>${button("remote-back", "remoteBack")}`,
      );
    }
    const profile = m.profiles[m.index];
    const progress = `<p class="hint">${this.h(m.brand)} · ${this.h(this.t("manualAttempt"))} ${m.index + 1} ${this.h(this.t("manualOf"))} ${m.profiles.length}</p><p><strong><bdi>${this.h(profile)}</bdi></strong></p>`;
    const restore = `<p>${button("remote-cancel", "remoteRestore")}</p>`;
    if (m.stage === "exhausted")
      return section(
        "manualExhausted",
        "manualExhaustedText",
        `<div class="actions">${button("manual-another", "manualAnother", true)}${button("remote-cancel", "remoteRestore")}</div>`,
        2,
      );
    if (m.stage === "uncertain")
      return section(
        "manualUncertain",
        "manualUncertainText",
        progress + restore,
        2,
      );
    if (["applying", "testing", "restoring"].includes(m.stage))
      return section(
        "manualApplying",
        "manualWait",
        progress + `<p role="status">${this.h(this.t("loading"))}</p>`,
        1,
      );
    if (m.stage === "awaiting_response") {
      return section(
        "remoteResponse",
        m.last_test_on ? "manualOnSent" : "manualOffSent",
        progress +
          `<p>${this.h(this.t("manualResponseNote"))}</p><div class="actions">${button("manual-yes", "manualYes", true)}${button("manual-no", m.index + 1 < m.profiles.length ? "manualNo" : "manualNoLast")}</div>` +
          restore,
        2,
      );
    }
    const pending = this.manualTestConfirm;
    const confirmed = pending?.setup_id === m.id && pending?.index === m.index;
    let controls;
    if (confirmed) {
      const on = !pending.actual_on;
      controls = `<div class="remote-confirm"><p>${this.h(this.t(on ? "remoteConfirmOn" : "remoteConfirmOff"))}</p>${pending.actual_on !== d.ac_state.on ? `<p>${this.h(this.t("remoteSyncTestText"))}</p>` : ""}<div class="actions">${button("manual-test-confirm", on ? "manualSendOn" : "manualSendOff", true)}${button("manual-test-back", "cancel")}</div></div>`;
    } else
      controls = `<h3>${this.h(this.t("remoteActualQuestion"))}</h3><div class="actions">${button("remote-actual-on", "remoteActualOn")}${button("remote-actual-off", "remoteActualOff")}</div>`;
    return section(
      "manualReady",
      "manualTestIntro",
      progress + controls + restore,
      1,
    );
  }
  remoteSignature(tx) {
    const d = tx?.detection || {};
    return JSON.stringify([
      tx?.original,
      tx?.candidate,
      tx?.expires,
      !!tx?.cancel_requested,
      d.state,
      d.signal_count,
      d.is_running,
      d.error,
      tx?.manual?.id,
      tx?.manual?.index,
      tx?.manual?.stage,
      tx?.manual?.last_test_on,
      !!d.polled_at && Date.now() / 1000 - d.polled_at < 10,
      tx && Date.now() / 1000 >= tx.expires,
    ]);
  }
  async remoteStatusLoad() {
    if (
      this.tab !== "remote" ||
      !this.remoteData ||
      this.busy ||
      this.remotePolling
    )
      return;
    this.remotePolling = true;
    const selected = this.selected;
    try {
      const status = await this.req("remote_status");
      if (selected !== this.selected || !this.remoteData) return;
      const changed =
        this.renderedRemoteSignature !==
        this.remoteSignature(status.transaction);
      this.remoteData.transaction = status.transaction;
      const recovered = this.remoteStatusError;
      this.remoteStatusError = false;
      if (changed || recovered) this.render();
    } catch {
      if (!this.remoteStatusError) {
        this.remoteStatusError = true;
        this.render();
      }
      /* Retain the last known transaction; a failed read does not stop listening. */
    } finally {
      this.remotePolling = false;
    }
  }
  assistView(d) {
    return `<p class="hint">${this.h(this.t("assistNote"))}</p><form data-form="assist">${this.label("question", `<textarea name="question" required maxlength="2000">${this.h(this.assistQuestion || "")}</textarea>`)}<button class="primary" type="submit">${this.h(this.t("ask"))}</button></form><div class="answer" role="status">${this.h(this.answer)}</div><form data-form="agent">${this.label("agent", this.input("agent_id", d.local.agent_id || "", "text", 'placeholder="conversation.home_assistant"'))}<button type="submit">${this.h(this.t("save"))}</button></form>`;
  }
  async historyLoad() {
    const now = Date.now() / 1000;
    try {
      this.hist = await this.req("history", {
        start: now - this.days * 86400,
        end: now + 1,
        metric: this.metric,
      });
      this.editing = false;
      this.render();
    } catch (e) {
      this.toast(e.message || this.t("error"));
    }
  }
  async remoteLoad() {
    try {
      this.remoteData = await this.req("remotes");
      this.render();
    } catch (e) {
      this.toast(e.message || this.t("error"));
    }
  }
  async click(event) {
    const button = event.target.closest("button");
    if (!button || button.disabled || (this.busy && button.dataset.device))
      return;
    try {
      if (button.dataset.device) {
        this.selected = button.dataset.device;
        this.hist = null;
        this.remoteData = null;
        this.remotePreparing = false;
        this.remotePressed = false;
        this.remoteTestSent = false;
        this.remoteTestPending = null;
        this.remoteManual = false;
        this.manualTestConfirm = null;
        this.pendingProfile = null;
        this.editing = false;
        this.render();
        if (this.tab === "history") await this.historyLoad();
        if (this.tab === "remote") await this.remoteLoad();
        if (this.tab === "alerts") {
          const result = await this.req("alert_options");
          this.notifyTargets = result.targets;
          this.render();
        }
        return;
      }
      if (button.dataset.tab) {
        this.tab = button.dataset.tab;
        this.editing = false;
        this.render();
        if (this.tab === "history") await this.historyLoad();
        if (this.tab === "remote") await this.remoteLoad();
        this.shadowRoot
          .querySelector('[role="tab"][aria-selected="true"]')
          ?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
        return;
      }
      if (button.dataset.mode) {
        await this.action("set_state", {
          state: { on: true, mode: button.dataset.mode },
        });
        return;
      }
      if (button.dataset.profile) {
        this.pendingProfile = button.dataset.profile;
        this.remotePreparing = false;
        this.render();
        return;
      }
      if (button.dataset.toggleRule) {
        const rule = this.pair.entry.rules.find(
          (r) => r.id === button.dataset.toggleRule,
        );
        await this.action("rule_save", { ...rule, enabled: !rule.enabled });
        return;
      }
      if (button.dataset.deleteRule) {
        await this.action("rule_delete", {
          rule_id: button.dataset.deleteRule,
        });
        return;
      }
      if (button.dataset.op === "power") {
        await this.action("set_state", {
          state: { on: !this.pair.device.ac_state.on },
        });
        return;
      }
      switch (button.dataset.action) {
        case "language":
          this.languageOverride = this.he ? "en" : "he";
          this.he = this.languageOverride === "he";
          try {
            localStorage.setItem(
              "sensibo_extended_language",
              this.languageOverride,
            );
          } catch {}
          this.render();
          break;
        case "refresh":
          this.editing = false;
          await this.action("refresh");
          break;
        case "temperature": {
          const d = this.pair.device,
            state = d.ac_state;
          const values =
            d.capabilities.modes?.[state.mode]?.temperatures?.[
              state.temperatureUnit || "C"
            ]?.values || [];
          const sorted = [...values].sort((a, b) => a - b);
          let i = sorted.indexOf(state.targetTemperature);
          if (i < 0) i = 0;
          const value =
            sorted[
              Math.max(
                0,
                Math.min(
                  sorted.length - 1,
                  i + Number(button.dataset.direction),
                ),
              )
            ];
          if (value != null)
            await this.action("set_state", {
              state: { targetTemperature: value },
            });
          break;
        }
        case "cancel-timer":
          await this.action("timer", { minutes: null });
          break;
        case "assume":
          if (confirm(this.t("syncNote")))
            await this.action("assume_state", {
              on: !this.pair.device.ac_state.on,
            });
          break;
        case "reset-filter":
          if (confirm(this.t("resetConfirm")))
            await this.action("reset_filter");
          break;
        case "test-alert":
          await this.action("test_alert");
          break;
        case "import-all":
          await this.action("import_history", { full: true });
          await this.historyLoad();
          break;
        case "import":
          await this.action("import_history", { days: this.days });
          await this.historyLoad();
          break;
        case "export": {
          const now = Date.now() / 1000;
          const result = await this.req("export", {
            start: now - this.days * 86400,
            end: now + 1,
            metric: this.metric,
          });
          const blob = new Blob(["\ufeff", result.csv], {
            type: "text/csv;charset=utf-8;",
          });
          const url = URL.createObjectURL(blob);
          const link = document.createElement("a");
          link.href = url;
          link.download = "sensibo-history.csv";
          link.click();
          URL.revokeObjectURL(url);
          break;
        }
        case "remote-actual-on":
        case "remote-actual-off":
          if (this.remoteData?.transaction?.manual) {
            const m = this.remoteData.transaction.manual;
            this.manualTestConfirm = {
              setup_id: m.id,
              index: m.index,
              actual_on: button.dataset.action === "remote-actual-on",
            };
            this.render();
            break;
          }
          this.remoteActualPower = button.dataset.action === "remote-actual-on";
          this.remoteTestPending = !this.remoteActualPower;
          this.remoteTestSent = false;
          this.render();
          break;
        case "remote-test-back":
          this.remoteTestPending = null;
          this.render();
          break;
        case "remote-test-confirm": {
          if (
            typeof this.remoteTestPending !== "boolean" ||
            typeof this.remoteActualPower !== "boolean" ||
            this.busy
          )
            break;
          const on = this.remoteTestPending;
          await this.action("remote_test", {
            state: { on },
            actual_on: this.remoteActualPower,
          });
          this.remoteTestSent = true;
          this.remoteTestPending = null;
          this.render();
          break;
        }
        case "remote-commit":
          if (!this.remoteTestSent) break;
          await this.action("remote_commit");
          this.remoteTestSent = false;
          this.remotePreparing = false;
          this.pendingProfile = null;
          this.render();
          this.toast(this.t("saved"));
          break;
        case "remote-cancel":
          await this.action("remote_cancel");
          this.remoteManual = false;
          this.manualTestConfirm = null;
          this.remoteTestPending = null;
          this.remoteTestSent = false;
          this.remotePressed = false;
          this.render();
          break;
        case "remote-recover":
          this.remoteRecoveryConfirm = true;
          this.render();
          break;
        case "remote-recover-confirm":
          await this.action("remote_cancel", { close_recovery: true });
          this.remoteRecoveryConfirm = false;
          this.remotePreparing = false;
          this.remoteTestSent = false;
          this.render();
          break;
        case "remote-profile-confirm":
          if (this.pendingProfile) await this.tryRemote(this.pendingProfile);
          this.pendingProfile = null;
          this.remoteTestSent = false;
          this.render();
          break;
        case "remote-back":
          this.remoteManual = false;
          this.manualTestConfirm = null;
          this.remotePreparing = false;
          this.pendingProfile = null;
          this.remoteRecoveryConfirm = false;
          this.render();
          break;
        case "manual-open":
          this.remoteManual = true;
          this.remotePreparing = false;
          this.manualTestConfirm = null;
          this.render();
          break;
        case "manual-test-back":
          this.manualTestConfirm = null;
          this.render();
          break;
        case "manual-test-confirm": {
          const m = this.remoteData?.transaction?.manual,
            pending = this.manualTestConfirm;
          if (
            !m ||
            !pending ||
            pending.setup_id !== m.id ||
            pending.index !== m.index ||
            this.busy
          )
            break;
          await this.action("remote_manual_test", pending);
          this.manualTestConfirm = null;
          this.render();
          break;
        }
        case "manual-yes":
        case "manual-no": {
          const m = this.remoteData?.transaction?.manual;
          if (!m || this.busy) break;
          await this.action("remote_manual_response", {
            setup_id: m.id,
            index: m.index,
            worked: button.dataset.action === "manual-yes",
          });
          this.manualTestConfirm = null;
          if (button.dataset.action === "manual-yes") {
            this.remoteManual = false;
          }
          this.render();
          if (button.dataset.action === "manual-yes")
            this.toast(this.t("saved"));
          break;
        }
        case "manual-another":
          await this.action("remote_cancel");
          this.remoteManual = true;
          this.manualBrand = "";
          this.manualProfile = "";
          this.manualTestConfirm = null;
          this.render();
          break;
        case "detect":
          this.remoteManual = false;
          this.remotePreparing = true;
          this.remoteTestSent = false;
          this.remotePressed = false;
          this.render();
          break;
        case "detect-ready":
          if (!this.remotePreparing || this.busy) break;
          await this.action("remote_detect_start");
          this.remotePreparing = false;
          this.render();
          break;
        case "remote-pressed":
          this.remotePressed = true;
          this.render();
          await this.action("remote_detect_poll");
          break;
      }
    } catch {
      /* action() already presents transport errors */
    }
  }
  async tryRemote(profile) {
    try {
      await this.action("remote_begin");
      await this.action("remote_apply", { profile });
    } finally {
      await this.remoteLoad();
    }
  }
  change(event) {
    const select = event.target;
    if (select.dataset.select === "days") {
      this.days = Number(select.value);
      this.hist = null;
      this.historyLoad();
    } else if (select.dataset.select === "metric") {
      this.metric = select.value;
      this.hist = null;
      this.historyLoad();
    } else if (select.dataset.select === "manual-brand") {
      this.manualBrand = select.value;
      this.manualProfile = "";
      this.editing = true;
      this.render();
      this.shadowRoot.querySelector('[name="manual_profile"]')?.focus();
    } else if (select.dataset.select === "manual-profile") {
      this.manualProfile = select.value;
      this.editing = true;
    } else if (select.dataset.select === "brand") {
      this.brand = select.value;
      this.editing = false;
      this.render();
    } else if (select.dataset.select === "rule-kind") {
      this.ruleKind = select.value;
      this.editing = false;
      this.render();
    } else this.editing = true;
  }
  async submit(event) {
    event.preventDefault();
    const form = event.target;
    const data = Object.fromEntries(new FormData(form));
    try {
      switch (form.dataset.form) {
        case "controls":
          await this.action("set_state", { state: data });
          break;
        case "timer":
          await this.action("timer", { minutes: Number(data.minutes) });
          break;
        case "alerts": {
          const settings = {
            ...data,
            enabled: data.enabled === "true",
            language: this.he ? "he" : "en",
          };
          for (const key of [
            "performance_minutes",
            "long_run_hours",
            "humidity_limit",
            "co2_limit",
            "tvoc_limit",
          ])
            settings[key] = Number(settings[key]);
          for (const key of [
            "notify_service",
            "window_entity",
            "presence_entity",
          ])
            settings[key] ||= null;
          await this.action("alert_settings", settings);
          break;
        }
        case "filter":
          await this.action("settings", {
            filter_hours: Number(data.filter_hours),
          });
          break;
        case "energy":
          await this.action("settings", {
            power_entity: data.power_entity || null,
            rated_watts:
              data.rated_watts === "" ? null : Number(data.rated_watts),
            tariff: data.tariff === "" ? null : Number(data.tariff),
          });
          break;
        case "agent":
          await this.action("settings", { agent_id: data.agent_id || null });
          break;
        case "rule": {
          const rule = { name: data.name, kind: data.kind, enabled: true };
          if (data.minutes) rule.minutes = Number(data.minutes);
          if (data.time) {
            rule.time = data.time;
            rule.weekdays = data.weekdays.split(",").map(Number);
          }
          if (data.entity_id) rule.entity_id = data.entity_id;
          if (data.metric) {
            rule.metric = data.metric;
            rule.low = Number(data.low);
            rule.high = Number(data.high);
          }
          if (data.mode)
            rule.state =
              data.mode === "off"
                ? { on: false }
                : data.mode === "on"
                  ? { on: true }
                  : { on: true, mode: data.mode };
          await this.action("rule_save", rule);
          break;
        }
        case "manual-remote": {
          const payload = { brand: data.manual_brand };
          if (data.manual_profile) payload.profile = data.manual_profile;
          await this.action("remote_manual_start", payload);
          this.manualTestConfirm = null;
          this.render();
          break;
        }
        case "remote":
          this.pendingProfile = data.profile;
          this.remotePreparing = false;
          this.render();
          break;
        case "assist": {
          this.assistQuestion = data.question;
          const response = await this.action("assist", {
            question: data.question,
            language: this.he ? "he" : "en",
          });
          this.answer =
            response?.response?.speech?.plain?.speech ||
            response?.response?.speech?.ssml?.speech ||
            "";
          this.render();
          break;
        }
      }
    } catch {
      /* action() displays actionable errors */
    }
  }
}
if (!customElements.get("sensibo-extended-panel"))
  customElements.define("sensibo-extended-panel", SensiboExtendedPanel);
