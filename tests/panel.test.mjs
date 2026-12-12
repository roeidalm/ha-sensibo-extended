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
  assert.equal(p.shadowRoot.querySelectorAll("[role=tab]").length, 8);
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

test("recognition progress keeps IR tests and commit disabled until a profile is confirmed", () => {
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
      detection: { state: "listening", signal_count: 0, is_running: true },
    },
  };
  p.render();
  assert.match(p.shadowRoot.textContent, /פעם אחת/);
  assert.match(p.shadowRoot.textContent, /אותות שנקלטו: 0/);
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-test"]').disabled,
    true,
  );
  assert.equal(
    p.shadowRoot.querySelector('[data-action="remote-commit"]').disabled,
    true,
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
  assert.match(p.shadowRoot.textContent, /Signals received: 1/);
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
    p.shadowRoot.querySelector('[data-action="remote-commit"]').disabled,
    true,
  );
  assert.equal(p.shadowRoot.querySelector('[data-action="detect-poll"]'), null);
  p.remove();
});
