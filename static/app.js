/* ============================================================
   LeadForge front-end
   ============================================================ */
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const state = {
  city: null,          // {name, country, lat, lon, display}
  leads: [],
  view: [],
  stats: null,
  selected: new Set(),
  meta: null,
  busy: false,
};

const COLUMNS = [
  ["lead_id", "Lead ID"], ["name", "Business Name"], ["category", "Category"],
  ["city", "City"], ["country", "Country"], ["phone", "Phone"], ["website", "Website"],
  ["email", "Email"], ["address", "Full Address"], ["area", "Area / Locality"],
  ["latitude", "Latitude"], ["longitude", "Longitude"], ["opening_hours", "Opening Hours"],
  ["quality_score", "Quality Score"], ["grade", "Grade"], ["qualified", "Qualified"],
  ["status", "Status"], ["priority", "Priority"], ["source", "Source"],
  ["source_url", "Source Link"], ["date_added", "Date Added"],
];

/* ---------------- utilities ---------------- */
function toast(msg, kind = "") {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = msg;
  $("#toasts").appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transform = "translateY(6px)"; }, 3400);
  setTimeout(() => el.remove(), 3800);
}

function esc(str) {
  return String(str ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function gradeClass(g) {
  return g === "A+" ? "g-Aplus" : "g-" + g;
}

function shortUrl(u) {
  try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return u.slice(0, 34); }
}

/* ---------------- city picker ---------------- */
let suggestTimer = null;

function renderSuggestions(items) {
  const box = $("#citySuggest");
  if (!items.length) {
    box.innerHTML = `<div class="suggest-empty">No city found — try “City, Country”.</div>`;
    box.hidden = false;
    return;
  }
  box.innerHTML = items.map((c, i) => `
    <div class="suggest-item" data-i="${i}">
      <span class="flag">${c.country_code ? c.country_code.toUpperCase() : "◎"}</span>
      <div>
        <div>${esc(c.name)}</div>
        <div class="sub">${esc([c.state, c.country].filter(Boolean).join(", ") || "—")}</div>
      </div>
    </div>`).join("");
  box.hidden = false;
  $$("#citySuggest .suggest-item").forEach((node) => {
    node.onclick = () => pickCity(items[Number(node.dataset.i)]);
  });
}

function pickCity(city) {
  state.city = city.lat ? city : null;   // no coordinates -> let the server geocode the name
  $("#cityInput").value = city.display || city.name;
  $("#citySuggest").hidden = true;
  toast(`City set: ${city.display || city.name}`, "ok");
}

async function searchCities(q) {
  if (q.trim().length < 2) { $("#citySuggest").hidden = true; return; }
  try {
    const res = await fetch(`/api/cities?q=${encodeURIComponent(q)}`);
    const data = await res.json();
    renderSuggestions(data.results || []);
  } catch {
    /* silent */
  }
}

$("#cityInput").addEventListener("input", (e) => {
  state.city = null;
  clearTimeout(suggestTimer);
  const q = e.target.value;
  suggestTimer = setTimeout(() => searchCities(q), 320);
});
$("#cityInput").addEventListener("focus", () => {
  const val = $("#cityInput").value.trim();
  if (val.length >= 2 && !state.city) { searchCities(val); return; }
  // empty field -> show the city dropdown straight away
  if (!val && !state.city) {
    renderSuggestions((state.popularCities || []).map((c) => ({
      name: c.name, country: c.country, country_code: "",
      state: "", display: `${c.name}, ${c.country}`, lat: null, lon: null,
    })));
  }
});
$("#cityClear").onclick = () => {
  $("#cityInput").value = "";
  state.city = null;
  $("#citySuggest").hidden = true;
  $("#cityInput").focus();
};
document.addEventListener("click", (e) => {
  if (!e.target.closest(".city-field")) $("#citySuggest").hidden = true;
});
$$("#cityChips .chip").forEach((chip) => {
  chip.onclick = () => {
    $("#cityInput").value = `${chip.dataset.city}, ${chip.dataset.country}`;
    state.city = null;
    searchCities(`${chip.dataset.city}, ${chip.dataset.country}`);
  };
});

/* ---------------- controls ---------------- */
$("#categorySelect").addEventListener("change", (e) => {
  const custom = e.target.value === "custom";
  $("#keywordField").hidden = !custom;
  if (custom) $("#keywordInput").focus();
});

$("#radiusRange").addEventListener("input", (e) => {
  const v = Number(e.target.value);
  $("#radiusVal").textContent = v + " km";
  const pct = ((v - 1) / 29) * 100;
  e.target.style.background = `linear-gradient(90deg,var(--accent) 0%,var(--accent-2) ${pct}%,rgba(148,163,184,.2) ${pct}%)`;
});

/* ---------------- run search ---------------- */
const STEPS = ["Geocoding city", "Fetching businesses", "Qualifying & scoring"];

function setStep(i) {
  $$("#overlaySteps .step").forEach((el, idx) => {
    el.classList.toggle("active", idx === i);
    el.classList.toggle("done", idx < i);
  });
}

async function runSearch() {
  if (state.busy) return;

  const category = $("#categorySelect").value;
  const keyword = $("#keywordInput").value.trim();
  const cityQuery = $("#cityInput").value.trim();

  if (!state.city && !cityQuery) { toast("Choose a city first.", "err"); $("#cityInput").focus(); return; }
  if (category === "custom" && !keyword) { toast("Type a keyword for the custom category.", "err"); $("#keywordInput").focus(); return; }

  state.busy = true;
  $("#runBtn").disabled = true;
  $("#overlay").hidden = false;
  setStep(0);
  let secs = 0;
  $("#overlayTimer").textContent = "0s";
  const clock = setInterval(() => { secs++; $("#overlayTimer").textContent = secs + "s · dense city areas can take up to a minute"; }, 1000);
  const stepTimer = setTimeout(() => setStep(1), 1400);
  const stepTimer2 = setTimeout(() => setStep(2), 4200);

  try {
    const res = await fetch("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        city: state.city,
        city_query: cityQuery,
        category,
        keyword,
        radius_km: Number($("#radiusRange").value),
        limit: Number($("#limitSelect").value),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Search failed");

    state.leads = data.leads || [];
    state.selected.clear();
    state.meta = data.meta;
    state.stats = data.stats;

    if (!state.city) state.city = data.meta.city;
    $("#cityInput").value = data.meta.city.display || data.meta.city.name;

    renderKpis(data.stats);
    applyView();
    $("#resultsCard").hidden = false;
    $("#kpis").hidden = false;
    refreshQueue();

    if (!state.leads.length) {
      toast("No businesses found there. Try a wider radius or another category.", "");
    } else if (!data.stats.qualified) {
      toast(`${data.stats.found} listings found, but none list a phone or website yet. Turn off “Qualified only” to see them.`, "");
    } else {
      toast(`${data.stats.found} leads found · ${data.stats.qualified} qualified · ${data.stats.new_to_queue} new in queue`, "ok");
    }
    $("#resultsCard").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    toast(err.message, "err");
  } finally {
    clearTimeout(stepTimer); clearTimeout(stepTimer2); clearInterval(clock);
    $("#overlay").hidden = true;
    $("#runBtn").disabled = false;
    state.busy = false;
  }
}

$("#runBtn").onclick = runSearch;
$("#cityInput").addEventListener("keydown", (e) => { if (e.key === "Enter") runSearch(); });
$("#keywordInput").addEventListener("keydown", (e) => { if (e.key === "Enter") runSearch(); });

/* ---------------- KPIs ---------------- */
function renderKpis(stats) {
  $("#kpiFound").textContent = stats.found;
  $("#kpiQualified").textContent = stats.qualified;
  $("#kpiPhone").textContent = stats.with_phone;
  $("#kpiWeb").textContent = stats.with_website;
  $("#kpiScore").textContent = stats.avg_score;
  $("#kpiQueued").textContent = stats.new_to_queue ?? 0;
}

/* ---------------- results table ---------------- */
function applyView() {
  const qualifiedOnly = $("#qualifiedOnly").checked;
  const needle = $("#filterInput").value.trim().toLowerCase();
  const sort = $("#sortSelect").value;

  let rows = state.leads.slice();
  if (qualifiedOnly) rows = rows.filter((l) => l.qualified);
  if (needle) {
    rows = rows.filter((l) =>
      [l.name, l.category, l.phone, l.website, l.address, l.area, l.email]
        .filter(Boolean).join(" ").toLowerCase().includes(needle));
  }

  const byScore = (a, b) => b.quality_score - a.quality_score;
  if (sort === "score") rows.sort(byScore);
  else if (sort === "name") rows.sort((a, b) => a.name.localeCompare(b.name));
  else if (sort === "city") rows.sort((a, b) => (a.area || "").localeCompare(b.area || ""));
  else if (sort === "grade") rows.sort((a, b) => (a.grade === "A+" ? 0 : 1) - (b.grade === "A+" ? 0 : 1) || byScore(a, b));

  state.view = rows;
  renderTable();
}

function renderTable() {
  const body = $("#leadBody");
  const rows = state.view;

  if (!rows.length) {
    body.innerHTML = "";
    $("#emptyState").hidden = false;
  } else {
    $("#emptyState").hidden = true;
    body.innerHTML = rows.map((l, idx) => {
      const sel = state.selected.has(l.lead_id) ? "selected" : "";
      const phone = l.phone
        ? `<span class="phone-cell">${esc(l.phone)}</span>`
        : `<span class="muted">—</span>`;
      const web = l.website
        ? `<a href="${esc(l.website)}" target="_blank" rel="noopener">${esc(shortUrl(l.website))}</a>`
        : (l.email ? `<span class="muted">${esc(l.email)}</span>` : `<span class="muted">—</span>`);
      const mapLink = l.latitude && l.longitude
        ? `https://www.google.com/maps/search/?api=1&query=${l.latitude},${l.longitude}` : "";

      return `
      <tr data-id="${esc(l.lead_id)}" class="${sel}">
        <td class="cb"><input type="checkbox" ${sel ? "checked" : ""} data-cb="${idx}" /></td>
        <td>
          <div class="biz">
            <span class="nm">${esc(l.name)}</span>
            <span class="meta">${esc(l.category)}${l.opening_hours ? " · " + esc(l.opening_hours.slice(0, 28)) : ""}</span>
          </div>
        </td>
        <td>${phone}</td>
        <td>${web}</td>
        <td><div class="addr">${esc(l.address || l.area || "—")}</div></td>
        <td class="score-cell">
          <div class="score-num">${l.quality_score}</div>
          <div class="bar"><span style="width:${l.quality_score}%"></span></div>
        </td>
        <td><span class="badge ${gradeClass(l.grade)}">${esc(l.grade)}</span></td>
        <td>${l.qualified ? `<span class="pill hot">Qualified</span>` : `<span class="pill new">Unverified</span>`}</td>
        <td>
          <div class="act-btns">
            ${mapLink ? `<a class="icon-btn" href="${mapLink}" target="_blank" rel="noopener" title="Open in Maps">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 21s7-6.1 7-11a7 7 0 10-14 0c0 4.9 7 11 7 11z"/><circle cx="12" cy="10" r="2.4"/></svg></a>` : ""}
            <button class="icon-btn" data-detail="${idx}" title="View lead details">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.6v.6"/></svg>
            </button>
          </div>
        </td>
      </tr>`;
    }).join("");
  }

  $("#rowCount").textContent = `${rows.length} of ${state.leads.length} leads · ${state.selected.size} selected`;
  $("#resultsTitle").textContent = state.meta ? `${state.meta.category}` : "Leads";
  const st = state.stats || {};
  const cov = st.pool ? ` · ${st.pool_qualified} contactable of ${st.pool} businesses scanned (${st.coverage}% coverage)` : "";
  $("#resultsSub").textContent = state.meta
    ? `${state.meta.city.name}${state.meta.city.country ? ", " + state.meta.city.country : ""} · ${state.meta.radius_km} km radius · ${st.elapsed ?? "-"}s${cov}`
    : "";

  $$("#leadBody tr").forEach((tr) => {
    tr.querySelector("[data-cb]")?.addEventListener("change", (e) => {
      const id = tr.dataset.id;
      if (e.target.checked) state.selected.add(id); else state.selected.delete(id);
      tr.classList.toggle("selected", e.target.checked);
      $("#rowCount").textContent = `${state.view.length} of ${state.leads.length} leads · ${state.selected.size} selected`;
    });
    tr.querySelector("[data-detail]")?.addEventListener("click", (e) => {
      e.stopPropagation();
      openDrawer(state.view[Number(e.currentTarget.dataset.detail)]);
    });
  });
}

$("#filterInput").addEventListener("input", applyView);
$("#sortSelect").addEventListener("change", applyView);
$("#qualifiedOnly").addEventListener("change", applyView);
$("#selectAll").addEventListener("change", (e) => {
  if (e.target.checked) state.view.forEach((l) => state.selected.add(l.lead_id));
  else state.selected.clear();
  renderTable();
});

/* ---------------- drawer ---------------- */
function openDrawer(l) {
  if (!l) return;
  $("#drawerName").textContent = l.name;
  const reasons = (l.score_reasons || []).map((r) => `<span class="dr-tag">${esc(r)}</span>`).join("");
  const rows = [
    ["Lead ID", `<code>${esc(l.lead_id)}</code>`],
    ["Category", esc(l.category)],
    ["City / Country", esc([l.city, l.country].filter(Boolean).join(", "))],
    ["Phone", l.phone ? `<a href="tel:${esc(l.phone.split(" / ")[0])}">${esc(l.phone)}</a>` : '<span class="muted">not listed</span>'],
    ["Website", l.website ? `<a href="${esc(l.website)}" target="_blank" rel="noopener">${esc(l.website)}</a>` : '<span class="muted">not listed</span>'],
    ["Email", l.email ? `<a href="mailto:${esc(l.email)}">${esc(l.email)}</a>` : '<span class="muted">not listed</span>'],
    ["Social", l.social ? esc(l.social) : '<span class="muted">not listed</span>'],
    ["Address", esc(l.address || "—")],
    ["Opening hours", l.opening_hours ? esc(l.opening_hours) : '<span class="muted">not listed</span>'],
    ["Coordinates", l.latitude ? `${l.latitude}, ${l.longitude}` : "—"],
    ["Priority", esc(l.priority)],
    ["Source", `<a href="${esc(l.source_url)}" target="_blank" rel="noopener">OpenStreetMap record</a>`],
  ].map(([k, v]) => `<div class="dr-row"><div class="k">${k}</div><div class="v">${v}</div></div>`).join("");

  $("#drawerBody").innerHTML = `
    <div class="dr-score">
      <div class="big">${l.quality_score}<span style="font-size:14px;color:var(--muted)">/100</span></div>
      <div>
        <span class="badge ${gradeClass(l.grade)}">Grade ${esc(l.grade)}</span>
        <div style="margin-top:6px">${l.qualified ? '<span class="pill hot">Qualified lead</span>' : '<span class="pill new">Needs verification</span>'}</div>
      </div>
    </div>
    ${reasons ? `<div class="dr-tags">${reasons}</div>` : ""}
    <div style="margin-top:14px">${rows}</div>`;

  $("#drawer").hidden = false;
  $("#drawerBackdrop").hidden = false;
}
function closeDrawer() {
  $("#drawer").hidden = true;
  $("#drawerBackdrop").hidden = true;
}
$("#drawerClose").onclick = closeDrawer;
$("#drawerBackdrop").onclick = closeDrawer;
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawer(); });

/* ---------------- CSV export ---------------- */
function toCsv(rows) {
  const head = COLUMNS.map(([, label]) => `"${label}"`).join(",");
  const body = rows.map((l) => COLUMNS.map(([key]) => {
    let v = l[key];
    if (typeof v === "boolean") v = v ? "YES" : "NO";
    v = v === null || v === undefined ? "" : String(v);
    return `"${v.replace(/"/g, '""')}"`;
  }).join(",")).join("\n");
  return head + "\n" + body;
}

