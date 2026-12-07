// The Account page's Everything (staff): a direct download for every file Motion Audio keeps on GitHub - the boards'
// and cases' order files, the pedal's SD cards, the boxes' software and firmware, the Central Burner, every app, the
// sound libraries - and the manuals and drawings in the repos (server/src/everything.js). For the owner, the admins
// and anyone in BUILDS_EMAILS / STAFF_EMAILS. Each repo, then each kind of file, newest first; a search box narrows it.
// app.js's helpers are shared (classic scripts): api, me, esc, toast, token…
/* global api, me, esc, toast, token */
(function () {
  "use strict";
  const $ = (s, r) => (r || document).querySelector(s);
  const user = () => (typeof me !== "undefined" ? me : null);
  const size = (n) => (n == null ? "" : n >= 1e9 ? (n / 1e9).toFixed(2) + " GB" : n >= 1e6 ? (n / 1e6).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1e3)) + " KB");
  const day = (d) => new Date(d).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  let data = null, filter = "";

  async function load(el, fresh) {
    el.querySelector(".ev-body") && (el.querySelector(".ev-body").innerHTML = '<div class="muted">Loading…</div>');
    try { data = await api("GET", "/admin/everything" + (fresh ? "?fresh=1" : "")); } catch (e) { el.innerHTML = '<h3>Everything</h3><div class="err">' + esc(e.message) + "</div>"; return; }
    draw(el);
  }
  const hit = (s) => !filter || String(s).toLowerCase().includes(filter);
  function release(repo, r) {
    const files = r.files.filter((f) => hit(f.name) || hit(r.title) || hit(r.tag));
    if (!files.length) return "";
    return `<details class="ev-rel"${filter ? " open" : ""}><summary><b>${esc(r.title)}</b> <span class="muted">${esc(r.tag)} · ${esc(day(r.at))} · ${files.length} file${files.length === 1 ? "" : "s"}</span>${r.pre ? ' <span class="chip">library</span>' : ""}</summary>
      <ul class="ev-files">${files.map((f) => `<li><button class="btn small ghost" type="button" data-file="${f.id}" data-repo="${esc(repo)}">Download</button> <span>${esc(f.name)}</span> <span class="muted">${size(f.bytes)}</span></li>`).join("")}</ul></details>`;
  }
  function draw(el) {
    const parts = data.repos.map((rp) => {
      const groups = rp.groups.map((g) => { const h = g.releases.map((r) => release(rp.id, r)).join(""); return h ? `<h5 class="ev-g">${esc(g.name)}</h5>${h}` : ""; }).join("");
      const docs = rp.docs.map((d) => { const fs = d.files.filter((f) => hit(f.name) || hit(d.what)); return fs.length ? `<div class="ev-doc"><b>${esc(d.what)}</b><ul class="ev-files">${fs.map((f) => `<li><button class="btn small ghost" type="button" data-doc="${esc(f.path)}" data-repo="${esc(rp.id)}">Download</button> <span>${esc(f.name)}</span> <span class="muted">${size(f.bytes)}</span></li>`).join("")}</ul></div>` : ""; }).join("");
      return `<section class="ev-repo"><h4>${esc(rp.name)} <a class="muted" href="${esc(rp.url || "https://github.com/" + rp.repo)}" target="_blank" rel="noopener">${esc(rp.repo)} on GitHub</a></h4>${rp.error ? '<div class="err">' + esc(rp.error) + "</div>" : ""}
        ${docs ? '<h5 class="ev-g">Manuals, guides and drawings</h5>' + docs : ""}${groups || (rp.error ? "" : '<p class="muted">Nothing matches.</p>')}</section>`;
    }).join("");
    el.innerHTML = `<h3>Everything</h3><p class="muted">Every board file, manual, SD card, app and library Motion Audio keeps, with a direct download for each. Only you and your staff see this.</p>
      <div class="ev-bar"><input type="search" placeholder="Search (pad pedal, output box, gerber, burner…)" value="${esc(filter)}" data-ev-q><button class="btn small ghost" type="button" data-ev-fresh>Refresh</button></div>
      <div class="ev-body">${parts}</div>`;
    const q = $("[data-ev-q]", el);
    q.addEventListener("input", () => { filter = q.value.trim().toLowerCase(); const at = q.selectionStart; draw(el); const n = $("[data-ev-q]", el); n.focus(); n.setSelectionRange(at, at); });
    $("[data-ev-fresh]", el).addEventListener("click", () => load(el, true));
    el.querySelectorAll("[data-file]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true;
      try { const r = await api("GET", "/admin/everything/file?repo=" + encodeURIComponent(b.dataset.repo) + "&id=" + b.dataset.file); location.href = r.url; }
      catch (e) { toast(e.message); } finally { b.disabled = false; }
    }));
    el.querySelectorAll("[data-doc]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true;
      try {
        const res = await fetch("/v1/admin/everything/doc?repo=" + encodeURIComponent(b.dataset.repo) + "&path=" + encodeURIComponent(b.dataset.doc), { headers: { Authorization: "Bearer " + token } });
        if (!res.ok) throw new Error(((await res.json().catch(() => ({}))).error) || "That didn't download.");
        const url = URL.createObjectURL(await res.blob()), a = document.createElement("a");
        a.href = url; a.download = b.dataset.doc.split("/").pop(); document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 60e3);
      } catch (e) { toast(e.message); } finally { b.disabled = false; }
    }));
  }
  function addCard() {
    const u = user(), first = $("#acctBody .acct");
    if (!u || !u.everything || !first || $("#everythingCard")) return;
    const d = document.createElement("div"); d.className = "card wide"; d.id = "everythingCard"; d.innerHTML = '<h3>Everything</h3><div class="ev-body"><div class="muted">Loading…</div></div>';
    first.appendChild(d); load(d);
  }
  function start() {
    const b = $("#acctBody"); if (!b) return;
    let busy = false;
    new MutationObserver(() => { if (busy) return; busy = true; requestAnimationFrame(() => { try { addCard(); if (window.MAAccountNav) window.MAAccountNav.refresh(); } finally { busy = false; } }); }).observe(b, { childList: true, subtree: true });
    addCard();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
