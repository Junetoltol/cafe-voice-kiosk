// CustomerOrderUI: SCR-02~06 (FR-C02~C14)
const S = { menus: {}, cart: JSON.parse(sessionStorage.getItem("cart") || "[]"), current: null, qty: 1,
            choice: {}, requestId: null, quotedTotal: null };
const $ = (id) => document.getElementById(id);

// FR-C10: 주문번호를 10초간 표시한 뒤 대기 화면으로(설계서 SCR-06: 남은 시간 표시)
const DONE_SEC = 10;
function countdownHome(sec) {
  $("done-sec").textContent = sec;
  if (sec <= 0) return goHome();
  setTimeout(() => countdownHome(sec - 1), 1000);
}

function show(id) {
  ["scr-02", "scr-04", "scr-05", "scr-06"].forEach((s) => ($(s).hidden = s !== id));
  document.querySelector("main").dataset.screen = id.toUpperCase();
  window.scrollTo(0, 0);
}

async function loadMenu() {  // IF-07: 3초 폴링으로 품절 반영
  try {
    const { categories } = await api("/api/menu");
    S.menus = {};
    categories.forEach((c) => c.items.forEach((m) => (S.menus[m.id] = m)));
    document.querySelectorAll(".menu-card").forEach((b) => {
      const m = S.menus[b.dataset.id];
      if (!m) { b.disabled = true; return; }
      b.disabled = m.sold_out;
      b.querySelector(".label").textContent = `${m.name} · ${won(m.price)}원${m.sold_out ? " · 품절" : ""}`;
      const img = b.querySelector("img");
      // 관리자가 사진을 바꾸면 3초 안에 반영(FR-A05). 기본 이미지로 대체된 뒤에도 다시 불러오지 않게
      // 화면의 src가 아니라 서버가 준 주소(data-url)와 비교한다
      if (img && m.photo_url && img.dataset.url !== m.photo_url) {
        img.dataset.url = m.photo_url;
        img.onerror = () => { img.onerror = null; img.src = "/static/img/menu/default.svg"; };
        img.src = m.photo_url;
      }
    });
  } catch (e) {}
}

const persist = () => sessionStorage.setItem("cart", JSON.stringify(S.cart));
const optionsOf = (m, ids) => m.option_groups.flatMap((g) => g.items).filter((o) => ids.includes(o.id));
const unitPrice = (m, ids) => m.price + optionsOf(m, ids).reduce((s, o) => s + o.extra_price, 0);

// ---------- SCR-03 옵션 ----------
function openOptions(m) {
  S.current = m; S.qty = 1;
  $("opt-name").textContent = m.name;
  $("opt-error").textContent = "";
  $("opt-groups").innerHTML = m.option_groups.map((g) => `
    <fieldset><legend>${g.name}${g.required ? " (필수)" : ` (최대 ${g.max_select}개)`}</legend>
    ${g.items.map((o) => `<label class="opt ${o.sold_out ? "off" : ""}">
      <input type="${g.max_select === 1 ? "radio" : "checkbox"}" name="g${g.id}" value="${o.id}"
        ${o.is_default && !o.sold_out ? "checked" : ""} ${o.sold_out ? "disabled" : ""}>
      ${o.name}${o.extra_price ? ` +${won(o.extra_price)}원` : ""}${o.sold_out ? " (품절)" : ""}</label>`).join("")}
    </fieldset>`).join("");
  updateOptionPrice();
  $("scr-03").showModal();
}
function pickedIds() { return [...$("opt-groups").querySelectorAll("input:checked")].map((i) => +i.value); }
function updateOptionPrice() {
  $("opt-qty").textContent = S.qty;
  $("opt-price").textContent = won(unitPrice(S.current, pickedIds()) * S.qty);
}
function addCurrent() {
  const m = S.current, ids = pickedIds();
  for (const g of m.option_groups) {
    const n = ids.filter((id) => g.items.some((o) => o.id === id)).length;
    if (g.required && n === 0) return ($("opt-error").textContent = `${g.name}을(를) 골라 주세요.`);
    if (n > g.max_select) return ($("opt-error").textContent = `${g.name}은(는) ${g.max_select}개까지 고를 수 있어요.`);
  }
  addLine(m.id, ids, S.qty);
  $("scr-03").close();
}
function addLine(menuId, ids, qty, voice = false) {
  const key = `${menuId}:${[...ids].sort().join(",")}`;
  const line = S.cart.find((l) => l.key === key);
  if (line) line.quantity = Math.min(9, line.quantity + qty);
  else S.cart.push({ key, menu_id: menuId, option_ids: ids, quantity: Math.min(9, qty), voice });
  persist(); renderCart();
}

