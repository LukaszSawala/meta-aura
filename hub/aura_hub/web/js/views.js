// Renders state into the page. No sending, no state changes.

import { state, selectedStatus, selectedPhone } from "./state.js";

const $ = (id) => document.getElementById(id);
const BUSY = ["starting", "stopping", "waiting for device"];
const pretty = (v) => (v == null || v === "" ? "—" : String(v).replace(/^.*\./, "").replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase());

function pill(id, level) {
  $(id).classList.remove("ok", "warn", "bad");
  if (level) $(id).classList.add(level);
}

function battery(barId, value) {
  const bar = $(barId);
  bar.style.width = value == null ? "0" : `${value}%`;
  bar.classList.toggle("low", value != null && value <= 20);
}

export function renderHubConnection(connected) {
  pill("pill-hub", connected ? "ok" : "bad");
}

export function renderPhones() {
  const select = $("phone-select");
  const offline = state.selected && !state.phones.some((p) => p.id === state.selected);
  const ids = state.phones.map((p) => p.id).join() + (offline ? `|${state.selected}` : "");
  if (select.dataset.ids !== ids) {
    select.dataset.ids = ids;
    const options = state.phones.map((p) => `<option value="${p.id}">${p.name}</option>`);
    if (offline) options.unshift(`<option value="${state.selected}">${state.names[state.selected] ?? "phone"} (offline)</option>`);
    select.innerHTML = options.length ? options.join("") : `<option value="">no phone connected</option>`;
  }
  select.value = state.selected ?? "";

  const phone = selectedPhone();
  const stats = phone?.stats ?? {};
  const age = phone?.status_age_s;
  pill("pill-phone", !phone ? "bad" : age != null && age > 6 ? "warn" : "ok");
  $("status-age").textContent = !phone ? "phone offline" : age != null && age > 6 ? `silent ${Math.round(age)} s` : "live";
  $("m-kbps").textContent = stats.video_kbps ? stats.video_kbps.toLocaleString() : "—";
  $("m-fps").textContent = stats.decoded_fps ? stats.decoded_fps.toFixed(1) : "—";
  $("m-size").textContent = stats.size ? `fps · ${stats.size[0]}×${stats.size[1]}` : "fps";
  const known = stats.network_ms != null && stats.decode_ms != null;
  $("m-lat").textContent = known ? stats.network_ms + stats.decode_ms : "—";
  const spread = stats.rtt_ms != null ? `±${Math.ceil(stats.rtt_ms / 2)}` : "";
  $("m-latparts").textContent = known ? `ms · network ${stats.network_ms}${spread} · decode ${stats.decode_ms}` : "ms";
  $("btn-record").classList.toggle("on", !!phone?.recording);
  $("btn-record").textContent = phone?.recording ? "Stop recording" : "Record WAV";
  $("viewfinder").classList.toggle("live", (stats.decoded_fps ?? 0) > 0);
}

const ACTION_LABELS = { photo: "photo", toggle_stream: "toggle stream", toggle_mic: "toggle mic",
  recenter: "re-center head", calibrate: "start calibration", none: "log only" };

export function renderSettings() {
  const table = $("bindings");
  const items = state.gestures.flatMap((g) => g.items);
  const key = items.map((i) => i.key + (i.seen ? "*" : "")).join() + "|" + state.actions.join();
  if (table.dataset.key !== key && !table.contains(document.activeElement)) {
    table.dataset.key = key;
    const options = state.actions.map((a) => `<option value="${a}">${ACTION_LABELS[a] ?? a}</option>`).join("");
    table.innerHTML = state.gestures.map((g) => {
      const extra = g.items.every((i) => !i.basic) ? " extra" : "";
      const rows = g.items.map((i) => `<tr data-gesture="${i.key}"${i.basic ? "" : ' class="extra"'}><td>${i.label}${i.seen ? '<span class="seen" title="sent by these glasses"></span>' : ""}<small class="mono">${i.key}</small></td><td><select>${options}</select></td></tr>`);
      return `<tr class="group${extra}"><th colspan="2">${g.group}</th></tr>${rows.join("")}`;
    }).join("");
  }
  // A bound gesture stays visible even when "+" is closed.
  for (const row of table.querySelectorAll("tr[data-gesture]")) {
    if ((state.settings.bindings?.[row.dataset.gesture] ?? "none") === "none") continue;
    row.classList.remove("extra");
    let header = row.previousElementSibling;
    while (header && !header.classList.contains("group")) header = header.previousElementSibling;
    header?.classList.remove("extra");
  }
  for (const row of table.querySelectorAll("tr[data-gesture]")) {
    const select = row.querySelector("select");
    if (document.activeElement !== select) select.value = state.settings.bindings?.[row.dataset.gesture] ?? "none";
  }
  if (state.settings.preview_fps && document.activeElement !== $("pfps")) {
    $("pfps").value = state.settings.preview_fps;
    $("pfps-v").textContent = `${state.settings.preview_fps} fps`;
  }
}

