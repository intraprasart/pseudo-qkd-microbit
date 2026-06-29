/* Dashboard client: speaks WebSocket to the server, drives the REST API. */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const api = (path, body) =>
    fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    }).then((r) => r.json());

  // --- elements ----------------------------------------------------------
  const el = {
    modeBadge: $("modeBadge"),
    statusLine: $("statusLine"),
    nodeAlice: $("nodeAlice"), nodeBob: $("nodeBob"),
    wireAlice: $("wireAlice"), wireBob: $("wireBob"),
    btnConnect: $("btnConnect"), btnStart: $("btnStart"),
    btnStep: $("btnStep"), btnStop: $("btnStop"),
    rounds: $("rounds"), noise: $("noise"), noiseVal: $("noiseVal"),
    eve: $("eve"), mode: $("mode"),
    progressBar: $("progressBar"), progressLabel: $("progressLabel"),
    sRaw: $("sRaw"), sKept: $("sKept"), sDiscard: $("sDiscard"), sKey: $("sKey"),
    qberVal: $("qberVal"), qberFill: $("qberFill"), eveVerdict: $("eveVerdict"),
    kQkd: $("kQkd"), kPqc: $("kPqc"), kFinal: $("kFinal"),
    kPlain: $("kPlain"), kCipher: $("kCipher"),
    timelineBody: $("timelineBody"),
    logbox: $("logbox"), btnClearLog: $("btnClearLog"),
  };

  let connections = { ALICE: false, BOB: false };
  let running = false;
  let mode = "auto";

  // --- WebSocket ---------------------------------------------------------
  function connectWS() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.onmessage = (e) => handleEvent(JSON.parse(e.data));
    ws.onclose = () => {
      setStatus("Disconnected from server — retrying…", true);
      setTimeout(connectWS, 1500);
    };
  }

  function handleEvent({ type, payload }) {
    switch (type) {
      case "status": return onStatus(payload);
      case "connections": return onConnections(payload);
      case "session_state": return onSessionState(payload);
      case "round": return onRound(payload);
      case "summary": return onSummary(payload);
      case "ble_line": return onBleLine(payload);
    }
  }

  // --- handlers ----------------------------------------------------------
  function onStatus(p) {
    if (p.mode) el.modeBadge.textContent = "mode: " + p.mode;
    if (p.error) setStatus("⚠ " + p.error, true);
    else if (p.message) setStatus(p.message, false);
  }

  function onConnections(c) {
    connections = c;
    toggleNode(el.nodeAlice, el.wireAlice, c.ALICE);
    toggleNode(el.nodeBob, el.wireBob, c.BOB);
    refreshButtons();
  }

  function toggleNode(node, wire, on) {
    node.classList.toggle("online", on);
    node.querySelector(".dot").classList.toggle("on", on);
    wire.classList.toggle("live", on);
  }

  function onSessionState(p) {
    if (p.status) running = p.status === "running";
    if (p.message && p.status === "error") setStatus("⚠ " + p.message, true);
    if (p.progress) {
      const { done, total } = p.progress;
      el.progressBar.style.width = total ? (100 * done / total) + "%" : "0%";
      const label = {
        running: `Round ${done} / ${total}`,
        complete: `Complete · ${done} rounds`,
        aborted: `Stopped at round ${done}`,
        error: `Error after ${done} rounds`,
      }[p.status] || `${done} / ${total}`;
      el.progressLabel.textContent = label;
    }
    if (p.status && p.status !== "running") running = false;
    refreshButtons();
  }

  function decisionPill(keep) {
    return keep
      ? `<span class="pill match">KEEP</span>`
      : `<span class="pill nomatch">DROP</span>`;
  }

  function onRound(r) {
    const tr = document.createElement("tr");
    if (!r.kept) tr.classList.add("discarded");
    if (r.error) tr.classList.add("errorrow");
    if (r.decisions_agree === false) tr.classList.add("errorrow");
    let result = r.kept
      ? (r.error ? `<span class="tag err">error</span>` : `<span class="tag keep">kept</span>`)
      : `<span class="tag drop">discard</span>`;
    if (r.decisions_agree === false) result += `<span class="tag err">mismatch</span>`;
    if (r.eve_intercepted) result += `<span class="tag eve">Eve</span>`;
    tr.innerHTML = `
      <td>${r.round}</td>
      <td class="mono">${r.alice_bit}</td>
      <td><span class="basis ${r.alice_basis}">${r.alice_basis}</span></td>
      <td><span class="basis ${r.bob_basis}">${r.bob_basis}</span></td>
      <td class="mono">${r.bob_bit}</td>
      <td>${decisionPill(r.alice_keep)}</td>
      <td>${decisionPill(r.bob_keep)}</td>
      <td>${result}</td>`;
    el.timelineBody.appendChild(tr);
    tr.scrollIntoView({ block: "nearest" });
  }

  function onSummary(s) {
    el.sRaw.textContent = s.raw_pulses;
    el.sKept.textContent = s.kept_bits;
    el.sDiscard.textContent = s.discarded_bits;
    el.sKey.textContent = s.key_length + " bits";

    const pct = (s.qber * 100).toFixed(1) + "%";
    el.qberVal.textContent = pct;
    el.qberFill.style.width = Math.min(100, s.qber * 100 * 3) + "%";
    el.qberFill.style.background = s.eve_detected ? "var(--bad)"
      : s.qber > 0.05 ? "var(--warn)" : "var(--good)";

    if (s.eve_detected) {
      el.eveVerdict.className = "verdict compromised";
      el.eveVerdict.textContent = `⚠ QBER ${pct} exceeds alarm — channel likely compromised`
        + (s.eve_enabled ? " (Eve was active)" : "");
    } else {
      el.eveVerdict.className = "verdict secure";
      el.eveVerdict.textContent = `✓ QBER ${pct} within tolerance — key accepted`
        + (s.eve_enabled ? " (Eve active but undetected this run)" : "");
    }

    const k = s.hybrid_key || {};
    el.kQkd.textContent = trim(k.pseudo_qkd_key_hex);
    el.kPqc.textContent = trim(k.pqc_secret_hex);
    el.kFinal.textContent = k.final_key_hex || "–";
    el.kPlain.textContent = k.demo_plaintext || "–";
    el.kCipher.textContent = trim(k.demo_ciphertext_hex);
  }

  function onBleLine(p) {
    const div = document.createElement("div");
    const role = (p.role || "").toLowerCase();
    const tx = p.line.startsWith(">>");
    div.className = `logline ${role}` + (tx ? " tx" : "");
    div.innerHTML = `<span class="role">[${p.role}]</span> ${escapeHtml(p.line)}`;
    el.logbox.appendChild(div);
    el.logbox.scrollTop = el.logbox.scrollHeight;
    while (el.logbox.childElementCount > 400) el.logbox.removeChild(el.logbox.firstChild);
  }

  // --- helpers -----------------------------------------------------------
  function trim(hex) {
    if (!hex) return "–";
    return hex.length > 32 ? hex.slice(0, 32) + "…" : hex;
  }
  function escapeHtml(s) {
    return s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
  }
  function setStatus(text, err) {
    el.statusLine.textContent = text;
    el.statusLine.classList.toggle("err", !!err);
  }
  function bothReady() { return connections.ALICE && connections.BOB; }

  function refreshButtons() {
    const ready = bothReady();
    el.btnStart.disabled = !ready || running;
    el.btnStop.disabled = !running;
    el.btnStep.disabled = !(running && mode === "step");
    el.btnConnect.disabled = ready;
    el.btnConnect.textContent = ready ? "micro:bits connected" : "Connect micro:bits";
  }

  // --- wiring ------------------------------------------------------------
  el.noise.addEventListener("input", () => { el.noiseVal.textContent = el.noise.value + "%"; });
  el.btnConnect.addEventListener("click", () => {
    setStatus("Connecting…", false);
    api("/api/connect");
  });
  el.btnStart.addEventListener("click", () => {
    el.timelineBody.innerHTML = "";
    mode = el.mode.value;
    api("/api/session/start", {
      rounds: parseInt(el.rounds.value, 10) || 16,
      noise: (parseInt(el.noise.value, 10) || 0) / 100,
      eve_enabled: el.eve.checked,
      mode: el.mode.value,
    }).then((res) => { if (res && res.ok === false) setStatus("⚠ " + res.error, true); });
  });
  el.btnStep.addEventListener("click", () => api("/api/session/step"));
  el.btnStop.addEventListener("click", () => api("/api/session/stop"));
  el.btnClearLog.addEventListener("click", () => { el.logbox.innerHTML = ""; });

  connectWS();
})();
