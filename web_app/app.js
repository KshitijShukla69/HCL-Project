(function () {
  const DATA = window.IPL_PULSE_DATA;
  if (!DATA) {
    document.body.innerHTML = "<p style='padding:24px'>Missing analytics_bundle.js. Run `python -m ipl_analytics run-all`.</p>";
    return;
  }

  const fmtInt = (v) => (v === null || v === undefined ? "N/A" : Number(v).toLocaleString());
  const fmtDec = (v) => (v === null || v === undefined ? "N/A" : Number(v).toFixed(2));
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  const VIEW_META = {
    overview: ["Overview & Franchise Hub", "Reconciled Star Schema metrics, multi-season scoring trends & franchise dominance"],
    players: ["Player Explorer", "Filter by role or franchise, sort with qualification guards, and inspect full player dossiers"],
    seasons: ["Season Honours", "Orange Cap & Purple Cap leaderboards with RANK and DENSE_RANK tie transparency"],
    duel: ["Head-to-Head Duel", "Side-by-side career comparison, normalized skill bars, trajectory & phase splits"],
    audit: ["Data Quality & Proof", "Zero-discrepancy reconciliation checks, Star Schema counts & cricket-law edge cases"]
  };

  // Theme Toggle
  const themeBtn = document.getElementById("theme-toggle");
  themeBtn.addEventListener("click", () => {
    const html = document.documentElement;
    const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
    html.setAttribute("data-theme", next);
    themeBtn.textContent = next === "dark" ? "Switch to Editorial Light" : "Switch to Night Mode";
    renderAllCharts();
  });

  // Navigation
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".nav-item").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const view = btn.dataset.view;
      document.querySelectorAll(".view-pane").forEach((p) => p.classList.add("hidden"));
      document.getElementById(`view-${view}`).classList.remove("hidden");
      document.getElementById("view-title").textContent = VIEW_META[view][0];
      document.getElementById("view-subtitle").textContent = VIEW_META[view][1];
    });
  });

  // Quick Dossier Jump
  const datalist = document.getElementById("player-datalist");
  DATA.player_cards.slice(0, 400).forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p.player_name;
    datalist.appendChild(opt);
  });
  const jumpInput = document.getElementById("global-player-jump");
  jumpInput.addEventListener("change", () => {
    const hit = DATA.player_cards.find((p) => p.player_name.toLowerCase() === jumpInput.value.trim().toLowerCase());
    if (hit) {
      openDossier(hit.player_name);
      jumpInput.value = "";
    }
  });

  // Global KPI Strip
  const k = DATA.kpis;
  const kpiCards = [
    ["Matches Analyzed", fmtInt(k.total_matches), `${k.total_seasons} Seasons • ${k.total_venues} Venues`],
    ["Unique Players", fmtInt(k.total_players), `${fmtInt(k.total_deliveries)} Deliveries`],
    ["Reconciled Runs", fmtInt(k.total_runs), "Regular Innings (Excl. Super Overs)"],
    ["Bowler Wickets", fmtInt(k.total_wickets), "Excl. Run Outs & Retired Hurt"],
    ["Boundaries (4s / 6s)", `${fmtInt(k.total_fours)} / ${fmtInt(k.total_sixes)}`, "Non-Boundary All-Run 4s Excluded"]
  ];
  document.getElementById("kpi-strip").innerHTML = kpiCards
    .map(([lbl, val, sub]) => `<div class="kpi-tile"><div class="kpi-k">${lbl}</div><div class="kpi-v">${val}</div><div class="kpi-s">${sub}</div></div>`)
    .join("");

  // VIEW 1: OVERVIEW
  function renderSeasonEvolution() {
    const seasons = DATA.seasons;
    if (!seasons.length) return;
    const w = 680, h = 250, padL = 48, padR = 42, padT = 20, padB = 34;
    const maxRuns = Math.max(...seasons.map((s) => s.total_runs), 1);
    const maxRR = Math.max(...seasons.map((s) => s.avg_run_rate || 0), 10);
    const minRR = Math.min(...seasons.map((s) => s.avg_run_rate || 6), 6);
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;
    const barW = Math.max(plotW / seasons.length - 6, 8);

    const xOf = (i) => padL + (i + 0.5) * (plotW / seasons.length);
    const yRuns = (r) => padT + plotH - (r / maxRuns) * plotH;
    const yRR = (rr) => padT + plotH - ((rr - minRR) / Math.max(maxRR - minRR, 1)) * plotH;

    const rrPath = seasons
      .map((s, i) => `${i === 0 ? "M" : "L"}${xOf(i).toFixed(1)},${yRR(s.avg_run_rate || minRR).toFixed(1)}`)
      .join(" ");

    document.getElementById("season-evolution-chart").innerHTML = `
      <svg viewBox="0 0 ${w} ${h}">
        <line x1="${padL}" y1="${padT + plotH}" x2="${w - padR}" y2="${padT + plotH}" stroke="var(--border)" />
        ${seasons
          .map((s, i) => {
            const x = xOf(i) - barW / 2;
            const y = yRuns(s.total_runs);
            const bh = padT + plotH - y;
            return `
              <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="var(--primary)" opacity="0.82">
                <title>${s.season_year}: ${fmtInt(s.total_runs)} runs (${s.match_count} matches, RR ${fmtDec(s.avg_run_rate)})</title>
              </rect>
              ${i % 2 === 0 || i === seasons.length - 1 ? `<text x="${xOf(i).toFixed(1)}" y="${h - 12}" text-anchor="middle" fill="var(--muted)" font-size="10">${String(s.season_year).slice(-2)}</text>` : ""}
            `;
          })
          .join("")}
        <path d="${rrPath}" fill="none" stroke="var(--accent)" stroke-width="2.5" />
        ${seasons
          .map((s, i) => `<circle cx="${xOf(i).toFixed(1)}" cy="${yRR(s.avg_run_rate || minRR).toFixed(1)}" r="3.5" fill="var(--accent)"><title>${s.season_year} Run Rate: ${fmtDec(s.avg_run_rate)}</title></circle>`)
          .join("")}
        <text x="${padL}" y="13" fill="var(--primary)" font-size="10.5" font-weight="700">&#9632; Total Runs (Left)</text>
        <text x="${padL + 130}" y="13" fill="var(--accent)" font-size="10.5" font-weight="700">&#9679; Avg Run Rate (Right)</text>
      </svg>`;
  }

  document.getElementById("benchmark-spotlight").innerHTML = DATA.benchmark_5
    .map(
      (p) => `
      <div class="bench-row" data-player="${esc(p.player_name)}">
        <div>
          <div class="bench-name">${esc(p.player_name)}</div>
          <div class="bench-sub">${esc(p.primary_role)} &bull; ${p.bat_innings} Inn, ${p.bat_not_outs} NO</div>
        </div>
        <div class="bench-nums">
          <div><strong>${fmtInt(p.bat_runs)}</strong> runs <span style="color:var(--muted)">(Avg ${fmtDec(p.bat_average)})</span></div>
          <div style="color:var(--teal)"><strong>${p.bowl_wickets}</strong> wkts &bull; Econ ${fmtDec(p.bowl_economy)}</div>
        </div>
      </div>`
    )
    .join("");
  document.querySelectorAll(".bench-row").forEach((el) =>
    el.addEventListener("click", () => openDossier(el.dataset.player))
  );

  document.getElementById("franchise-tbody").innerHTML = DATA.franchise_summary
    .map(
      (f) => `
      <tr>
        <td><span class="franchise-dot" style="background:${f.color}"></span><strong>${esc(f.canonical_franchise)}</strong></td>
        <td class="num">${fmtInt(f.matches_played)}</td>
        <td class="num">${fmtInt(f.wins)}</td>
        <td class="num"><strong>${fmtDec(f.win_pct)}%</strong></td>
        <td class="num">${fmtInt(f.total_runs)}</td>
        <td class="num">${fmtInt(f.total_wickets)}</td>
        <td>
          <div class="bar-track"><div class="bar-fill" style="width:${Math.min(f.win_pct || 0, 100)}%;background:${f.color}"></div></div>
        </td>
      </tr>`
    )
    .join("");

  // VIEW 2: PLAYER EXPLORER
  let explorerRole = "ALL";
  let explorerLayout = "cards";
  let explorerLimit = 24;

  const franSel = document.getElementById("explorer-franchise");
  DATA.franchises.forEach((f) => {
    const o = document.createElement("option");
    o.value = f;
    o.textContent = f;
    franSel.appendChild(o);
  });

  document.querySelectorAll(".role-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll(".role-pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      explorerRole = pill.dataset.role;
      explorerLimit = 24;
      renderExplorer();
    });
  });

  document.querySelectorAll(".layout-btn[data-layout]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".layout-btn[data-layout]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      explorerLayout = btn.dataset.layout;
      renderExplorer();
    });
  });

  function renderExplorer() {
    const q = document.getElementById("explorer-search").value.trim().toLowerCase();
    const fran = franSel.value;
    const sortBy = document.getElementById("explorer-sort").value;

    const filtered = DATA.player_cards.filter((p) => {
      if (q && !p.player_name.toLowerCase().includes(q)) return false;
      if (explorerRole !== "ALL" && p.primary_role !== explorerRole) return false;
      if (fran !== "ALL" && p.primary_bat_franchise !== fran && p.primary_bowl_franchise !== fran) return false;
      if (sortBy === "bat_strike_rate" && p.bat_balls_faced < 250) return false;
      if (sortBy === "bat_average" && p.bat_innings < 20) return false;
      if (sortBy === "bowl_economy" && p.bowl_legal_balls < 240) return false;
      return true;
    });

    filtered.sort((a, b) => {
      if (sortBy === "bowl_economy") return (a.bowl_economy ?? 999) - (b.bowl_economy ?? 999);
      return (b[sortBy] ?? -1) - (a[sortBy] ?? -1);
    });

    const shown = filtered.slice(0, explorerLimit);
    document.getElementById("explorer-count").textContent = `Showing ${shown.length} of ${filtered.length} matching players`;
    const moreBtn = document.getElementById("explorer-more-btn");
    moreBtn.classList.toggle("hidden", shown.length >= filtered.length);

    const cardsEl = document.getElementById("explorer-cards");
    const tableEl = document.getElementById("explorer-table-wrap");
    cardsEl.classList.toggle("hidden", explorerLayout !== "cards");
    tableEl.classList.toggle("hidden", explorerLayout !== "table");

    if (explorerLayout === "cards") {
      cardsEl.innerHTML = shown
        .map(
          (p) => `
        <div class="p-card" data-player="${esc(p.player_name)}">
          <div class="p-top">
            <div>
              <div class="p-name">${esc(p.player_name)}</div>
              <div class="p-meta">${esc(p.primary_bat_franchise || p.primary_bowl_franchise || "IPL")} &bull; ${p.debut_season}&ndash;${p.last_season}</div>
            </div>
            <span class="badge badge-${p.primary_role}">${p.primary_role}</span>
          </div>
          <div class="p-metrics">
            <div class="p-m"><div class="p-mk">Runs (Inn)</div><div class="p-mv">${fmtInt(p.bat_runs)} (${p.bat_innings})</div></div>
            <div class="p-m"><div class="p-mk">Bat Avg</div><div class="p-mv">${fmtDec(p.bat_average)}</div></div>
            <div class="p-m"><div class="p-mk">Strike Rate</div><div class="p-mv">${fmtDec(p.bat_strike_rate)}</div></div>
            <div class="p-m"><div class="p-mk">50s / 100s</div><div class="p-mv">${p.bat_fifties} / ${p.bat_hundreds}</div></div>
            <div class="p-m"><div class="p-mk">Wickets</div><div class="p-mv">${p.bowl_wickets}</div></div>
            <div class="p-m"><div class="p-mk">Economy</div><div class="p-mv">${fmtDec(p.bowl_economy)}</div></div>
          </div>
        </div>`
        )
        .join("");
      cardsEl.querySelectorAll(".p-card").forEach((c) =>
        c.addEventListener("click", () => openDossier(c.dataset.player))
      );
    } else {
      document.getElementById("explorer-tbody").innerHTML = shown
        .map(
          (p) => `
        <tr class="clickable-row" data-player="${esc(p.player_name)}">
          <td><strong>${esc(p.player_name)}</strong></td>
          <td><span class="badge badge-${p.primary_role}">${p.primary_role}</span></td>
          <td>${esc(p.primary_bat_franchise || p.primary_bowl_franchise || "IPL")}</td>
          <td class="num">${p.bat_innings}</td>
          <td class="num"><strong>${fmtInt(p.bat_runs)}</strong></td>
          <td class="num">${fmtDec(p.bat_average)}</td>
          <td class="num">${fmtDec(p.bat_strike_rate)}</td>
          <td class="num"><strong>${p.bowl_wickets}</strong></td>
          <td class="num">${fmtDec(p.bowl_economy)}</td>
        </tr>`
        )
        .join("");
      document.querySelectorAll("#explorer-tbody tr").forEach((r) =>
        r.addEventListener("click", () => openDossier(r.dataset.player))
      );
    }
  }

  ["explorer-search", "explorer-franchise", "explorer-sort"].forEach((id) => {
    document.getElementById(id).addEventListener("input", () => {
      explorerLimit = 24;
      renderExplorer();
    });
    document.getElementById(id).addEventListener("change", () => {
      explorerLimit = 24;
      renderExplorer();
    });
  });
  document.getElementById("explorer-more-btn").addEventListener("click", () => {
    explorerLimit += 24;
    renderExplorer();
  });

  // VIEW 3: SEASON HONOURS
  const seasonPicker = document.getElementById("season-picker");
  const sortedSeasonsDesc = [...DATA.seasons].sort((a, b) => b.season_year - a.season_year);
  sortedSeasonsDesc.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.season_year;
    opt.textContent = `IPL ${s.season_year} (${s.match_count} matches)`;
    seasonPicker.appendChild(opt);
  });

  function renderHorizBars(items, valKey, labelKey, fill) {
    if (!items.length) return "";
    const top = items.slice(0, 8);
    const max = Math.max(...top.map((d) => d[valKey]), 1);
    const rowH = 26;
    const h = top.length * rowH + 8;
    return `<svg viewBox="0 0 520 ${h}">
      ${top
        .map((d, i) => {
          const w = Math.max((d[valKey] / max) * 290, 4);
          const y = i * rowH + 4;
          return `
            <text x="0" y="${y + 14}" fill="var(--text)" font-size="11">${esc(d[labelKey])}</text>
            <rect x="160" y="${y + 3}" width="${w.toFixed(1)}" height="15" rx="4" fill="${fill}" />
            <text x="${(167 + w).toFixed(1)}" y="${y + 14}" fill="var(--text)" font-size="11" font-weight="700">${d[valKey]}</text>
          `;
        })
        .join("")}
    </svg>`;
  }

  function renderSeasonHonours() {
    const yr = Number(seasonPicker.value);
    const meta = DATA.seasons.find((s) => s.season_year === yr);
    if (meta) {
      document.getElementById("season-meta-pills").innerHTML = `
        <span class="pill">${meta.match_count} Matches</span>
        <span class="pill">${fmtInt(meta.total_runs)} Runs</span>
        <span class="pill">${fmtInt(meta.total_wickets)} Wickets</span>
        <span class="pill">Avg RR ${fmtDec(meta.avg_run_rate)}</span>`;
    }

    const bat = DATA.season_batting_top.filter((r) => r.season_year === yr);
    const bowl = DATA.season_bowling_top.filter((r) => r.season_year === yr);

    if (bat.length) {
      const oc = bat[0];
      document.getElementById("orange-hero").innerHTML = `
        <div class="cap-hero cap-orange">
          <div><strong style="color:var(--accent)">Orange Cap: ${esc(oc.player_name)}</strong><div style="font-size:0.78rem;color:var(--muted)">${esc(oc.primary_franchise)}</div></div>
          <div style="text-align:right"><strong>${oc.runs} runs</strong><div style="font-size:0.78rem;color:var(--muted)">Avg ${fmtDec(oc.batting_average)} &bull; SR ${fmtDec(oc.strike_rate)}</div></div>
        </div>`;
    }
    if (bowl.length) {
      const pc = bowl[0];
      document.getElementById("purple-hero").innerHTML = `
        <div class="cap-hero cap-purple">
          <div><strong style="color:var(--purple)">Purple Cap: ${esc(pc.player_name)}</strong><div style="font-size:0.78rem;color:var(--muted)">${esc(pc.primary_franchise)}</div></div>
          <div style="text-align:right"><strong>${pc.wickets} wkts</strong><div style="font-size:0.78rem;color:var(--muted)">Econ ${fmtDec(pc.economy_rate)} &bull; Avg ${fmtDec(pc.bowling_average)}</div></div>
        </div>`;
    }

    document.getElementById("orange-chart").innerHTML = renderHorizBars(bat, "runs", "player_name", "var(--accent)");
    document.getElementById("purple-chart").innerHTML = renderHorizBars(bowl, "wickets", "player_name", "var(--purple)");

    const batRunCounts = {};
    bat.forEach((r) => (batRunCounts[r.runs] = (batRunCounts[r.runs] || 0) + 1));
    document.getElementById("orange-tbody").innerHTML = bat
      .map(
        (r) => `
      <tr class="clickable-row" data-player="${esc(r.player_name)}">
        <td>#${r.season_run_rank} (${r.season_run_dense_rank})${batRunCounts[r.runs] > 1 ? '<span class="tie-badge">TIE</span>' : ""}</td>
        <td><strong>${esc(r.player_name)}</strong></td>
        <td>${esc(r.primary_franchise)}</td>
        <td class="num">${r.innings}</td>
        <td class="num"><strong>${r.runs}</strong></td>
        <td class="num">${fmtDec(r.batting_average)}</td>
        <td class="num">${fmtDec(r.strike_rate)}</td>
      </tr>`
      )
      .join("");

    const bowlWktCounts = {};
    bowl.forEach((r) => (bowlWktCounts[r.wickets] = (bowlWktCounts[r.wickets] || 0) + 1));
    document.getElementById("purple-tbody").innerHTML = bowl
      .map(
        (r) => `
      <tr class="clickable-row" data-player="${esc(r.player_name)}">
        <td>#${r.season_wicket_rank} (${r.season_wicket_dense_rank})${bowlWktCounts[r.wickets] > 1 ? '<span class="tie-badge">TIE</span>' : ""}</td>
        <td><strong>${esc(r.player_name)}</strong></td>
        <td>${esc(r.primary_franchise)}</td>
        <td class="num">${r.innings_bowled}</td>
        <td class="num"><strong>${r.wickets}</strong></td>
        <td class="num">${fmtDec(r.economy_rate)}</td>
        <td class="num">${fmtDec(r.bowling_average)}</td>
      </tr>`
      )
      .join("");

    document.querySelectorAll("#orange-tbody tr, #purple-tbody tr").forEach((tr) =>
      tr.addEventListener("click", () => openDossier(tr.dataset.player))
    );
  }

  seasonPicker.addEventListener("change", renderSeasonHonours);
  document.getElementById("season-prev").addEventListener("click", () => {
    if (seasonPicker.selectedIndex < seasonPicker.options.length - 1) {
      seasonPicker.selectedIndex += 1;
      renderSeasonHonours();
    }
  });
  document.getElementById("season-next").addEventListener("click", () => {
    if (seasonPicker.selectedIndex > 0) {
      seasonPicker.selectedIndex -= 1;
      renderSeasonHonours();
    }
  });

  // VIEW 4: HEAD-TO-HEAD DUEL
  let trajMode = "runs";
  const duelEligible = DATA.player_cards.filter((p) => p.bat_runs >= 150 || p.bowl_wickets >= 15);
  ["duel-a", "duel-b"].forEach((id, idx) => {
    const sel = document.getElementById(id);
    duelEligible.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.player_name;
      opt.textContent = `${p.player_name} (${p.bat_runs}r / ${p.bowl_wickets}w)`;
      sel.appendChild(opt);
    });
    sel.value = idx === 0 ? "V Kohli" : "RG Sharma";
  });

  document.querySelectorAll(".chip-btn").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.getElementById("duel-a").value = chip.dataset.a;
      document.getElementById("duel-b").value = chip.dataset.b;
      renderDuel();
    });
  });

  document.querySelectorAll(".layout-btn[data-traj]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".layout-btn[data-traj]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      trajMode = btn.dataset.traj;
      renderDuel();
    });
  });

  function renderDuel() {
    const a = DATA.player_cards.find((p) => p.player_name === document.getElementById("duel-a").value);
    const b = DATA.player_cards.find((p) => p.player_name === document.getElementById("duel-b").value);
    if (!a || !b) return;

    document.getElementById("duel-headers").innerHTML = [
      { p: a, color: "var(--primary)", label: "Contender A" },
      { p: b, color: "var(--accent)", label: "Contender B" }
    ]
      .map(
        ({ p, color, label }) => `
      <div class="card clickable-row" style="border-top:4px solid ${color}" data-player="${esc(p.player_name)}">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div>
            <div style="font-size:0.72rem;text-transform:uppercase;color:${color};font-weight:700">${label}</div>
            <div style="font-size:1.22rem;font-weight:800">${esc(p.player_name)}</div>
            <div style="font-size:0.8rem;color:var(--muted)">${esc(p.primary_bat_franchise || p.primary_bowl_franchise || "IPL")} &bull; ${p.primary_role} (${p.debut_season}&ndash;${p.last_season})</div>
          </div>
          <div style="text-align:right">
            <div style="font-size:1.35rem;font-weight:800">${fmtInt(p.bat_runs)} <span style="font-size:0.78rem;color:var(--muted)">runs</span></div>
            <div style="font-size:0.9rem;color:var(--teal);font-weight:700">${p.bowl_wickets} wickets</div>
          </div>
        </div>
      </div>`
      )
      .join("");
    document.querySelectorAll("#duel-headers .card").forEach((c) =>
      c.addEventListener("click", () => openDossier(c.dataset.player))
    );

    document.getElementById("duel-th-a").textContent = a.player_name;
    document.getElementById("duel-th-b").textContent = b.player_name;
    document.getElementById("duel-ph-a").textContent = `${a.player_name} SR`;
    document.getElementById("duel-ph-b").textContent = `${b.player_name} SR`;

    const barMetrics = [
      ["Career Runs", a.bat_runs, b.bat_runs],
      ["Batting Avg", a.bat_average || 0, b.bat_average || 0],
      ["Strike Rate", a.bat_strike_rate || 0, b.bat_strike_rate || 0],
      ["Career Wickets", a.bowl_wickets, b.bowl_wickets]
    ];
    document.getElementById("duel-bars").innerHTML = barMetrics
      .map(([lbl, va, vb]) => {
        const mx = Math.max(va, vb, 1);
        return `
        <div style="margin-bottom:8px;">
          <div style="display:flex;justify-content:space-between;font-size:0.76rem;color:var(--muted);margin-bottom:3px;">
            <span>${fmtDec(va)}</span><strong>${lbl}</strong><span>${fmtDec(vb)}</span>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;">
            <div style="display:flex;justify-content:flex-end;background:var(--surface-alt);height:8px;border-radius:4px;overflow:hidden;">
              <div style="width:${(va / mx) * 100}%;background:var(--primary)"></div>
            </div>
            <div style="background:var(--surface-alt);height:8px;border-radius:4px;overflow:hidden;">
              <div style="width:${(vb / mx) * 100}%;background:var(--accent)"></div>
            </div>
          </div>
        </div>`;
      })
      .join("");

    const matrix = [
      { label: "Innings Batted", k: "bat_innings", high: true, dec: false },
      { label: "Not Outs", k: "bat_not_outs", high: true, dec: false },
      { label: "Career Runs", k: "bat_runs", high: true, dec: false },
      { label: "Highest Score", k: "bat_highest_score", high: true, dec: false },
      { label: "Batting Average", k: "bat_average", high: true, dec: true },
      { label: "Batting Strike Rate", k: "bat_strike_rate", high: true, dec: true },
      { label: "Boundary %", k: "bat_boundary_pct", high: true, dec: true },
      { label: "50s / 100s", custom: [`${a.bat_fifties} / ${a.bat_hundreds}`, `${b.bat_fifties} / ${b.bat_hundreds}`] },
      { label: "Wickets Taken", k: "bowl_wickets", high: true, dec: false },
      { label: "Bowling Economy", k: "bowl_economy", high: false, dec: true }
    ];
    document.getElementById("duel-matrix-tbody").innerHTML = matrix
      .map((m) => {
        if (m.custom) return `<tr><td>${m.label}</td><td class="num">${m.custom[0]}</td><td class="num">${m.custom[1]}</td></tr>`;
        const va = a[m.k], vb = b[m.k];
        const aWin = va !== null && vb !== null && (m.high ? va > vb : va < vb);
        const bWin = va !== null && vb !== null && (m.high ? vb > va : vb < va);
        const f = m.dec ? fmtDec : fmtInt;
        return `<tr><td>${m.label}</td><td class="num ${aWin ? "edge-win" : ""}">${f(va)}</td><td class="num ${bWin ? "edge-win" : ""}">${f(vb)}</td></tr>`;
      })
      .join("");

    const src = trajMode === "runs" ? DATA.player_season_bat : DATA.player_season_bowl;
    const valKey = trajMode === "runs" ? "runs" : "wickets";
    const serA = src.filter((r) => r.player_name === a.player_name);
    const serB = src.filter((r) => r.player_name === b.player_name);
    const years = [...new Set([...serA.map((r) => r.season_year), ...serB.map((r) => r.season_year)])].sort();
    const maxV = Math.max(10, ...serA.map((r) => r[valKey]), ...serB.map((r) => r[valKey]));

    if (years.length > 1) {
      const w = 540, h = 210, pad = 34;
      const xOf = (yr) => pad + (years.indexOf(yr) / Math.max(years.length - 1, 1)) * (w - pad * 2);
      const yOf = (v) => h - pad - (v / maxV) * (h - pad * 2);
      const pathOf = (ser) => ser.map((r, i) => `${i === 0 ? "M" : "L"}${xOf(r.season_year).toFixed(1)},${yOf(r[valKey]).toFixed(1)}`).join(" ");
      document.getElementById("duel-trajectory-chart").innerHTML = `
        <svg viewBox="0 0 ${w} ${h}">
          <line x1="${pad}" y1="${h - pad}" x2="${w - pad}" y2="${h - pad}" stroke="var(--border)" />
          <path d="${pathOf(serA)}" fill="none" stroke="var(--primary)" stroke-width="2.5" />
          <path d="${pathOf(serB)}" fill="none" stroke="var(--accent)" stroke-width="2.5" />
          ${serA.map((r) => `<circle cx="${xOf(r.season_year)}" cy="${yOf(r[valKey])}" r="3.8" fill="var(--primary)"><title>${esc(a.player_name)} ${r.season_year}: ${r[valKey]} ${trajMode}</title></circle>`).join("")}
          ${serB.map((r) => `<circle cx="${xOf(r.season_year)}" cy="${yOf(r[valKey])}" r="3.8" fill="var(--accent)"><title>${esc(b.player_name)} ${r.season_year}: ${r[valKey]} ${trajMode}</title></circle>`).join("")}
          <text x="${pad}" y="14" fill="var(--primary)" font-size="11" font-weight="700">&#9632; ${esc(a.player_name)}</text>
          <text x="${pad + 170}" y="14" fill="var(--accent)" font-size="11" font-weight="700">&#9632; ${esc(b.player_name)}</text>
          <text x="${pad}" y="${h - 10}" fill="var(--muted)" font-size="10">${years[0]}</text>
          <text x="${w - pad - 24}" y="${h - 10}" fill="var(--muted)" font-size="10">${years[years.length - 1]}</text>
        </svg>`;
    } else {
      document.getElementById("duel-trajectory-chart").innerHTML = `<div style="color:var(--muted);font-size:0.86rem;padding:12px 0;">Insufficient multi-season ${trajMode} history for selected players.</div>`;
    }

    document.getElementById("duel-phase-tbody").innerHTML = ["Powerplay", "Middle", "Death"]
      .map((ph) => {
        const pa = DATA.phase_splits.find((r) => r.player_name === a.player_name && r.match_phase === ph);
        const pb = DATA.phase_splits.find((r) => r.player_name === b.player_name && r.match_phase === ph);
        return `<tr>
          <td>${ph}</td>
          <td class="num">${pa ? `${fmtDec(pa.strike_rate)} (${pa.runs_scored}r)` : "N/A"}</td>
          <td class="num">${pb ? `${fmtDec(pb.strike_rate)} (${pb.runs_scored}r)` : "N/A"}</td>
        </tr>`;
      })
      .join("");
  }

  document.getElementById("duel-a").addEventListener("change", renderDuel);
  document.getElementById("duel-b").addEventListener("change", renderDuel);

  // VIEW 5: AUDIT & PROOF
  function renderAudit() {
    const qa = DATA.qa_metrics || {};
    document.getElementById("reconcile-banner").innerHTML = `
      <strong>Zero-Discrepancy Reconciliation Verified:</strong>
      Total regular-innings batter runs across <code>fact_deliveries</code> and <code>fact_match_batting</code> match at
      <strong>${fmtInt(qa.total_bat_runs_reconciled)}</strong> runs across <strong>${fmtInt(qa.clean_delivery_rows)}</strong> clean deliveries.
    `;
    document.getElementById("audit-tables-tbody").innerHTML = (DATA.table_counts || [])
      .map((t) => `<tr><td><code>${esc(t.table_name)}</code></td><td class="num"><strong>${fmtInt(t.row_count)}</strong></td></tr>`)
      .join("");

    const rules = [
      ["Raw delivery rows ingested", qa.raw_delivery_rows],
      ["Duplicate deliveries removed", qa.duplicate_delivery_rows_found],
      ["Super Over deliveries flagged", qa.super_over_deliveries],
      ["Not-out innings (incl. retired hurt)", qa.total_not_out_innings],
      ["Undefeated career batters (NULL avg)", qa.undefeated_career_batters],
      ["Zero-ball batting appearances", qa.zero_balls_faced_innings],
      ["Diamond ducks (0 balls, dismissed)", qa.zero_balls_dismissed_diamond_ducks],
      ["Zero legal-ball bowling spells", qa.zero_legal_balls_bowled_innings],
      ["Non-boundary 4s/6s excluded", qa.non_boundary_fours_or_sixes]
    ];
    document.getElementById("audit-rules-tbody").innerHTML = rules
      .map(([lbl, val]) => `<tr><td>${lbl}</td><td class="num"><strong>${fmtInt(val)}</strong></td></tr>`)
      .join("");
  }

  // SLIDE-OVER DOSSIER DRAWER
  function openDossier(playerName) {
    const p = DATA.player_cards.find((x) => x.player_name === playerName);
    if (!p) return;

    document.getElementById("dossier-name").textContent = p.player_name;
    document.getElementById("dossier-meta").textContent =
      `${p.primary_role} • ${p.primary_bat_franchise || p.primary_bowl_franchise || "IPL"} • ${p.debut_season}–${p.last_season}`;

    const phases = DATA.phase_splits.filter((r) => r.player_name === playerName);
    const seasonsBat = DATA.player_season_bat.filter((r) => r.player_name === playerName);
    const seasonsBowl = DATA.player_season_bowl.filter((r) => r.player_name === playerName);

    document.getElementById("dossier-body").innerHTML = `
      <div class="kpi-strip" style="margin-bottom:16px;">
        <div class="kpi-tile"><div class="kpi-k">Batting</div><div class="kpi-v">${fmtInt(p.bat_runs)}</div><div class="kpi-s">${p.bat_innings} Inn, ${p.bat_not_outs} NO, Avg ${fmtDec(p.bat_average)}</div></div>
        <div class="kpi-tile"><div class="kpi-k">Tempo</div><div class="kpi-v">${fmtDec(p.bat_strike_rate)}</div><div class="kpi-s">${p.bat_fours} 4s, ${p.bat_sixes} 6s, HS ${p.bat_highest_score}</div></div>
        <div class="kpi-tile"><div class="kpi-k">Bowling</div><div class="kpi-v">${p.bowl_wickets} Wkts</div><div class="kpi-s">${p.bowl_overs || "0.0"} Ov, Econ ${fmtDec(p.bowl_economy)}</div></div>
      </div>
      ${phases.length ? `
        <h3 style="margin:12px 0 6px;font-size:0.95rem;">Match Phase Splits</h3>
        <table style="margin-bottom:16px;">
          <thead><tr><th>Phase</th><th class="num">Runs</th><th class="num">Balls</th><th class="num">4s / 6s</th><th class="num">SR</th></tr></thead>
          <tbody>${phases.map((ph) => `<tr><td>${ph.match_phase}</td><td class="num">${ph.runs_scored}</td><td class="num">${ph.balls_faced}</td><td class="num">${ph.fours} / ${ph.sixes}</td><td class="num">${fmtDec(ph.strike_rate)}</td></tr>`).join("")}</tbody>
        </table>` : ""}
      ${seasonsBat.length ? `
        <h3 style="margin:12px 0 6px;font-size:0.95rem;">Season-by-Season Batting</h3>
        <table style="margin-bottom:16px;">
          <thead><tr><th>Year</th><th>Franchise</th><th class="num">Inn</th><th class="num">Runs</th><th class="num">Avg</th><th class="num">SR</th></tr></thead>
          <tbody>${seasonsBat.map((s) => `<tr><td>${s.season_year}</td><td>${esc(s.primary_franchise)}</td><td class="num">${s.innings}</td><td class="num"><strong>${s.runs}</strong></td><td class="num">${fmtDec(s.batting_average)}</td><td class="num">${fmtDec(s.strike_rate)}</td></tr>`).join("")}</tbody>
        </table>` : ""}
      ${seasonsBowl.length ? `
        <h3 style="margin:12px 0 6px;font-size:0.95rem;">Season-by-Season Bowling</h3>
        <table>
          <thead><tr><th>Year</th><th>Franchise</th><th class="num">Inn</th><th class="num">Overs</th><th class="num">Wkts</th><th class="num">Econ</th></tr></thead>
          <tbody>${seasonsBowl.map((s) => `<tr><td>${s.season_year}</td><td>${esc(s.primary_franchise)}</td><td class="num">${s.innings_bowled}</td><td class="num">${s.overs_decimal}</td><td class="num"><strong>${s.wickets}</strong></td><td class="num">${fmtDec(s.economy_rate)}</td></tr>`).join("")}</tbody>
        </table>` : ""}
    `;
    document.getElementById("dossier-backdrop").classList.add("open");
  }

  document.getElementById("dossier-close").addEventListener("click", () => {
    document.getElementById("dossier-backdrop").classList.remove("open");
  });
  document.getElementById("dossier-backdrop").addEventListener("click", (e) => {
    if (e.target.id === "dossier-backdrop") {
      document.getElementById("dossier-backdrop").classList.remove("open");
    }
  });

  function renderAllCharts() {
    renderSeasonEvolution();
    renderSeasonHonours();
    renderDuel();
  }

  renderExplorer();
  renderAllCharts();
  renderAudit();
})();
