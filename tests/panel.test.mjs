import { test, after } from "node:test";
import assert from "node:assert/strict";
import { JSDOM } from "jsdom";
import fs from "node:fs/promises";
const dom = new JSDOM("<!doctype html><body></body>", {
  url: "https://ha.example.invalid/",
  runScripts: "outside-only",
  pretendToBeVisual: true,
});
const source = await fs.readFile(
  new URL(
    "../custom_components/sensibo_extended/frontend/panel.js",
    import.meta.url,
  ),
  "utf8",
);
dom.window.eval(
  source.replaceAll("export ", "") +
    "\nwindow.Panel=SensiboExtendedPanel;window.chartSegments=chartSegments;",
);
const device = {
  id: "example-device",
  name: "Study",
  model: "airq",
  online: true,
  measurements: { temperature: 24.5, humidity: 50, co2: 500, tvoc: 20 },
  ac_state: {
    on: false,
    mode: "cool",
    targetTemperature: 24,
    temperatureUnit: "C",
  },
  capabilities: {
    modes: {
      cool: {
        temperatures: { C: { values: [20, 22, 24, 26] } },
        fanLevels: ["auto", "low"],
      },
    },
  },
  filter: {
    hours: 10,
    threshold_hours: 300,
    percent: 3,
    required: false,
    source: "sensibo",
  },
  remote_flavor: "Example Profile",
  local: {},
  schedules: [],
};
const entry = {
  entry_id: "example-entry",
  devices: [device],
  rules: [],
  stream_connected: true,
};
function panel(he = false) {
  const p = new dom.window.Panel();
  p.started = true;
  p.hass = {
    language: he ? "he" : "en",
    config: { time_zone: "Asia/Jerusalem", currency: "ILS" },
    callWS: async () => ({ entries: [structuredClone(entry)], is_admin: true }),
  };
  p.entries = [structuredClone(entry)];
  p.selected = device.id;
  p.isAdmin = true;
  dom.window.document.body.append(p);
  return p;
}
after(() => {
  for (const p of dom.window.document.querySelectorAll(
    "sensibo-extended-panel",
  ))
    p.remove();
  dom.window.close();
});
test("Hebrew RTL and complete room overview", () => {
  const p = panel(true);
  assert.equal(p.shadowRoot.querySelector("main").dir, "rtl");
  assert.match(p.shadowRoot.textContent, /טמפרטורה/);
  assert.match(p.shadowRoot.textContent, /24.5/);
  assert.equal(p.shadowRoot.querySelectorAll("[role=tab]").length, 9);
  p.remove();
});
test("device name cannot inject HTML into the dashboard", () => {
  const p = panel();
  p.entries[0].devices[0].name = "<img src=x onerror=alert(1)>";
  p.render();
  assert.equal(p.shadowRoot.querySelectorAll("img").length, 0);
  assert.match(p.shadowRoot.textContent, /<img src=x/);
  p.remove();
});
test("polling preserves unsaved inputs and focus", async () => {
  const p = panel();
  p.tab = "energy";
  p.render();
  const input = p.shadowRoot.querySelector("[name=rated_watts]");
  input.value = "1234";
  input.focus();
  input.dispatchEvent(new dom.window.Event("input", { bubbles: true }));
  await p.load(true);
  assert.equal(p.shadowRoot.querySelector("[name=rated_watts]"), input);
  assert.equal(input.value, "1234");
  assert.equal(p.shadowRoot.activeElement, input);
  p.remove();
});
test("regular users do not see administrator tabs", () => {
  const p = panel();
  p.isAdmin = false;
  p.render();
  assert.equal(p.shadowRoot.querySelector("[data-tab=remote]"), null);
  assert.equal(p.shadowRoot.querySelector("[data-tab=rules]"), null);
  p.remove();
});
test("remote setup does not send IR when selecting a candidate", async () => {
  const p = panel();
  const calls = [];
  p.action = async (op, data) => {
    calls.push([op, data]);
  };
  p.remoteLoad = async () => {};
  await p.tryRemote("Example Profile");
  assert.deepEqual(
    calls.map((x) => x[0]),
    ["remote_begin", "remote_apply"],
  );
  assert.equal(
    calls.some((x) => x[0] === "remote_test"),
    false,
  );
  p.remove();
});
test("chart splits gaps instead of bridging missing measurements", () => {
  const result = dom.window.chartSegments([
    { ts: 0, value: 20 },
    { ts: 60, value: 21 },
    { ts: 120, value: 22 },
    { ts: 3600, value: 23 },
    { ts: 3660, value: 24 },
  ]);
  assert.equal(result.paths.length, 2);
  assert.equal(dom.window.chartSegments([]).paths.length, 0);
});
test("all dashboard tabs render safely", () => {
  const p = panel(true);
  for (const tab of [
    "overview",
    "control",
    "history",
    "filters",
    "energy",
    "rules",
    "remote",
    "assist",
    "alerts",
  ]) {
    p.tab = tab;
    p.render();
    assert.ok(p.shadowRoot.querySelector("main"));
    assert.ok(p.shadowRoot.textContent.length > 0);
  }
  p.remove();
});