export function renderStatus() {
  const s = selectedStatus();
  const g = s.glasses ?? {};
  const p = s.handset ?? {};
  const sensors = s.sensors ?? {};
  const streaming = s.stream === "streaming";

  $("session-tag").textContent = s.session ?? "idle";
  $("session-tag").classList.toggle("live", s.session === "started");
  $("btn-session").textContent = ["started", "starting"].includes(s.session) ? "Disconnect glasses" : "Connect glasses";
  $("stream-state").textContent = `stream ${s.stream ?? "stopped"}`;
  const streamBtn = $("btn-stream");
  streamBtn.classList.toggle("streaming", streaming);
  streamBtn.querySelector(".label").textContent = streaming ? "Stop stream" : BUSY.includes(s.stream) ? `${s.stream}…` : "Start stream";
  $("btn-photo").disabled = !!s.photo_pending;
  $("btn-photo").querySelector(".label").textContent = s.photo_pending ? "Capturing…" : "Photo";
  $("btn-mic").classList.toggle("on", !!s.mic);

  for (const [id, value] of [["seg-res", s.resolution], ["seg-fps", String(s.fps)]]) {
    for (const b of $(id).querySelectorAll("button")) b.classList.toggle("active", b.dataset.v === value);
  }

  $("m-gbatt").textContent = g.battery != null ? `${g.battery}%` : "—";
  $("m-gbatt").classList.toggle("low", g.battery != null && g.battery <= 20);
  $("m-gtherm").textContent = `thermal ${pretty(g.thermal)}`;
  $("m-stream").textContent = streaming ? "live" : pretty(s.stream ?? "off");
  $("m-streamcfg").textContent = s.resolution ? `${s.resolution} · ${s.fps} fps` : "—";
  $("m-pbatt").textContent = p.battery >= 0 ? `${p.battery}%` : "—";
  $("m-papp").textContent = p.app ? `app ${p.app}${p.low_power ? " · low power" : ""}` : "—";

  pill("pill-glasses", !g.available ? "bad" : g.link === "connected" ? "ok" : "warn");
  $("g-name").textContent = g.name ?? "Glasses";
  battery("g-bar", g.battery);
  battery("p-bar", p.battery >= 0 ? p.battery : null);
  $("g-thermal").textContent = pretty(g.thermal);
  $("g-charging").textContent = pretty(g.charging);
  $("g-worn").textContent = pretty(g.worn);
  $("g-link").textContent = pretty(g.link);

  const off = ["off", "error", "unavailable", "not_linked", "ended", undefined];
  const samples = sensors.motion_samples ? ` · ${sensors.motion_samples} samples` : "";
  $("motion-state").textContent = sensors.motion_linked === false ? "not linked" : pretty(sensors.motion ?? "off") + samples;
  $("inputs-state").textContent = sensors.inputs_linked === false ? "not linked" : pretty(sensors.inputs ?? "off");
  $("btn-motion").textContent = off.includes(sensors.motion) ? "Start tracking" : "Stop tracking";
  $("btn-inputs").textContent = off.includes(sensors.inputs) ? "Enable buttons" : "Disable buttons";
}

const flash = (el) => {
  el.classList.remove("blink", "hit");
  void el.offsetWidth;
  el.classList.add(el.tagName === "TR" ? "hit" : "blink");
};

export function renderInput(event) {
  const box = $("last-input");
  box.textContent = `${new Date().toLocaleTimeString([], { hour12: false })}  raw ${event.gesture ?? "?"}  ·  ${event.event ?? ""}`;
  flash(box);
}

/** The hub resolved presses into a gesture (after counting repeats) and ran its action. */
export function renderGesture(event) {
  const row = [...$("bindings").querySelectorAll("tr[data-gesture]")].find((r) => r.dataset.gesture === event.key);
  if (row) flash(row);
  $("last-input").textContent += `  →  ${event.key}: ${ACTION_LABELS[event.action] ?? event.action}`;
}

export function renderCalibration() {
  const c = selectedPhone()?.calibration ?? {};
  $("calib-tag").textContent = c.active ? `calibrating ${c.index + 1}/${c.total}` : c.calibrated ? `calibrated ${c.calibrated_at?.replace("T", " ") ?? ""}` : c.centered ? "centered only" : "not calibrated";
  $("calib-tag").classList.toggle("live", !!c.calibrated && !c.active);
  $("wizard").hidden = !c.active;
  $("calib-hint").hidden = !!c.active;
  $("btn-calibrate").disabled = !!c.active;
  if (!c.active) return;
  $("wizard-prompt").textContent = c.message;
  [...$("steps").children].forEach((li, i) => {
    li.classList.toggle("done", i < c.index);
    li.classList.toggle("now", i === c.index);
  });
}

export function addPhoto(event) {
  if (state.photos === 0) $("gallery").innerHTML = "";
  state.photos += 1;
  $("photo-count").textContent = state.photos;
  const figure = document.createElement("figure");
  figure.className = "shot";
  const time = new Date(event.t).toLocaleTimeString([], { hour12: false });
  const size = event.width ? `${event.width}×${event.height}` : "";
  const took = event.elapsed_ms != null ? ` · ${(event.elapsed_ms / 1000).toFixed(1)} s` : "";
  figure.innerHTML = `<a href="${event.url}" target="_blank" rel="noopener"><img src="${event.url}" alt=""></a>
    <figcaption><span class="mono">${time}</span><br>${size} · ${Math.round(event.bytes / 1024)} KB${took}<br>${event.one_shot ? "one-shot" : "during stream"}</figcaption>`;
  $("gallery").prepend(figure);
  $("flash").classList.add("on");
  setTimeout(() => $("flash").classList.remove("on"), 60);
}

export function log(entry) {
  const item = document.createElement("li");
  item.innerHTML = `<time>${new Date(entry.t ?? Date.now()).toLocaleTimeString([], { hour12: false })}</time><span class="${entry.level ?? ""}"></span>`;
  item.lastChild.textContent = entry.text;
  const list = $("log");
  list.prepend(item);
  while (list.children.length > 300) list.lastChild.remove();
}

export function tickClock() {
  $("vf-clock").textContent = new Date().toLocaleTimeString([], { hour12: false });
}
