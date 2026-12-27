(() => {
  const root = document.getElementById("auction");
  if (!root) return;

  const live = (name) => root.ownerDocument.querySelector(`[data-live="${name}"]`);
  const me = root.dataset.username;
  let leader = root.dataset.leader;
  let endsAt = new Date(root.dataset.endsAt);
  let clockOffset = new Date(root.dataset.serverNow) - Date.now();
  let retryDelay = 1000;

  const OUTBID_KEY = "aukcje-outbid";
  if (sessionStorage.getItem(OUTBID_KEY)) {
    sessionStorage.removeItem(OUTBID_KEY);
    showToast("Ktoś przebił twoją ofertę!");
  }

  function showToast(text) {
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = text;
    document.body.append(toast);
    setTimeout(() => toast.remove(), 4000);
  }

  function flash(element) {
    element.classList.remove("flash");
    void element.offsetWidth;
    element.classList.add("flash");
  }

  function formatLeft(ms) {
    const total = Math.max(0, Math.floor(ms / 1000));
    const days = Math.floor(total / 86400);
    const hours = Math.floor((total % 86400) / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    const seconds = total % 60;
    if (days > 0) return `${days} d ${hours} h`;
    if (hours > 0) return `${hours} h ${String(minutes).padStart(2, "0")} min`;
    return `${minutes} min ${String(seconds).padStart(2, "0")} s`;
  }

  function tick() {
    const clock = live("clock");
    if (!clock) return;
    const left = endsAt - (Date.now() + clockOffset);
    clock.textContent = left > 0 ? formatLeft(left) : "chwilę (odśwież stronę)";
  }

  function addBidRow(bid) {
    const row = document.createElement("tr");
    row.className = "fresh";
    const who = document.createElement("td");
    const paddle = document.createElement("span");
    paddle.className = "paddle-mini";
    paddle.textContent = `#${bid.bidder_id}`;
    who.append(paddle, document.createTextNode(bid.bidder));
    row.append(who);
    for (const [text, css] of [[`${bid.amount} zł`, "num"], [bid.created_at, ""]]) {
      const cell = document.createElement("td");
      cell.textContent = text;
      if (css) cell.className = css;
      row.append(cell);
    }
    live("bids").prepend(row);
    live("bids-table").hidden = false;
    live("no-bids")?.remove();
  }

  function applyBid(data) {
    const wasLeading = me && leader === me;
    leader = data.leader;
    endsAt = new Date(data.ends_at);
    clockOffset = new Date(data.server_now) - Date.now();

    live("price").textContent = data.price;
    flash(live("price"));
    live("count").textContent = data.bid_count;
    live("leader").textContent = data.leader;
    live("leader-paddle").textContent = `#${data.leader_id}`;
    live("leader-line").hidden = false;
    live("leader-text").hidden = false;
    live("no-leader").hidden = true;
    live("minimum").textContent = data.minimum_display;
    live("ends").textContent = new Date(data.ends_at).toLocaleString("pl-PL", {
      day: "numeric", month: "long", hour: "2-digit", minute: "2-digit",
    });
    addBidRow(data.bid);

    const input = root.querySelector('input[name="amount"]');
    if (input) {
      input.min = data.minimum;
      if (Number(input.value) < Number(data.minimum)) input.value = data.minimum;
    }

    if (wasLeading && data.leader !== me) {
      sessionStorage.setItem(OUTBID_KEY, "1");
      window.location.reload();
    }
    tick();
  }

  function connect() {
    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${scheme}://${window.location.host}${root.dataset.wsPath}`);
    socket.addEventListener("open", () => {
      retryDelay = 1000;
      live("status").classList.add("on");
    });
    socket.addEventListener("message", (event) => {
      const data = JSON.parse(event.data);
      if (data.type === "bid") applyBid(data);
      if (data.type === "ended") window.location.reload();
    });
    socket.addEventListener("close", () => {
      live("status").classList.remove("on");
      setTimeout(connect, retryDelay);
      retryDelay = Math.min(retryDelay * 2, 30000);
    });
  }

  tick();
  setInterval(tick, 1000);
  connect();
})();
