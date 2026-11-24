// VoiceOrderUI: SCR-07~08 (FR-V01~V13). 녹음은 메모리에서만 다루고 저장하지 않는다.
const V = { menus: {}, result: null, fails: 0, blocked: false };
const $ = (id) => document.getElementById(id);
const MAX_SEC = 10, SILENCE_SEC = 2, MAX_FAILS = 2;

async function loadMenus() {
  const { categories } = await api("/api/menu");
  categories.forEach((c) => c.items.forEach((m) => (V.menus[m.id] = m)));
}
const say = (text) => {  // FR-V08 로컬 TTS (TBD-06: 지원 안 하면 화면 안내만)
  if ("speechSynthesis" in window) { const u = new SpeechSynthesisUtterance(text); u.lang = "ko-KR"; speechSynthesis.speak(u); }
};

// 16 kHz 모노 WAV로 녹음(IF-02). 2초 침묵 또는 10초가 지나면 끝(FR-V02), 음량 표시(FR-V03)
async function record() {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const ctx = new AudioContext({ sampleRate: 16000 });
  const src = ctx.createMediaStreamSource(stream), proc = ctx.createScriptProcessor(4096, 1, 1);
  const chunks = []; let quiet = 0, heard = false; const start = Date.now();
  return new Promise((resolve) => {
    proc.onaudioprocess = (e) => {
      const d = new Float32Array(e.inputBuffer.getChannelData(0)); chunks.push(d);
      const rms = Math.sqrt(d.reduce((s, x) => s + x * x, 0) / d.length);
      $("level").value = Math.min(1, rms * 8);
      if (rms > 0.02) { heard = true; quiet = 0; } else quiet += d.length / 16000;
      if ((heard && quiet > SILENCE_SEC) || Date.now() - start > MAX_SEC * 1000) {
        proc.disconnect(); src.disconnect(); stream.getTracks().forEach((t) => t.stop()); ctx.close();
        $("level").value = 0; resolve(encodeWav(chunks, 16000));
      }
    };
    src.connect(proc); proc.connect(ctx.destination);
  });
}
function encodeWav(chunks, rate) {
  const len = chunks.reduce((s, c) => s + c.length, 0), buf = new ArrayBuffer(44 + len * 2), v = new DataView(buf);
  const w = (o, s) => [...s].forEach((ch, i) => v.setUint8(o + i, ch.charCodeAt(0)));
  w(0, "RIFF"); v.setUint32(4, 36 + len * 2, true); w(8, "WAVE"); w(12, "fmt "); v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, len * 2, true);
  let o = 44; for (const c of chunks) for (const x of c) { v.setInt16(o, Math.max(-1, Math.min(1, x)) * 0x7fff, true); o += 2; }
  return new Blob([buf], { type: "audio/wav" });
}

async function listen() {
  $("last-heard").hidden = true;
  $("last-heard").textContent = "";
  $("rec").disabled = true; $("rec-state").textContent = "듣고 있어요…";
  try {
    const wav = await record();
    $("rec-state").textContent = "알아듣는 중…";
    const res = await fetch("/voice/transcribe", { method: "POST", body: wav });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    showResult(data);
  } catch (e) {  // FR-V12: 마이크·모델 장애 → 터치 전환
    V.blocked = true;
    $("rec-state").textContent = "지금은 터치로 주문해 주세요";
  } finally { $("rec").disabled = V.blocked; }
}

function showResult(data) {
  V.result = data;
  $("last-heard").textContent = data.text ? `들은 말: ${data.text}` : "들은 말이 없어요.";
  $("last-heard").hidden = false;
  if (!data.items.length) {
    V.fails += 1;  // FR-V10: 연속 실패 시 터치 안내
    const msg = V.fails >= MAX_FAILS ? "알아듣지 못했어요. 터치로 주문해 주세요." : "알아듣지 못했어요. 다시 말씀해 주세요.";
    $("rec-state").textContent = msg; say(msg);
    return;
  }
  V.fails = 0;
  $("heard").textContent = data.text;
  $("candidates").innerHTML = data.items.map((it, i) => {
    const m = V.menus[it.menu_id];
    const opts = m.option_groups.flatMap((g) => g.items).filter((o) => it.option_ids.includes(o.id));
    const price = (m.price + opts.reduce((s, o) => s + o.extra_price, 0)) * it.quantity;
    return `<li><label><input type="checkbox" data-i="${i}" checked> <b>${m.name}</b>
      <small>${opts.map((o) => o.name).join(", ")}</small> ${it.quantity}개 · ${won(price)}원</label>
      ${it.notes.length ? `<small class="note">말씀하지 않아 기본으로 골랐어요: ${it.notes.join(", ")}</small>` : ""}</li>`;  // BUG-002, FR-V07
  }).join("");
  const notes = [];
  if (data.excluded.length) notes.push(`${data.excluded.join(", ")}은(는) 품절이라 뺐어요.`);  // FR-V11
  if (data.partial) notes.push("일부만 알아들었어요. 빠진 메뉴는 터치로 추가해 주세요.");  // FR-V13
  $("voice-note").textContent = notes.join(" ");
  updateSum();
  $("scr-07").hidden = true; $("scr-08").hidden = false;
  say(`${data.items.map((it) => `${V.menus[it.menu_id].name} ${it.quantity}개`).join(", ")} 맞으면 담기를 눌러 주세요.`);
}
function checked() { return [...$("candidates").querySelectorAll("input:checked")].map((c) => V.result.items[+c.dataset.i]); }
function updateSum() {
  $("voice-sum").textContent = won(checked().reduce((s, it) => {
    const m = V.menus[it.menu_id];
    const extra = m.option_groups.flatMap((g) => g.items).filter((o) => it.option_ids.includes(o.id)).reduce((a, o) => a + o.extra_price, 0);
    return s + (m.price + extra) * it.quantity;
  }, 0));
}
function toCart() {  // FR-V09: 확인한 항목만 공통 장바구니(SCR-04)로
  const cart = JSON.parse(sessionStorage.getItem("cart") || "[]");
  checked().forEach((it) => {
    const key = `${it.menu_id}:${[...it.option_ids].sort().join(",")}`;
    const line = cart.find((l) => l.key === key);
    if (line) line.quantity = Math.min(9, line.quantity + it.quantity);
    else cart.push({ key, menu_id: it.menu_id, option_ids: it.option_ids, quantity: it.quantity, voice: true });
  });
  sessionStorage.setItem("cart", JSON.stringify(cart));
  location.href = "/menu#cart";
}

$("rec").onclick = listen;
$("test-run").onclick = async () => showResult(await api("/voice/match", { text: $("test-text").value }));
$("candidates").addEventListener("change", updateSum);
$("again").onclick = () => { $("scr-08").hidden = true; $("scr-07").hidden = false; };
$("to-cart").onclick = toCart;
initIdleReset(goHome);
initBigText();
loadMenus();
if (!$("rec").disabled) say("버튼을 누르고 주문하실 메뉴를 말씀해 주세요.");  // FR-V01
