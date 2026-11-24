/* FR-V12: 실제 배포 스크립트를 브라우저 API 대역과 함께 실행한다. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");

const root = path.resolve(__dirname, "../..");
const source = (name) => fs.readFileSync(path.join(root, "kiosk/static/js", name), "utf8");

function browser({ permission = "granted", recordingError = null } = {}) {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) {
      elements.set(id, {
        id, disabled: false, hidden: false, textContent: "", style: {},
        attributes: {}, events: {},
        setAttribute(name, value) { this.attributes[name] = value; },
        addEventListener(name, listener) { this.events[name] = listener; },
      });
    }
    return elements.get(id);
  }
  const link = element("voice-link");
  const button = element("menu-voice");
  const recording = element("rec");
  const document = {
    addEventListener() {},
    getElementById: element,
    querySelectorAll(selector) {
      if (selector === "[data-voice], #rec") return [button, recording];
      if (selector === "[data-voice]") return [button];
      if (selector === 'a[href="/voice"]') return [link];
      return [];
    },
    querySelector(selector) {
      if (selector === "main") return { append(node) { elements.set(node.id, node); } };
      return button;
    },
    createElement() { return element("new-message"); },
  };
  const context = vm.createContext({
    document, navigator: {
      permissions: {
        async query() {
          if (permission === "unsupported") throw new TypeError("unsupported");
          return { state: permission };
        },
      },
      mediaDevices: {
        async getUserMedia() {
          if (recordingError) throw recordingError;
          throw new Error("No audio should be acquired in this test");
        },
      },
    },
    window: {}, sessionStorage: { getItem() { return null; } },
    location: {}, console, setTimeout, clearTimeout, setInterval, clearInterval,
  });
  vm.runInContext(source("common.js"), context);
  return { context, element, button, recording, link };
}

test("FR-V12 denied permission blocks voice controls and preserves touch controls", async () => {
  const state = browser({ permission: "denied" });
  const touch = state.element("touch-order");
  await vm.runInContext("guardMicrophoneUI()", state.context);
  assert.equal(state.button.disabled, true);
  assert.equal(state.recording.disabled, true);
  assert.equal(state.link.attributes["aria-disabled"], "true");
  let prevented = false;
  state.link.events.click({ preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.equal(touch.disabled, false);
  assert.match(state.element("microphone-fallback").textContent, /터치/);
});

test("FR-V12 granted permission does not re-enable model-disabled controls", async () => {
  const state = browser();
  state.recording.disabled = true;
  await vm.runInContext("guardMicrophoneUI()", state.context);
  assert.equal(state.recording.disabled, true);
  assert.equal(state.button.disabled, false);
});

test("FR-V12 unsupported permission query falls through to actual microphone request", async () => {
  const state = browser({ permission: "unsupported" });
  await vm.runInContext("guardMicrophoneUI()", state.context);
  assert.equal(state.recording.disabled, false);
});

test("FR-V12 actual microphone rejection keeps recording disabled and gives Korean fallback", async () => {
  const state = browser({ recordingError: Object.assign(new Error("Permission denied"), { name: "NotAllowedError" }) });
  vm.runInContext(
    'initIdleReset = () => {}; initBigText = () => {};',
    state.context
  );
  state.context.fetch = async () => ({ ok: true, json: async () => ({ categories: [] }) });
  vm.runInContext(source("voice.js"), state.context);
  await vm.runInContext("listen()", state.context);
  assert.equal(state.recording.disabled, true);
  assert.equal(state.element("rec-state").textContent, "지금은 터치로 주문해 주세요");
});

test("FR-V12 customer status polling preserves denied permission and model availability", async () => {
  const state = browser({ permission: "denied" });
  // 고객 스크립트의 실제 checkVoice 함수를 독립 실행해 3초 폴링 회귀를 검사한다.
  const script = source("customer.js");
  const start = script.indexOf("async function checkVoice()");
  const end = script.indexOf("\n}", start) + 2;
  assert.ok(start >= 0 && end > start);
  state.context.fetch = async () => ({ json: async () => ({ available: true }) });
  vm.runInContext(script.slice(start, end), state.context);
  await vm.runInContext("checkVoice()", state.context);
  assert.equal(state.button.disabled, true);
  state.context.navigator.permissions.query = async () => ({ state: "granted" });
  await vm.runInContext("checkVoice()", state.context);
  assert.equal(state.button.disabled, false);
  state.context.fetch = async () => ({ json: async () => ({ available: false }) });
  await vm.runInContext("checkVoice()", state.context);
  assert.equal(state.button.disabled, true);
});
