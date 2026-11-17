// StaffOrderUI: SCR-09 (FR-S01~S04). 1초 폴링(IF-05)
const NEXT = { "접수": "준비완료", "준비완료": "수령완료" };
let version = -1, sound = false, firstLoad = true, armed = null;
const seen = new Set();

async function call(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body) } : {});
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}
function beep() {
  if (!sound) return;
  const ctx = new AudioContext(), o = ctx.createOscillator();
  o.connect(ctx.destination); o.frequency.value = 880; o.start(); o.stop(ctx.currentTime + 0.3);
}
function card(o) {
  // BUG-003: 처음 열었을 때 이미 있던 주문은 강조하지 않는다.
  const isNew = !firstLoad && !seen.has(o.id); seen.add(o.id);
  if (isNew) beep();
  const items = o.items.map((i) => `<li>${i.name} × ${i.quantity}${i.options.length ? ` <small>(${i.options.join(", ")})</small>` : ""}</li>`).join("");
  return `<article class="ticket ${isNew ? "new" : ""}">
    <h3>${o.order_no_text} <small>${o.order_type}${o.is_voice_order ? " · 음성" : ""} · ${o.created_at.slice(11, 16)}</small></h3>
    <ul>${items}</ul>
    <button class="action" data-id="${o.id}" data-action="advance">${NEXT[o.status]}</button>
    ${o.status === "접수" ? `<button class="small" data-id="${o.id}" data-action="cancel">${armed === o.id ? "한 번 더 누르면 취소" : "취소"}</button>` : ""}
  </article>`;
}
async function poll() {
  try {
    const d = await call(`/api/staff/orders?since=${version}`);
    if (!d.changed) return;
    version = d.version;
    for (const s of Object.keys(NEXT)) {
      const list = d.orders.filter((o) => o.status === s);
      document.getElementById(`col-${s}`).innerHTML = list.map(card).join("");
      document.getElementById(`n-${s}`).textContent = `(${list.length})`;
    }
    firstLoad = false;
  } catch (e) { console.error(e); }
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button[data-action]"); if (!b) return;
  const id = +b.dataset.id;
  if (b.dataset.action === "cancel" && armed !== id) {  // FR-S04: 두 번 눌러 취소(대화상자 대신)
    armed = id; b.textContent = "한 번 더 누르면 취소"; setTimeout(() => { armed = null; version = -1; }, 4000); return;
  }
  try { await call(`/api/staff/orders/${id}/status`, { action: b.dataset.action, reason: "직원 취소" }); }
  catch (err) { alert(err.message); }
  armed = null; version = -1; poll();
});
document.getElementById("sound").onclick = (e) => { sound = !sound; e.target.textContent = sound ? "알림음 끄기" : "알림음 켜기"; };
poll(); setInterval(poll, 1000);