function download(name, text) {
  const blob = new Blob(["\uFEFF" + text], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

$("#exportBtn").onclick = () => {
  if (!state.view.length) return toast("Nothing to export yet.", "err");
  download(`leadforge-${Date.now()}.csv`, toCsv(state.view));
  toast(`Exported ${state.view.length} leads as CSV.`, "ok");
};

$("#exportSelected").onclick = () => {
  const rows = state.view.filter((l) => state.selected.has(l.lead_id));
  if (!rows.length) return toast("Select rows first.", "err");
  download(`leadforge-selected-${Date.now()}.csv`, toCsv(rows));
  toast(`Exported ${rows.length} selected leads.`, "ok");
};

/* TSV copy: paste straight into a Google Sheet at cell A1 and every column lands correctly */
$("#copySheet").onclick = async () => {
  const rows = state.selected.size
    ? state.view.filter((l) => state.selected.has(l.lead_id))
    : state.view;
  if (!rows.length) return toast("Nothing to copy yet.", "err");
  const header = COLUMNS.map(([, label]) => label).join("\t");
  const body = rows.map((l) => COLUMNS.map(([key]) => {
    const v = l[key];
    return (typeof v === "boolean" ? (v ? "YES" : "NO") : (v ?? "")).toString().replace(/\t|\n/g, " ");
  }).join("\t")).join("\n");
  try {
    await navigator.clipboard.writeText(header + "\n" + body);
    toast(`${rows.length} rows copied — open your sheet, click cell A1, press Ctrl+V.`, "ok");
  } catch {
    toast("Clipboard blocked by the browser.", "err");
  }
};

$("#copyPhones").onclick = async () => {
  const rows = state.view.filter((l) => state.selected.size ? state.selected.has(l.lead_id) : true);
  const phones = rows.map((l) => l.phone).filter(Boolean);
  if (!phones.length) return toast("No phone numbers in this selection.", "err");
  try {
    await navigator.clipboard.writeText(phones.join("\n"));
    toast(`Copied ${phones.length} phone numbers.`, "ok");
  } catch {
    toast("Clipboard blocked by the browser.", "err");
  }
};

/* ---------------- queue ---------------- */
async function refreshQueue() {
  try {
    const res = await fetch("/api/queue");
    const data = await res.json();
    $("#queueText").textContent = `Queue: ${data.count}`;
    $("#kpiQueued").textContent = data.count;
    $("#syncText").innerHTML = data.count
      ? `<b>${data.count} leads</b> are queued and ready. Ask me in the chat to <b>“push to Google Sheets”</b> and they will be written to your master sheet with full formatting and status tracking.`
      : `Queue is empty right now. Generate leads, then ask me in the chat to <b>“push to Google Sheets”</b>.`;
  } catch { /* ignore */ }
}
$("#refreshQueue").onclick = () => { refreshQueue(); toast("Queue refreshed."); };

/* ---------------- init ---------------- */
fetch("/api/meta")
  .then((r) => r.json())
  .then((m) => { state.popularCities = m.popular_cities || []; })
  .catch(() => {});

refreshQueue();
$("#radiusRange").dispatchEvent(new Event("input"));