test("failed history imports show their error without reporting success", async () => {
  const p = panel();
  p.req = async () => ({ error: "Requested history is unavailable" });
  await assert.rejects(p.action("import_history", { days: 7 }), /unavailable/);
  assert.match(
    p.shadowRoot.querySelector("[role=status]").textContent,
    /Requested history is unavailable/,
  );
  p.tab = "history";
  p.entries[0].import = { error: "<script>denied</script>" };
  p.render();
  assert.equal(p.shadowRoot.querySelectorAll("script").length, 0);
  assert.match(p.shadowRoot.textContent, /<script>denied/);
  p.remove();
});

test("history shows operational state without embedded metadata", () => {
  const p = panel();
  p.tab = "history";
  p.hist = {
    measurements: [],
    events: [
      {
        ts: 1700000000,
        kind: "state_changed",
        source: "external",
        details: {
          acState: { fanLevel: "high", timestamp: { time: 1700000000 } },
        },
      },
    ],
  };
  p.render();
  assert.match(p.shadowRoot.textContent, /Fan speed: High/);
  assert.doesNotMatch(
    p.shadowRoot.textContent,
    /\[object Object\]|Upper threshold/,
  );
  p.remove();
});

test("unavailable physical recognition stays disabled after another action", async () => {
  const p = panel();
  p.tab = "remote";
  p.remoteData = {
    catalog: { brands: {} },
    alternatives: [],
    supports_detection: false,
  };
  p.render();
  assert.equal(
    p.shadowRoot.querySelector('[data-action="detect"]').disabled,
    true,
  );
  assert.match(p.shadowRoot.textContent, /not available in this beta/);
  p.req = async () => ({});
  p.load = async () => p.render();
  await p.action("refresh");
  assert.equal(
    p.shadowRoot.querySelector('[data-action="detect"]').disabled,
    true,
  );
  p.remove();
});

test("recognition progress hides commands until a profile is confirmed", () => {
  const p = panel(true);
  p.tab = "remote";
  p.remoteData = {
    catalog: { brands: {} },
    alternatives: [],
    supports_detection: true,
    transaction: {
      original: "Example Profile",
      candidate: null,
      recognition_id: "42",
      expires: Date.now() / 1000 + 600,
      detection: {
        state: "listening",
        signal_count: 0,
        is_running: true,
        polled_at: Date.now() / 1000,
      },
    },
  };
  p.render();
  assert.match(p.shadowRoot.textContent, /פעם אחת/);
  assert.equal(
    p.shadowRoot.querySelector(".remote-reception strong").textContent,
    "0",
  );
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-actual-on"]'),
    null,
  );
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-commit"]'),
    null,
  );
  assert.equal(p.shadowRoot.querySelector('[data-action="detect"]'), null);
  p.remoteData.transaction.candidate = "Alternate";
  p.remoteData.transaction.detection = {
    state: "found",
    signal_count: 1,
    is_running: true,
  };
  p.render();
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-actual-on"]').disabled,
    false,
  );
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-commit"]'),
    null,
  );
  p.remoteTestSent = true;
  p.render();
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-commit"]').disabled,
    false,
  );
  p.remove();
});

test("recognition polling refreshes backend progress without reloading the cloud catalog", async () => {
  const p = panel();
  p.tab = "remote";
  p.remoteData = {
    catalog: { brands: {} },
    alternatives: [],
    transaction: {
      original: "Example Profile",
      candidate: null,
      recognition_id: "42",
      expires: Date.now() / 1000 + 600,
      detection: { state: "listening", signal_count: null, is_running: null },
    },
  };
  const calls = [];
  p.hass.callWS = async (msg) => {
    calls.push(msg);
    if (msg.type.endsWith("/entries"))
      return { entries: [structuredClone(entry)], is_admin: true };
    assert.equal(msg.operation, "remote_status");
    return {
      transaction: {
        ...p.remoteData.transaction,
        detection: { state: "listening", signal_count: 1, is_running: true },
      },
    };
  };
  await p.load(true);
  assert.equal(calls.length, 2);
  assert.equal(
    p.shadowRoot.querySelector(".remote-reception strong").textContent,
    "1",
  );
  p.remove();
});

