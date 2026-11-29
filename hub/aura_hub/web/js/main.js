// Wires hub messages to state and views, and controls to commands.

import * as hub from "./hub.js";
import * as media from "./media.js";
import * as views from "./views.js";
import { state, selectedStatus } from "./state.js";

const $ = (id) => document.getElementById(id);
const KIND = { PREVIEW: 4, AUDIO: 3 };

const command = (cmd, args = {}) => hub.send({ phone: state.selected, cmd, ...args });

function watch(phoneId) {
  state.selected = phoneId || null;
  hub.send({ hub: "watch", phone: state.selected });
  views.renderPhones();
  views.renderStatus();
  views.renderCalibration();
  media.drawBatteryHistory(state.history[state.selected]);
}

// ---- incoming ----

hub.on("open", () => {
  views.renderHubConnection(true);
  if (state.selected) watch(state.selected);
});
hub.on("close", () => views.renderHubConnection(false));

hub.on("json", (m) => {
  switch (m.type) {
    case "hub":
      state.phones = m.phones;
      for (const p of m.phones) state.names[p.id] = p.name;
      state.settings = m.settings;
      state.gestures = m.gestures ?? [];
      state.actions = m.actions ?? [];
      // Keep the chosen phone through reconnects; pick the first only when none was chosen.
      if (!state.selected && state.phones.length) watch(state.phones[0].id);
      views.renderPhones();
      views.renderSettings();
      views.renderCalibration();
      break;
    case "status":
      state.status[m.phone] = m;
      if (m.phone === state.selected) views.renderStatus();
      break;
    case "history":
      state.history[m.phone] = m.points;
      if (m.phone === state.selected) media.drawBatteryHistory(m.points);
      break;
    case "history_point":
      (state.history[m.phone] ??= []).push(m.point);
      if (m.phone === state.selected) media.drawBatteryHistory(state.history[m.phone]);
      break;
    case "photo_saved":
      views.addPhoto(m);
      break;
    case "motion":
      if (m.phone === state.selected && m.head) media.drawHead(m.head, m.accel);
      break;
    case "input":
      if (m.phone === state.selected) views.renderInput(m);
      break;
    case "gesture":
      if (m.phone === state.selected) views.renderGesture(m);
      break;
    case "log":
      views.log(m);
      break;
  }
});

hub.on("binary", (buffer) => {
  const kind = new DataView(buffer).getUint8(0);
  if (kind === KIND.PREVIEW) media.showPreview(buffer);
  else if (kind === KIND.AUDIO) media.playAudio(buffer);
});

// ---- controls ----

function toggleStream() {
  const s = selectedStatus();
  if (["streaming", "starting", "waiting for device"].includes(s.stream)) return command("stop_stream");
  const active = (id) => $(id).querySelector("button.active")?.dataset.v;
  command("start_stream", { resolution: active("seg-res") ?? "high", fps: Number(active("seg-fps") ?? 24) });
}
const toggleMic = () => command(selectedStatus().mic ? "mic_stop" : "mic_start");

$("phone-select").onchange = (e) => watch(e.target.value);
$("btn-session").onclick = () => command(["started", "starting"].includes(selectedStatus().session) ? "stop_session" : "start_session");
$("btn-stream").onclick = toggleStream;
$("btn-photo").onclick = () => command("photo");
$("btn-mic").onclick = toggleMic;

for (const id of ["seg-res", "seg-fps"]) {
  $(id).onclick = (e) => {
    const button = e.target.closest("button");
    if (!button) return;
    for (const b of $(id).querySelectorAll("button")) b.classList.toggle("active", b === button);
    const active = (seg) => $(seg).querySelector("button.active")?.dataset.v;
    command("set_stream", { resolution: active("seg-res"), fps: Number(active("seg-fps")) });
  };
}

$("pfps").oninput = (e) => ($("pfps-v").textContent = `${e.target.value} fps`);
$("pfps").onchange = (e) => hub.send({ hub: "settings", preview_fps: Number(e.target.value) });
$("bindings").onchange = (e) => {
  const gesture = e.target.closest("tr")?.dataset.gesture;
  if (gesture) hub.send({ hub: "settings", bindings: { [gesture]: e.target.value } });
};
const calibrate = (action) => hub.send({ hub: "calibrate", phone: state.selected, action });
$("btn-calibrate").onclick = () => calibrate("start");
$("btn-recenter").onclick = () => calibrate("recenter");
$("btn-confirm").onclick = () => calibrate("confirm");
$("btn-cancel").onclick = () => calibrate("cancel");

$("btn-listen").onclick = async () => {
  const listening = await media.toggleListening();
  $("btn-listen").classList.toggle("on", listening);
  $("btn-listen").textContent = listening ? "Mute" : "Listen";
};
$("btn-record").onclick = () => hub.send({ hub: "record", phone: state.selected, on: !$("btn-record").classList.contains("on") });
$("btn-motion").onclick = () => command($("btn-motion").textContent.startsWith("Stop") ? "motion_stop" : "motion_start", { hz: 30 });
$("more-gestures").onclick = () => {
  const open = $("bindings").classList.toggle("expanded");
  $("more-gestures").textContent = open ? "− basic gestures only" : "+ triple, swipes and other gestures";
};
$("btn-inputs").onclick = () => command($("btn-inputs").textContent.startsWith("Disable") ? "inputs_stop" : "inputs_start");
$("clear-log").onclick = () => ($("log").innerHTML = "");

document.addEventListener("keydown", (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey || ["INPUT", "SELECT"].includes(document.activeElement?.tagName)) return;
  const actions = { s: toggleStream, p: () => command("photo"), m: toggleMic, c: () => !$("wizard").hidden && calibrate("confirm") };
  actions[e.key.toLowerCase()]?.();
});

$("theme").onclick = () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
  try { localStorage.setItem("aura-theme", root.dataset.theme); } catch {}
  media.drawBatteryHistory(state.history[state.selected]);
  media.drawHead();
};
try { document.documentElement.dataset.theme = localStorage.getItem("aura-theme") ?? "dark"; } catch {}

window.addEventListener("resize", () => media.drawBatteryHistory(state.history[state.selected]));
setInterval(views.tickClock, 1000);
media.drawHead();
hub.connect();