// ---------- SCR-04 장바구니 ----------
function lineHtml(l, editable) {
  const m = S.menus[l.menu_id]; if (!m) return "";
  const opts = optionsOf(m, l.option_ids).map((o) => o.name).join(", ");
  return `<li><b>${m.name}</b> ${opts ? `<small>${opts}</small>` : ""}
    <span class="qty">${editable ? `<button class="small" data-dec="${l.key}" aria-label="줄이기">−</button>` : ""}
    ${l.quantity}개 ${editable ? `<button class="small" data-inc="${l.key}" aria-label="늘리기">+</button>
    <button class="small" data-del="${l.key}">삭제</button>` : ""}</span>
    <span>${won(unitPrice(m, l.option_ids) * l.quantity)}원</span></li>`;
}
function renderCart() {
  S.cart = S.cart.filter((l) => S.menus[l.menu_id] || !Object.keys(S.menus).length);
  const total = S.cart.reduce((s, l) => s + (S.menus[l.menu_id] ? unitPrice(S.menus[l.menu_id], l.option_ids) * l.quantity : 0), 0);
  $("cart-count").textContent = S.cart.reduce((s, l) => s + l.quantity, 0);
  $("cart-total").textContent = $("cart-sum").textContent = won(total);
  $("go-cart").disabled = $("clear-cart").disabled = S.cart.length === 0;
  $("go-confirm").disabled = $("go-confirm-bar").disabled = S.cart.length === 0;  // FR-C07
  $("cart-lines").innerHTML = S.cart.map((l) => lineHtml(l, true)).join("") || "<li>장바구니가 비어 있습니다.</li>";
}

// ---------- SCR-05 확인·결제 ----------
async function goConfirm() {
  $("cart-error").textContent = "";
  try {  // FR-C14: 최신 품절·가격으로 다시 계산
    const q = await api("/api/cart/quote", { cart: S.cart });
    S.quotedTotal = q.total; S.requestId = crypto.randomUUID(); S.choice = {};
    document.querySelectorAll(".choice button").forEach((b) => b.classList.remove("on"));
    setPayEnabled(false);
    $("confirm-lines").innerHTML = S.cart.map((l) => lineHtml(l, false)).join("");
    $("confirm-sum").textContent = won(q.total);
    $("pay-error").textContent = "";
    show("scr-05");
  } catch (e) {  // 품절·가격 변경 안내는 장바구니 화면에서 보여 준다(5장 SCR-04 예외)
    show("scr-04"); $("cart-error").textContent = e.message; loadMenu().then(renderCart);
  }
}
function setPayEnabled(on) {
  document.querySelectorAll("[data-pay]").forEach((b) => (b.disabled = !on));
  $("pay-hint").textContent = on ? "결제 방법을 누르면 바로 결제됩니다." : "먼저 매장/포장을 골라 주세요.";
}
async function pay(method) {
  if (!S.choice.order_type) return ($("pay-error").textContent = "먼저 매장/포장을 골라 주세요.");
  S.choice.payment_method = method;
  // SAF-02: 저장이 끝날 때까지 SCR-05의 모든 버튼을 잠근다
  const buttons = [...$("scr-05").querySelectorAll("button")];
  buttons.forEach((b) => (b.disabled = true));
  $("pay-error").textContent = "";
  $("pay-hint").textContent = "주문을 저장하고 있어요.";
  try {
    const r = await api("/api/orders", { cart: S.cart, request_id: S.requestId, expected_total: S.quotedTotal,
      voice: S.cart.some((l) => l.voice), ...S.choice });
    S.cart = []; persist();
    $("order-no").textContent = r.order_no;
    show("scr-06");
    countdownHome(DONE_SEC);
  } catch (e) {
    $("pay-error").textContent = e.message;
    buttons.forEach((b) => (b.disabled = false));
    setPayEnabled(true);
  }
}