test("an expired recovery can be restored and closed even if cloud running remains true", () => {
  const p = panel();
  p.tab = "remote";
  p.remoteData = {
    catalog: { brands: {} },
    alternatives: [],
    transaction: {
      original: "Example Profile",
      candidate: null,
      recognition_id: "42",
      expires: Date.now() / 1000 - 1,
      cancel_requested: true,
      detection: { state: "cancelling", signal_count: 0, is_running: true },
    },
  };
  p.render();
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-recover"]').disabled,
    false,
  );
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-commit"]'),
    null,
  );
  assert.equal(p.shadowRoot.querySelector('[data-action="detect-poll"]'), null);
  p.remove();
});

function remotePanel(transaction = null, he = false) {
  const p = panel(he);
  p.tab = "remote";
  p.remoteData = {
    catalog: { brands: { Example: ["Example Profile"] } },
    alternatives: [{ name: "Alternative" }],
    supports_detection: true,
    transaction,
  };
  p.render();
  return p;
}
function listening() {
  return {
    original: "Example Profile",
    candidate: null,
    recognition_id: "42",
    expires: Date.now() / 1000 + 600,
    detection: {
      state: "listening",
      signal_count: 0,
      is_running: true,
      polled_at: Date.now() / 1000,
    },
  };
}
async function press(p, action) {
  const button = p.shadowRoot.querySelector(`[data-action="${action}"]`);
  assert.ok(button, `Expected button: ${action}`);
  await p.click({ target: button });
}

test("recognition starts only after explicit readiness confirmation", async () => {
  const p = remotePanel(null, true);
  const calls = [];
  p.action = async (op) => calls.push(op);
  assert.equal(p.shadowRoot.querySelector("details").open, false);
  await press(p, "detect");
  assert.equal(calls.length, 0);
  assert.ok(p.shadowRoot.querySelector('[data-action="detect-ready"]'));
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-actual-on"]'),
    null,
  );
  await press(p, "detect-ready");
  assert.deepEqual(calls, ["remote_detect_start"]);
  p.remove();
});

test("a profile choice is reviewed before it changes Sensibo", async () => {
  const p = remotePanel();
  const calls = [];
  p.action = async (op) => calls.push(op);
  p.remoteLoad = async () => {};
  await p.click({
    target: p.shadowRoot.querySelector('[data-profile="Alternative"]'),
  });
  assert.equal(calls.length, 0);
  assert.match(
    p.shadowRoot.querySelector(".remote-wizard").textContent,
    /does not send an infrared command/,
  );
  await press(p, "remote-profile-confirm");
  assert.deepEqual(calls, ["remote_begin", "remote_apply"]);
  p.remove();
});

test("power tests need confirmation and saving needs the user's response", async () => {
  const tx = listening();
  tx.candidate = "Alternative";
  tx.detection.state = "found";
  const p = remotePanel(tx);
  const calls = [];
  p.action = async (op, data) => calls.push([op, data]);
  await press(p, "remote-actual-on");
  assert.equal(calls.length, 0);
  assert.ok(p.shadowRoot.querySelector('[data-action="remote-test-confirm"]'));
  await press(p, "remote-test-back");
  assert.equal(calls.length, 0);
  await press(p, "remote-actual-off");
  await press(p, "remote-test-confirm");
  assert.equal(calls[0][0], "remote_test");
  assert.equal(calls[0][1].state.on, true);
  assert.equal(calls[0][1].actual_on, false);
  assert.equal(calls.length, 1);
  assert.ok(p.shadowRoot.querySelector('[data-action="remote-commit"]'));
  await press(p, "remote-commit");
  assert.equal(calls[1][0], "remote_commit");
  p.remove();
});

test("the physical press acknowledgement only checks reception", async () => {
  const p = remotePanel(listening());
  const calls = [];
  p.action = async (op) => calls.push(op);
  await press(p, "remote-pressed");
  assert.deepEqual(calls, ["remote_detect_poll"]);
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-pressed"]'),
    null,
  );
  assert.match(
    p.shadowRoot.querySelector(".remote-wizard").textContent,
    /Do not press again/,
  );
  p.remove();
});

