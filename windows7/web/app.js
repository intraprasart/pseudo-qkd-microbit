/* Win7 dashboard — polls /api/state (no WebSocket, works on older browsers). */
(function () {
  "use strict";

  function $(id) { return document.getElementById(id); }
  function api(path, body) {
    return fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : "{}"
    }).then(function (r) { return r.json(); }).catch(function () { return {}; });
  }

  var el = {
    modeBadge: $("modeBadge"), statusLine: $("statusLine"),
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
    timelineBody: $("timelineBody"), logbox: $("logbox")
  };

  var renderedRounds = 0;
  var renderedLog = 0;
  var lastSummaryId = null;
  var mode = "auto";
  var connected = { ALICE: false, BOB: false };

  function trim(hex) {
    if (!hex) return "–";
    return hex.length > 32 ? hex.slice(0, 32) + "…" : hex;
  }
  function esc(s) {
    return String(s).replace(/[&<>]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c];
    });
  }
  function toggleNode(node, wire, on) {
    node.classList.toggle("online", on);
    node.querySelector(".dot").classList.toggle("on", on);
    wire.classList.toggle("live", on);
  }
  function decisionPill(keep) {
    return keep ? '<span class="pill match">KEEP</span>'
                : '<span class="pill nomatch">DROP</span>';
  }

  function renderRound(r) {
    var tr = document.createElement("tr");
    if (!r.kept) tr.classList.add("discarded");
    if (r.error || r.decisions_agree === false) tr.classList.add("errorrow");
    var result = r.kept
      ? (r.error ? '<span class="tag err">error</span>' : '<span class="tag keep">kept</span>')
      : '<span class="tag drop">discard</span>';
    if (r.decisions_agree === false) result += '<span class="tag err">mismatch</span>';
    if (r.eve_intercepted) result += '<span class="tag eve">Eve</span>';
    tr.innerHTML =
      "<td>" + r.round + "</td>" +
      '<td class="mono">' + r.alice_bit + "</td>" +
      '<td><span class="basis ' + r.alice_basis + '">' + r.alice_basis + "</span></td>" +
      '<td><span class="basis ' + r.bob_basis + '">' + r.bob_basis + "</span></td>" +
      '<td class="mono">' + r.bob_bit + "</td>" +
      "<td>" + decisionPill(r.alice_keep) + "</td>" +
      "<td>" + decisionPill(r.bob_keep) + "</td>" +
      "<td>" + result + "</td>";
    el.timelineBody.appendChild(tr);
  }

  function renderSummary(s) {
    el.sRaw.textContent = s.raw_pulses;
    el.sKept.textContent = s.kept_bits;
    el.sDiscard.textContent = s.discarded_bits;
    el.sKey.textContent = s.key_length + " bits";
    var pct = (s.qber * 100).toFixed(1) + "%";
    el.qberVal.textContent = pct;
    el.qberFill.style.width = Math.min(100, s.qber * 100 * 3) + "%";
    el.qberFill.style.background = s.eve_detected ? "var(--bad)"
      : (s.qber > 0.05 ? "var(--warn)" : "var(--good)");
    if (s.eve_detected) {
      el.eveVerdict.className = "verdict compromised";
      el.eveVerdict.textContent = "⚠ QBER " + pct + " exceeds alarm — channel likely compromised"
        + (s.eve_enabled ? " (Eve was active)" : "");
    } else {
      el.eveVerdict.className = "verdict secure";
      el.eveVerdict.textContent = "✓ QBER " + pct + " within tolerance — key accepted"
        + (s.eve_enabled ? " (Eve active but undetected)" : "");
    }
    var k = s.hybrid_key || {};
    el.kQkd.textContent = trim(k.pseudo_qkd_key_hex);
    el.kPqc.textContent = trim(k.pqc_secret_hex);
    el.kFinal.textContent = k.final_key_hex || "–";
    el.kPlain.textContent = k.demo_plaintext || "–";
    el.kCipher.textContent = trim(k.demo_ciphertext_hex);
  }

  function apply(state) {
    el.modeBadge.textContent = "mode: " + state.mode;
    el.statusLine.textContent = state.status || "";

    connected = state.connections || connected;
    toggleNode(el.nodeAlice, el.wireAlice, connected.ALICE);
    toggleNode(el.nodeBob, el.wireBob, connected.BOB);

    var ss = state.session_state || {};
    if (ss.progress) {
      var done = ss.progress.done, total = ss.progress.total;
      el.progressBar.style.width = total ? (100 * done / total) + "%" : "0%";
      var label = { running: "Round " + done + " / " + total,
                    complete: "Complete · " + done + " rounds",
                    aborted: "Stopped at round " + done,
                    error: "Error after " + done + " rounds" }[ss.status];
      el.progressLabel.textContent = label || (done + " / " + total);
    }

    // rounds: rebuild if the session restarted (fewer rounds than rendered)
    var rounds = state.rounds || [];
    if (rounds.length < renderedRounds) {
      el.timelineBody.innerHTML = "";
      renderedRounds = 0;
    }
    for (var i = renderedRounds; i < rounds.length; i++) renderRound(rounds[i]);
    if (rounds.length > renderedRounds) {
      renderedRounds = rounds.length;
      var last = el.timelineBody.lastElementChild;
      if (last) last.scrollIntoView({ block: "nearest" });
    }

    if (state.summary && state.summary.session_id !== lastSummaryId) {
      lastSummaryId = state.summary.session_id;
      renderSummary(state.summary);
    }

    // log
    var log = state.log || [];
    if (log.length < renderedLog) { el.logbox.innerHTML = ""; renderedLog = 0; }
    for (var j = renderedLog; j < log.length; j++) {
      var div = document.createElement("div");
      div.className = "logline";
      div.textContent = log[j];
      el.logbox.appendChild(div);
    }
    if (log.length > renderedLog) { renderedLog = log.length; el.logbox.scrollTop = el.logbox.scrollHeight; }

    // buttons
    var ready = connected.ALICE && connected.BOB;
    el.btnConnect.disabled = ready;
    el.btnConnect.textContent = ready ? "micro:bits connected" : "Connect micro:bits (USB)";
    el.btnStart.disabled = !ready || state.running;
    el.btnStop.disabled = !state.running;
    el.btnStep.disabled = !(state.running && mode === "step");
  }

  function poll() {
    fetch("/api/state").then(function (r) { return r.json(); })
      .then(apply).catch(function () {
        el.statusLine.textContent = "Lost connection to server…";
      });
  }

  el.noise.addEventListener("input", function () { el.noiseVal.textContent = el.noise.value + "%"; });
  el.btnConnect.addEventListener("click", function () {
    el.statusLine.textContent = "Connecting…"; api("/api/connect");
  });
  el.btnStart.addEventListener("click", function () {
    el.timelineBody.innerHTML = ""; renderedRounds = 0; lastSummaryId = null;
    mode = el.mode.value;
    api("/api/session/start", {
      rounds: parseInt(el.rounds.value, 10) || 16,
      noise: (parseInt(el.noise.value, 10) || 0) / 100,
      eve_enabled: el.eve.checked,
      mode: el.mode.value
    }).then(function (res) { if (res && res.ok === false) el.statusLine.textContent = "⚠ " + res.error; });
  });
  el.btnStep.addEventListener("click", function () { api("/api/session/step"); });
  el.btnStop.addEventListener("click", function () { api("/api/session/stop"); });

  poll();
  setInterval(poll, 300);
})();