// ---------- 카테고리 탭 ----------
function showTab(id) {
  document.querySelectorAll(".tab").forEach((t) => {
    const on = t.dataset.tab === id;
    t.classList.toggle("on", on); t.setAttribute("aria-selected", on);
  });
  document.querySelectorAll(".category").forEach((c) => (c.hidden = c.id !== id));
  showPage($(id), 0);
}
// ---------- 쪽 넘김(9개씩) ----------
function showPage(cat, page) {
  const pages = +cat.dataset.pages || 1;
  page = Math.min(pages - 1, Math.max(0, page));
  cat.dataset.page = page;
  cat.querySelectorAll(".menu-card").forEach((c) => (c.hidden = +c.dataset.page !== page));
  const pager = cat.querySelector(".pager");
  if (pager) {
    pager.querySelector("b").textContent = page + 1;
    pager.querySelector('[data-page-step="-1"]').disabled = page === 0;
    pager.querySelector('[data-page-step="1"]').disabled = page === pages - 1;
  }
  window.scrollTo(0, 0);
}
// ---------- 말로 주문(UI-7) ----------
async function checkVoice() {
  try {
    const r = await (await fetch("/voice/status")).json();
    const denied = await microphoneDenied();
    document.querySelectorAll("[data-voice]").forEach((b) => (b.disabled = !r.available || denied));
  } catch (e) {}
}

// ---------- 이벤트 ----------
document.addEventListener("click", (e) => {
  const b = e.target.closest("button, a"); if (!b) return;
  const find = (k) => S.cart.find((l) => l.key === k);
  if (b.classList.contains("menu-card")) openOptions(S.menus[b.dataset.id]);
  else if (b.dataset.qty) { S.qty = Math.min(9, Math.max(1, S.qty + +b.dataset.qty)); updateOptionPrice(); }  // FR-C05
  else if (b.dataset.inc) { const l = find(b.dataset.inc); l.quantity = Math.min(9, l.quantity + 1); persist(); renderCart(); }
  else if (b.dataset.dec) { const l = find(b.dataset.dec); if (l.quantity > 1) l.quantity--; persist(); renderCart(); }
  else if (b.dataset.del) { S.cart = S.cart.filter((l) => l.key !== b.dataset.del); persist(); renderCart(); }
  else if (b.dataset.show) show(b.dataset.show);
  else if (b.dataset.tab) showTab(b.dataset.tab);
  else if (b.dataset.pay) pay(b.dataset.pay);
  else if (b.dataset.pageStep) { const cat = b.closest(".category"); showPage(cat, +cat.dataset.page + +b.dataset.pageStep); }
  else if (b.hasAttribute("data-voice")) { persist(); location.href = "/voice"; }
  else if (b.hasAttribute("data-close")) b.closest("dialog").close();
  else if (b.parentElement.classList.contains("choice")) {
    b.parentElement.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
    S.choice[b.parentElement.dataset.group] = b.dataset.value;
    if (b.parentElement.dataset.group === "order_type") { setPayEnabled(true); $("pay-error").textContent = ""; }
  } else if (b.hasAttribute("data-confirm-home") && S.cart.length && !confirmHome(e)) e.preventDefault();
});
// 5장 SCR-04 [전체 삭제]: [처음으로]처럼 한 번 더 눌러야 지운다
let clearArmed = false, clearTimer = 0;
$("clear-cart").onclick = () => {
  const b = $("clear-cart");
  clearTimeout(clearTimer);  // 앞에서 건 4초 타이머가 새 확인 상태를 일찍 풀지 않게
  if (!clearArmed) {
    clearArmed = true; b.textContent = "한 번 더 누르면 모두 지워집니다";
    clearTimer = setTimeout(() => { clearArmed = false; b.textContent = "전체 삭제"; }, 4000);
    return;
  }
  clearArmed = false; b.textContent = "전체 삭제";
  S.cart = []; persist(); renderCart();
};
// FR-C11 / UI-7: 장바구니가 있으면 처음으로 가기 전에 한 번 더 누르게 한다(브라우저 대화상자 대신)
let homeArmed = false;
function confirmHome(e) {
  const a = e.target.closest("a");
  if (homeArmed) { sessionStorage.removeItem("cart"); return true; }
  homeArmed = true; a.textContent = "한 번 더 누르면 장바구니가 비워집니다";
  setTimeout(() => { homeArmed = false; a.textContent = "처음으로"; }, 4000);
  return false;
}
$("scr-03").addEventListener("change", updateOptionPrice);
$("opt-add").onclick = addCurrent;
$("go-cart").onclick = () => show("scr-04");
$("go-confirm").onclick = goConfirm;
$("go-confirm-bar").onclick = goConfirm;

initBigText(); checkVoice();
initIdleReset(goHome);
loadMenu().then(() => { renderCart(); if (S.cart.length && location.hash === "#cart") show("scr-04"); });
setInterval(() => { loadMenu(); checkVoice(); }, 3000);  // 관리자가 음성 주문을 켜고 끄면 3초 안에 반영
