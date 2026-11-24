// 고객 화면 공통: API 호출, 큰 글씨(FR-C13), 무입력 초기화(FR-C12)
const api = async (path, body) => {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.error || "잠시 후 다시 시도해 주세요."), { data });
  return data;
};
const won = (n) => Number(n).toLocaleString("ko-KR");

// FR-C13: 큰 글씨 1.5배. 화면을 옮겨도 유지한다.
function initBigText() {
  const apply = () => document.body.classList.toggle("big", sessionStorage.getItem("big") === "1");
  // 화면마다 [큰 글씨]가 여러 개일 수 있다(고객 화면은 data-big, 기존 화면은 id="btn-big")
  document.querySelectorAll("#btn-big, [data-big]").forEach((btn) => {
    btn.onclick = () => { sessionStorage.setItem("big", sessionStorage.getItem("big") === "1" ? "0" : "1"); apply(); };
  });
  apply();
}

// FR-C12 (BUG-004): 90초 동안 입력이 없으면 10초 확인 창, 응답이 없으면 처음 화면으로
const IDLE_MS = 90000, CONFIRM_SEC = 10;
function initIdleReset(onReset) {
  const dialog = document.getElementById("idle-dialog");
  let idleTimer, countTimer;
  const reset = () => {
    clearTimeout(idleTimer); clearInterval(countTimer);
    if (dialog.open) dialog.close();
    idleTimer = setTimeout(ask, IDLE_MS);
  };
  const ask = () => {
    let left = CONFIRM_SEC;
    document.getElementById("idle-sec").textContent = left;
    dialog.showModal();
    countTimer = setInterval(() => {
      left -= 1;
      document.getElementById("idle-sec").textContent = left;
      if (left <= 0) { clearInterval(countTimer); onReset(); }
    }, 1000);
  };
  document.getElementById("idle-continue").onclick = reset;
  ["pointerdown", "keydown"].forEach((e) => document.addEventListener(e, () => { if (!dialog.open) reset(); }, true));
  reset();
  return { reset, ask };
}

// 터치 화면: 길게 눌러 뜨는 메뉴를 막는다(입력 칸은 제외)
document.addEventListener("contextmenu", (e) => { if (!e.target.closest("input, textarea")) e.preventDefault(); });

function goHome() { sessionStorage.removeItem("cart"); location.href = "/"; }

// FR-V12: 마이크 권한 거부는 이 브라우저에만 적용하고 터치 주문은 유지한다.
async function microphoneDenied() {
  try { return (await navigator.permissions.query({ name: "microphone" })).state === "denied"; }
  catch (_) { return false; }
}
async function guardMicrophoneUI() {
  if (!await microphoneDenied()) return;
  document.querySelectorAll('[data-voice], #rec').forEach((button) => { button.disabled = true; });
  document.querySelectorAll('a[href="/voice"]').forEach((link) => {
    link.setAttribute("aria-disabled", "true"); link.setAttribute("tabindex", "-1");
    link.style.opacity = "0.5"; link.style.pointerEvents = "none";
    link.addEventListener("click", (event) => event.preventDefault());
  });
  if (document.querySelector('[data-voice], #rec, a[href="/voice"]')) {
    let message = document.getElementById("microphone-fallback");
    if (!message) { message = document.createElement("p"); message.id = "microphone-fallback";
      message.setAttribute("role", "status"); document.querySelector("main").append(message); }
    message.textContent = "지금은 터치로 주문해 주세요";
  }
}
document.addEventListener("DOMContentLoaded", guardMicrophoneUI);