test("press instructions wait for a fresh listening confirmation", () => {
  const tx = listening();
  tx.detection.is_running = null;
  const p = remotePanel(tx);
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-pressed"]'),
    null,
  );
  tx.detection.is_running = true;
  tx.detection.polled_at = Date.now() / 1000 - 20;
  p.render();
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-pressed"]'),
    null,
  );
  tx.detection.polled_at = Date.now() / 1000;
  p.render();
  assert.ok(p.shadowRoot.querySelector('[data-action="remote-pressed"]'));
  tx.detection.error = "Status unavailable";
  p.render();
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-pressed"]'),
    null,
  );
  p.remove();
});

test("reception updates preserve focus and do not replace unchanged controls", async () => {
  const tx = listening();
  const p = remotePanel(tx);
  let count = 0;
  p.req = async () => ({
    transaction: {
      ...tx,
      detection: {
        ...tx.detection,
        signal_count: count,
        polled_at: Date.now() / 1000,
      },
    },
  });
  const button = p.shadowRoot.querySelector('[data-action="remote-pressed"]');
  button.focus();
  await p.remoteStatusLoad();
  assert.equal(p.shadowRoot.activeElement, button);
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-pressed"]'),
    button,
  );
  count = 1;
  await p.remoteStatusLoad();
  assert.equal(p.shadowRoot.activeElement.dataset.action, "remote-pressed");
  assert.equal(
    p.shadowRoot.querySelector(".remote-reception strong").textContent,
    "1",
  );
  p.remove();
});

test("Hebrew language choice affects only this panel", async () => {
  const p = remotePanel();
  await press(p, "language");
  assert.equal(p.shadowRoot.querySelector("main").dir, "rtl");
  assert.equal(p.hass.language, "en");
  const next = panel();
  assert.equal(next.he, true);
  dom.window.localStorage.removeItem("sensibo_extended_language");
  p.remove();
  next.remove();
});

test("manual catalog stays open when a brand is selected", () => {
  const p = remotePanel();
  p.shadowRoot.querySelector("details").open = true;
  const select = p.shadowRoot.querySelector('[data-select="brand"]');
  select.value = "Example";
  p.change({ target: select });
  assert.equal(p.shadowRoot.querySelector("details").open, true);
  assert.equal(
    p.shadowRoot.querySelector('[name="profile"]').options.length,
    2,
  );
  p.remove();
});

test("an uncertain start exposes recovery without replaying recognition", async () => {
  const p = remotePanel();
  const calls = [];
  p.load = async () => {};
  p.req = async (op) => {
    calls.push(op);
    if (op === "remote_detect_start") throw new Error("Start not confirmed");
    assert.equal(op, "remotes");
    return {
      ...p.remoteData,
      transaction: {
        original: "Example Profile",
        expires: Date.now() / 1000 + 600,
        detection: { state: "uncertain" },
      },
    };
  };
  await press(p, "detect");
  await press(p, "detect-ready");
  assert.deepEqual(calls, ["remote_detect_start", "remotes"]);
  assert.equal(
    p.shadowRoot.querySelector('[data-action="detect-ready"]'),
    null,
  );
  assert.ok(p.shadowRoot.querySelector('[data-action="remote-cancel"]'));
  assert.match(
    p.shadowRoot.querySelector('[role="alert"]').textContent,
    /Start not confirmed/,
  );
  p.remove();
});

test("an in-flight start cannot be submitted twice", async () => {
  const p = remotePanel();
  let release;
  let starts = 0;
  p.load = async () => {};
  const started = new Promise((resolve) => {
    release = resolve;
  });
  p.req = async (op) => {
    if (op === "remote_detect_start") {
      starts++;
      await started;
      return listening();
    }
    assert.equal(op, "remotes");
    return { ...p.remoteData, transaction: listening() };
  };
  await press(p, "detect");
  const button = p.shadowRoot.querySelector('[data-action="detect-ready"]');
  const pending = p.click({ target: button });
  await p.click({ target: button });
  assert.equal(starts, 1);
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-pressed"]'),
    null,
  );
  release();
  await pending;
  assert.equal(starts, 1);
  p.remove();
});

