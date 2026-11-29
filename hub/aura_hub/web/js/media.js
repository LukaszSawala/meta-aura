// Video preview, audio, and canvas drawings.

const $ = (id) => document.getElementById(id);
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const HEADER_BYTES = 9; // kind:u8 + sent_at_ms:u64

let previousFrameUrl = null;
const audio = { context: null, listening: false, nextTime: 0 };

export function showPreview(buffer) {
  const url = URL.createObjectURL(new Blob([buffer.slice(HEADER_BYTES)], { type: "image/jpeg" }));
  const img = $("frame");
  img.onload = () => {
    if (previousFrameUrl) URL.revokeObjectURL(previousFrameUrl);
    previousFrameUrl = url;
  };
  img.src = url;
}

export function playAudio(buffer) {
  const rate = new DataView(buffer).getUint32(HEADER_BYTES, true);
  const pcm = new Int16Array(buffer.slice(HEADER_BYTES + 4));
  const samples = Float32Array.from(pcm, (v) => v / 32768);
  $("mic-rate").textContent = `${rate} Hz`;
  drawWave(samples);
  if (!audio.listening) return;
  const clip = audio.context.createBuffer(1, samples.length, rate);
  clip.copyToChannel(samples, 0);
  const source = audio.context.createBufferSource();
  source.buffer = clip;
  source.connect(audio.context.destination);
  const now = audio.context.currentTime;
  if (audio.nextTime < now + 0.03 || audio.nextTime > now + 0.5) audio.nextTime = now + 0.08;
  source.start(audio.nextTime);
  audio.nextTime += clip.duration;
}

export async function toggleListening() {
  audio.context ??= new AudioContext();
  await audio.context.resume();
  audio.listening = !audio.listening;
  return audio.listening;
}

function canvas2d(id, height) {
  const canvas = $(id);
  const ratio = window.devicePixelRatio || 1;
  canvas.width = canvas.clientWidth * ratio;
  canvas.height = height * ratio;
  const g = canvas.getContext("2d");
  g.scale(ratio, ratio);
  return [g, canvas.clientWidth, height];
}

function drawWave(samples) {
  const [g, w, h] = canvas2d("wave", 72);
  g.strokeStyle = css("--accent");
  g.lineWidth = 1.5;
  g.beginPath();
  const step = Math.max(1, Math.floor(samples.length / w));
  for (let x = 0; x < w; x++) {
    const y = h / 2 - (samples[x * step] ?? 0) * (h / 2 - 4) * 3;
    x ? g.lineTo(x, y) : g.moveTo(x, y);
  }
  g.stroke();
}

export function drawBatteryHistory(points = []) {
  const [g, w, h] = canvas2d("spark", 64);
  g.strokeStyle = css("--line");
  for (const f of [0, 0.5, 1]) {
    g.beginPath();
    g.moveTo(0, 4 + f * (h - 8));
    g.lineTo(w, 4 + f * (h - 8));
    g.stroke();
  }
  if (points.length < 2) return;
  const t0 = points[0].t;
  const span = Math.max(points.at(-1).t - t0, 1);
  for (const [key, color] of [["phone", css("--muted")], ["glasses", css("--ink")]]) {
    g.strokeStyle = color;
    g.lineWidth = 2;
    g.beginPath();
    let first = true;
    for (const p of points) {
      if (p[key] == null || p[key] < 0) continue;
      const x = 2 + ((p.t - t0) / span) * (w - 4);
      const y = 4 + (1 - p[key] / 100) * (h - 8);
      first ? g.moveTo(x, y) : g.lineTo(x, y);
      first = false;
    }
    g.stroke();
  }
}

const deg = (v, none = "—") => (v == null ? none : `${Math.round(v)}°`);

/** Everything is computed by the hub (aura_hub/head.py); this only draws it. */
export function drawHead(head, accel) {
  if (head) {
    $("pitch").textContent = deg(head.pitch);
    $("roll").textContent = deg(head.roll);
    $("yaw").textContent = deg(head.heading, "no compass");
    $("accel").textContent = accel ? accel.map((v) => v.toFixed(1)).join(" ") : "—";
    $("rel-pitch").textContent = deg(head.rel?.pitch);
    $("rel-yaw").textContent = deg(head.rel?.yaw);
    $("rel-roll").textContent = deg(head.rel?.roll);
    $("yaw-source").textContent = head.yaw_source ?? "none";
    for (const [axis, value] of [["x", head.control?.x], ["y", head.control?.y]]) {
      const bar = $(`ctl-${axis}-bar`);
      bar.style.left = `${50 + Math.min(value ?? 0, 0) / 2}%`;
      bar.style.width = `${Math.abs(value ?? 0) / 2}%`;
      const [neg, pos] = axis === "x" ? ["left", "right"] : ["down", "up"];
      $(`ctl-${axis}`).textContent = value == null ? "—" : value === 0 ? "0%" : `${Math.abs(value)}% ${value > 0 ? pos : neg}`;
    }
  }
  drawHorizon(head?.rel ?? head);
  drawPad(head?.control);
}

/** Dot at the control output: centre = straight ahead, edges = the calibrated extremes. */
function drawPad(control) {
  const canvas = $("pad");
  const g = canvas.getContext("2d");
  const s = canvas.width;
  const m = 14;
  g.clearRect(0, 0, s, s);
  g.fillStyle = css("--card-2");
  g.beginPath();
  g.roundRect(m, m, s - 2 * m, s - 2 * m, 18);
  g.fill();
  g.strokeStyle = css("--line");
  g.lineWidth = 2;
  g.beginPath();
  g.moveTo(s / 2, m);
  g.lineTo(s / 2, s - m);
  g.moveTo(m, s / 2);
  g.lineTo(s - m, s / 2);
  g.stroke();
  if (!control) {
    g.fillStyle = css("--muted");
    g.font = "500 22px Geist, sans-serif";
    g.textAlign = "center";
    g.fillText("calibrate", s / 2, s / 2 - 14);
    return;
  }
  const half = s / 2 - m - 12;
  const x = s / 2 + ((control.x ?? 0) / 100) * half;
  const y = s / 2 - (control.y / 100) * half;
  g.fillStyle = css("--accent");
  g.globalAlpha = 0.25;
  g.beginPath();
  g.arc(x, y, 22, 0, Math.PI * 2);
  g.fill();
  g.globalAlpha = 1;
  g.beginPath();
  g.arc(x, y, 9, 0, Math.PI * 2);
  g.fill();
}

function drawHorizon(pose) {
  const rad = (d) => (d * Math.PI) / 180;
  const roll = rad(pose?.roll ?? 0);
  const pitch = rad(pose?.pitch ?? 0);
  const canvas = $("horizon");
  const g = canvas.getContext("2d");
  const s = canvas.width;
  const r = s / 2;
  g.clearRect(0, 0, s, s);
  g.save();
  g.beginPath();
  g.arc(r, r, r - 2, 0, Math.PI * 2);
  g.fillStyle = css("--card-2");
  g.fill();
  g.clip();
  g.translate(r, r);
  g.rotate(-roll);
  g.fillStyle = css("--accent");
  g.globalAlpha = 0.35;
  g.fillRect(-s, Math.max(-r, Math.min(r, (pitch / (Math.PI / 4)) * r)), s * 2, s);
  g.restore();
  g.strokeStyle = css("--ink");
  g.lineWidth = 3;
  g.beginPath();
  g.moveTo(r - 46, r);
  g.lineTo(r - 14, r);
  g.moveTo(r + 14, r);
  g.lineTo(r + 46, r);
  g.stroke();
}