test("device selection cannot change during a command in flight", async () => {
  const p = remotePanel(listening());
  p.entries[0].devices.push({
    ...structuredClone(device),
    id: "second-device",
    name: "Other room",
  });
  p.busy = true;
  p.render();
  await p.click({
    target: p.shadowRoot.querySelector('[data-device="second-device"]'),
  });
  assert.equal(p.selected, device.id);
  p.remove();
});

test("a recognition started in another client replaces the local preparation screen", async () => {
  const p = remotePanel();
  p.remotePreparing = true;
  p.render();
  const calls = [];
  p.req = async (op) => {
    calls.push(op);
    return { transaction: listening() };
  };
  await p.load(true);
  assert.deepEqual(calls, ["remote_status"]);
  assert.ok(p.shadowRoot.querySelector('[data-action="remote-pressed"]'));
  assert.equal(
    p.shadowRoot.querySelector('[data-action="detect-ready"]'),
    null,
  );
  p.remove();
});

test("a mismatched reported power state is explained before confirmation", async () => {
  const tx = listening();
  tx.candidate = "Alternative";
  tx.detection.state = "found";
  const p = remotePanel(tx);
  p.entries[0].devices[0].ac_state.on = true;
  p.render();
  const calls = [];
  p.action = async (op, data) => calls.push([op, data]);
  await press(p, "remote-actual-off");
  assert.equal(calls.length, 0);
  assert.match(
    p.shadowRoot.querySelector(".remote-confirm").textContent,
    /correct the reported state first/,
  );
  await press(p, "remote-test-confirm");
  assert.equal(calls.length, 1);
  assert.equal(calls[0][1].actual_on, false);
  assert.equal(calls[0][1].state.on, true);
  p.remove();
});

test("a failed test cannot enable saving the remote", async () => {
  const tx = listening();
  tx.candidate = "Alternative";
  tx.detection.state = "found";
  const p = remotePanel(tx);
  p.action = async () => {
    throw new Error("Correction failed");
  };
  await press(p, "remote-actual-off");
  await press(p, "remote-test-confirm");
  assert.equal(p.remoteTestSent, false);
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-commit"]'),
    null,
  );
  p.remove();
});

test("preparation moves keyboard focus to the next instruction", async () => {
  const p = remotePanel();
  const start = p.shadowRoot.querySelector('[data-action="detect"]');
  start.focus();
  await press(p, "detect");
  assert.equal(p.shadowRoot.activeElement.id, "remote-heading");
  p.remove();
});

function manualTx(stage = "ready", index = 0) {
  return {
    original: "Example Profile",
    candidate: stage === "ready" ? null : "Candidate A",
    expires: Date.now() / 1000 + 600,
    manual: {
      id: "manual-setup",
      brand: "Example",
      profiles: ["Candidate A", "Candidate B"],
      index,
      stage,
      last_test_on: true,
    },
  };
}

test("no-remote route is prominent and manufacturer selection sends no IR", async () => {
  const p = remotePanel();
  const calls = [];
  p.action = async (op, data) => calls.push([op, data]);
  await press(p, "manual-open");
  const brand = p.shadowRoot.querySelector('[name="manual_brand"]');
  brand.value = "Example";
  p.change({ target: brand });
  assert.equal(calls.length, 0);
  assert.equal(p.shadowRoot.querySelector('[name="manual_profile"]').value, "");
  await p.submit({
    preventDefault() {},
    target: p.shadowRoot.querySelector('[data-form="manual-remote"]'),
  });
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "remote_manual_start");
  assert.equal(calls[0][1].brand, "Example");
  assert.equal(calls[0][1].profile, undefined);
  p.remove();
});

test("readiness screen offers the no-remote route before listening starts", async () => {
  const p = remotePanel();
  const calls = [];
  p.action = async (op) => calls.push(op);
  await press(p, "detect");
  await press(p, "manual-open");
  assert.equal(calls.length, 0);
  assert.ok(p.shadowRoot.querySelector('[data-form="manual-remote"]'));
  assert.equal(
    p.shadowRoot.querySelector('[data-action="detect-ready"]'),
    null,
  );
  p.remove();
});

test("manual test requires actual state and a separate send confirmation", async () => {
  const tx = manualTx();
  const p = remotePanel(tx);
  const calls = [];
  p.action = async (op, data) => calls.push([op, data]);
  await press(p, "remote-actual-off");
  assert.equal(calls.length, 0);
  await press(p, "manual-test-confirm");
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "remote_manual_test");
  assert.equal(calls[0][1].actual_on, false);
  assert.equal(calls[0][1].index, 0);
  assert.equal(calls[0][1].setup_id, "manual-setup");
  p.remove();
});

test("rejecting a candidate advances without automatically sending another command", async () => {
  const tx = manualTx("awaiting_response");
  const p = remotePanel(tx);
  const calls = [];
  p.action = async (op, data) => {
    calls.push([op, data]);
    tx.manual.index = 1;
    tx.manual.stage = "ready";
    tx.candidate = null;
  };
  await press(p, "manual-no");
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "remote_manual_response");
  assert.equal(calls[0][1].worked, false);
  assert.ok(p.shadowRoot.querySelector('[data-action="remote-actual-off"]'));
  assert.equal(
    p.shadowRoot.querySelector('[data-action="manual-test-confirm"]'),
    null,
  );
  assert.match(
    p.shadowRoot.querySelector(".remote-wizard").textContent,
    /Candidate B/,
  );
  p.remove();
});

test("manual acceptance saves only after the user answers yes", async () => {
  const p = remotePanel(manualTx("awaiting_response"));
  const calls = [];
  p.action = async (op, data) => {
    calls.push([op, data]);
    p.remoteData.transaction = null;
  };
  await press(p, "manual-yes");
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "remote_manual_response");
  assert.equal(calls[0][1].worked, true);
  assert.equal(p.remoteManual, false);
  assert.ok(p.shadowRoot.querySelector('[data-action="manual-open"]'));
  assert.match(p.shadowRoot.querySelector(".toast").textContent, /saved/);
  p.remove();
});

test("a stale candidate confirmation cannot send a test for the next profile", async () => {
  const tx = manualTx();
  const p = remotePanel(tx);
  const calls = [];
  p.action = async (op) => calls.push(op);
  await press(p, "remote-actual-off");
  const stale = p.shadowRoot.querySelector(
    '[data-action="manual-test-confirm"]',
  );
  tx.manual.index = 1;
  p.render();
  await p.click({ target: stale });
  assert.equal(calls.length, 0);
  assert.equal(
    p.shadowRoot.querySelector('[data-action="manual-test-confirm"]'),
    null,
  );
  p.remove();
});

test("uncertain and exhausted manual setups offer recovery instead of another command", async () => {
  const p = remotePanel(manualTx("uncertain"));
  assert.ok(p.shadowRoot.querySelector('[data-action="remote-cancel"]'));
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-actual-off"]'),
    null,
  );
  p.remoteData.transaction.manual.stage = "exhausted";
  p.render();
  assert.ok(p.shadowRoot.querySelector('[data-action="manual-another"]'));
  assert.equal(
    p.shadowRoot.querySelector('[data-action="manual-test-confirm"]'),
    null,
  );
  p.remove();
});

test("manual profile names cannot inject markup", () => {
  const tx = manualTx();
  tx.manual.profiles[0] = "<img src=x onerror=alert(1)>";
  const p = remotePanel(tx);
  assert.equal(p.shadowRoot.querySelectorAll("img").length, 0);
  assert.ok(
    p.shadowRoot.querySelector(".remote-wizard").textContent.includes("<img"),
  );
  p.remove();
});

test("manufacturer selection hides unlabelled catalog defaults", async () => {
  const p = remotePanel();
  p.remoteData.catalog.brands[""] = ["Default profile"];
  await press(p, "manual-open");
  assert.equal(
    p.shadowRoot.querySelector('[name="manual_profile"]').disabled,
    true,
  );
  assert.equal(
    p.shadowRoot.querySelector(
      '[data-form="manual-remote"] button[type="submit"]',
    ).disabled,
    true,
  );
  p.remove();
});

test("alert settings save only configuration and require an explicit phone test", async () => {
  const p = panel(true);
  p.tab = "alerts";
  p.render();
  const form = p.shadowRoot.querySelector('[data-form="alerts"]');
  assert.ok(form);
  assert.ok(p.shadowRoot.querySelector('[data-action="test-alert"]').disabled);
  const calls = [];
  p.action = async (operation, data) => calls.push([operation, data]);
  await p.submit({ preventDefault() {}, target: form });
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "alert_settings");
  assert.equal(calls[0][1].notify_service, null);
  assert.equal(calls[0][1].performance_minutes, 30);
  assert.ok(!calls.some(([op]) => op === "set_state" || op === "test_alert"));
  p.remove();
});
