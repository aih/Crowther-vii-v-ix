"use strict";
(function () {
  const D = window.FINDINGS;
  const USC = "https://uscode.linkedlegislation.org";
  const STAT = "https://statutes.linkedlegislation.org";
  const CROWTHER = [
    ["/us/usc/t20/s1681/a", "Title IX's prohibition"],
    ["/us/usc/t20/s1682", "Title IX's administrative enforcement"],
    ["/us/usc/t20/s1687", "Title IX's \"program or activity\""],
    ["/us/usc/t42/s2000d", "Title VI's prohibition (the model for Title IX)"],
    ["/us/usc/t42/s2000d–7", "Abrogation of state sovereign immunity under Titles VI and IX"],
    ["/us/usc/t42/s2000e/b", "Title VII's definition of \"employer\""],
    ["/us/usc/t42/s2000e–2/a", "Title VII's prohibition on employer practices"],
    ["/us/usc/t42/s2000e–5", "Title VII's charge-filing and enforcement scheme"],
    ["/us/usc/t42/s1981a", "Title VII's damages remedy (Civil Rights Act of 1991)"],
  ];
  const KIND = { findings: "Findings", purposes: "Purposes", policy: "Statement of policy", sense: "Sense of Congress", "sense-senate": "Sense of the Senate",
    intent: "Statement of intent", "legislative-history": "Legislative history directive", whereas: "Preamble",
    construction: "Rule of construction", "long-title": "Long title" };
  const REL = {
    "enacted-with": ["Enacted with the original passage", "Statements in the Act that enacted this passage, whose scope includes the enacting provision."],
    "amending-act": ["From Acts that amended this passage", "Statements in a later Act whose scope includes the amending provision. They speak to that amendment."],
    "names-title": ["Statements that name this title", "Statements in any law read whose text names this passage's title. They speak to the title as a whole."],
    "names-passing": ["Statements that mention this title in passing", "Commemorative and other findings that mention the title while describing something else."],
    "names-act": ["Statements that name the Civil Rights Act of 1964", "The text names the Act as a whole."],
  };

  const MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."];
  const date = (iso) => { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(iso || ""); return m ? `${MONTHS[+m[2] - 1]} ${+m[3]}, ${m[1]}` : (iso || ""); };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const enc = (id) => encodeURI(id);
  const uscUrl = (id, notes) => USC + enc(id) + (notes ? "#section-notes" : "");
  const statUrl = (id) => STAT + enc(id);

  // indexes
  const passages = new Map(), sectionOf = new Map(), statements = new Map(), linksByPassage = new Map(), linksByStatement = new Map();
  for (const s of D.sections) for (const p of s.passages) { passages.set(p.identifier, p); sectionOf.set(p.identifier, s); }
  for (const st of D.statements) statements.set(st.identifier, st);
  for (const l of D.links) {
    if (!linksByPassage.has(l.passage)) linksByPassage.set(l.passage, []);
    linksByPassage.get(l.passage).push(l);
    if (!linksByStatement.has(l.statement)) linksByStatement.set(l.statement, []);
    linksByStatement.get(l.statement).push(l);
  }
  const live = (l) => !["rejected"].includes((l.review || {}).status);
  const rejected = (st) => ((st || {}).review || {}).status === "rejected";
  const isStatement = (st) => st && !rejected(st) && !["long-title", "construction"].includes(st.kind);
  const linked = (st) => (linksByStatement.get(st.identifier) || []).some(live);

  function linksFor(pid) {
    const own = (linksByPassage.get(pid) || []).slice();
    const sec = sectionOf.get(pid);
    if (sec && sec.identifier !== pid) {
      // a subsection also carries what names its title, which is recorded on the section
      for (const l of linksByPassage.get(sec.identifier) || []) if (l.relation.startsWith("names")) own.push(l);
    } else if (sec) {
      // a section carries what attaches to its subsections
      for (const p of sec.passages) if (p.level === "subsection")
        for (const l of linksByPassage.get(p.identifier) || []) if (!l.relation.startsWith("names")) own.push({ ...l, via: p });
    }
    return own;
  }
  function counts(pid) {
    const c = { E: 0, A: 0, N: 0 };
    const seen = new Set();
    for (const l of linksFor(pid)) {
      if (!live(l) || !isStatement(statements.get(l.statement))) continue;
      const passing = (statements.get(l.statement).review || {}).mention === "passing";
      const k = l.relation === "enacted-with" ? "E" : l.relation === "amending-act" ? "A" : (l.relation === "names-title" && !passing) ? "N" : null;
      if (!k || seen.has(k + l.statement)) continue;
      seen.add(k + l.statement); c[k]++;
    }
    return c;
  }
  const total = (pid) => { const c = counts(pid), n = c.E + c.A + c.N; return n ? ` <span class="small meta">· ${n} statement${n > 1 ? "s" : ""}</span>` : ""; };

  // tree
  function renderTree(filter) {
    const f = (filter || "").toLowerCase().replace(/[-–]/g, "–");
    let html = "";
    for (const [key, t] of Object.entries(D.titles)) {
      const secs = D.sections.filter((s) => s.title === key);
      let items = "";
      for (const s of secs) {
        const subs = s.passages.filter((p) => p.level === "subsection");
        const hay = (s.citation + " " + s.heading + " " + subs.map((p) => p.citation + " " + p.heading).join(" ")).toLowerCase();
        if (f && !hay.includes(f)) continue;
        const sub = subs.map((p) => `<li><a href="#/p${enc(p.identifier)}" data-id="${esc(p.identifier)}">${esc(p.num)} ${esc(p.heading)}</a></li>`).join("");
        items += `<li><a href="#/p${enc(s.identifier)}" data-id="${esc(s.identifier)}">${esc(s.num)} ${esc(s.heading)}</a>${s.related ? ' <span class="flag">related</span>' : ""}${sub ? `<ul>${sub}</ul>` : ""}</li>`;
      }
      if (items) html += `<div class="t">${esc(t.name)}</div><ul>${items}</ul>`;
    }
    document.getElementById("tree").innerHTML = html || "<p>No passage matches.</p>";
    markCurrent();
  }
  function markCurrent() {
    const cur = decodeURI(location.hash.replace(/^#\/p/, ""));
    for (const a of document.querySelectorAll("#tree a")) {
      if (a.dataset.id === cur) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    }
  }

  // pieces
  const phrasesOf = (st) => Object.values(st.names || {}).concat(st.formula ? [st.formula] : []);
  function clean(text, st) {
    // the site's text repeats the heading before "Sec. N."; drop that copy
    if (st.heading && text.toLowerCase().startsWith(st.heading.toLowerCase() + " sec")) text = text.slice(st.heading.length + 1);
    return text;
  }
  function highlight(text, st) {
    let h = esc(text);
    for (const ph of phrasesOf(st)) {
      const e = esc(ph).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      h = h.replace(new RegExp(e, "i"), (m) => `<mark>${m}</mark>`);
    }
    return h;
  }
  const LONG = 1500;
  function quote(st) {
    const text = clean(st.text || "", st);
    if (text.length <= LONG) return `<div class="quote">${highlight(text, st)}</div>`;
    // a long statement shows the passage around the words that name the title, and the rest on request
    const lower = text.toLowerCase();
    const names = Object.values(st.names || {}).map((n) => lower.indexOf(n.toLowerCase())).filter((i) => i >= 0);
    const at = names.length ? Math.min(...names) : 0;
    let a = Math.max(0, at - 300), b = Math.min(text.length, at + 400);
    if (a > 0) a = text.lastIndexOf(" ", a) + 1;
    if (b < text.length) b = Math.max(text.indexOf(" ", b), b);
    const part = (a > 0 ? "… " : "") + text.slice(a, b) + (b < text.length ? " …" : "");
    return `<div class="quote">${highlight(part, st)}</div><details class="more"><summary>Full text (${Math.round(text.length / 100) / 10}k characters)</summary><div class="quote">${highlight(text, st)}</div></details>`;
  }
  function lodging(st) {
    if (st.kind === "long-title") return "Printed with the Act in the Statutes at Large, before the enacting clause.";
    const L = st.lodging || [];
    if (!L.length) return "<b>Statutes at Large only</b>, according to the US Code site's citation index.";
    return "<ul>" + L.map((x) => {
      const where = `<a href="${uscUrl(x.code, !!x.note)}">${esc(x.citation)}</a>`;
      const note = x.note ? ` (“${esc(x.note.heading)}”)` : "";
      const via = x.basis === "enclosing title" ? " — found through the enclosing title of the Act" : "";
      if (x.kind === "codified") return `<li>Codified in the Code's text at ${where}${via}</li>`;
      if (x.kind === "set-out") return `<li>Set out as a statutory note under ${where}${note}${x.similarity < 0.9 ? `; the note's text matches the enacted text at ${Math.round(x.similarity * 100)}%` : ""}${via}</li>`;
      if (x.kind === "described") return `<li>Summarized in a note under ${where}${note}${via}</li>`;
      if (x.kind === "referenced") return `<li>Referred to in a note under ${where}${note}${via}</li>`;
      return `<li>Cited in the text of ${where}${via}</li>`;
    }).join("") + "</ul>";
  }
  function reviewLine(r, what) {
    if (!r || r.status === "unreviewed") return what === "link" ? "" : `<p class="review">${what === "link" ? "Link" : "Statement"} awaiting review.</p>`;
    return `<p class="review ${esc(r.status)}">${what === "link" ? "Link" : "Statement"} ${esc(r.status)} on review${r.note ? ": " + esc(r.note) : ""}</p>`;
  }
  function card(st, link) {
    const links = [`<a href="${statUrl(st.identifier)}">Statutes at Large site</a>`];
    if (st.pdf) links.push(`<a href="${esc(st.pdf)}">page image (GovInfo)</a>`);
    if (st.compiled) links.push(`<a href="${esc(st.compiled)}">as amended (GPO compilation)</a>`);
    const cur = st.currency && st.currency.amended && st.currency.amended.status === "known_amended"
      ? `Amended since enactment. Latest amending law on record for this part: ${esc(st.currency.amended.latest.label)}. The GPO compilation shows the section as amended.` : "";
    const more = [
      link ? `<dt>Link basis</dt><dd class="basis">${link.via ? "Through " + esc(link.via.citation) + ": " : ""}${esc(link.evidence)}${link.level ? " · level: " + esc(link.level) : ""}</dd>
        <dt>From this section's notes</dt><dd>${(st.lodging || []).some((x) => x.kind === "codified" && x.code === link.section) ? "This statement is the text of this Code section." : link.findable_here ? "Yes, a note under this Code section points to it." : "Reached from the Code sections listed under In the Code."}</dd>` : "",
      `<dt>Scope basis</dt><dd class="basis">${st.pipeline && st.pipeline.scope ? "set on review" : esc(st.scope_basis)}</dd>`,
      st.survival ? `<dt>Status today</dt><dd>${esc(st.survival.status)}${st.survival.by ? " (" + esc(st.survival.by) + ")" : ""}${st.survival.note ? ". " + esc(st.survival.note) : ""}</dd>` : "",
      cur && !st.survival ? `<dt>Currency</dt><dd>${cur}</dd>` : "",
    ].join("");
    const reviews = reviewLine(st.review, "statement") + (link ? reviewLine(link.review, "link") : "");
    return `<article class="card">
      <header><span class="kind">${esc(KIND[st.kind] || st.kind)}</span>
        <a class="cite" href="#/s${enc(st.identifier)}">${esc(st.citation)}</a>
        <span class="meta">${esc(actName(st))}${st.enacted ? " · " + esc(date(st.enacted)) : ""}${st.stat ? " · " + esc(st.stat) : ""}</span></header>
      ${st.review && st.review.subject ? `<p class="subject">${esc(st.review.subject)}</p>` : st.heading && st.kind !== "long-title" ? `<p class="subject">${esc(st.heading)}</p>` : ""}
      ${quote(st)}
      <dl class="facts">
        <dt>Speaks for</dt><dd>${esc(scopeLabel(st))}</dd>
        <dt>In the Code</dt><dd>${lodging(st)}</dd>
        <dt>Originals</dt><dd>${links.join(" · ")}</dd>
      </dl>
      <details class="more"><summary>Details and review</summary><dl class="facts">${more}</dl>${reviews}</details>
    </article>`;
  }
  function actName(st) {
    return (st.review && st.review.act_name) || (st.short_titles || [])[0] || "";
  }
  function scopeLabel(st) {
    const act = st.citation.split(",")[0];
    if (st.scope_level === "law") return "the whole Act (" + act + ")";
    const rest = st.scope.slice(st.law.length).split("/").filter(Boolean);
    const UNIT = { t: "title", st: "subtitle", pt: "part", d: "division", ch: "chapter", spt: "subpart", sch: "subchapter" };
    let out = [], sec = false;
    for (const seg of rest) {
      const m = seg.match(/^([a-z]+?)([A-Z0-9].*|\.\d.*)$/);
      if (!sec && m && m[1] === "s") { out.push("§ " + m[2].replace(/^\./, "")); sec = true; }
      else if (!sec && m && UNIT[m[1]]) out.push(UNIT[m[1]] + " " + m[2]);
      else if (sec) out[out.length - 1] += "(" + seg + ")";
      else out.push(seg);
    }
    const where = out.join(", ") + " of " + act;
    return st.scope === st.identifier ? "this provision only: " + where : where;
  }

  // views
  const NOTE_903 = `<p class="alert">§ 903 refers to a section 1002 that Pub. L. 92-318 does not contain; the Code reads it as § 902. See <a href="#/report/title-ix-901">Title IX, § 901</a>, which also traces each part of § 901 to its source.</p>`;
  function viewPassage(pid) {
    const p = passages.get(pid), s = sectionOf.get(pid);
    if (!p) return `<h1>Not found</h1><p>No passage ${esc(pid)} in this data.</p>`;
    const t = D.titles[s.title];
    const all = linksFor(pid);
    const enactedBy = s.enacted_by ? `<a href="${statUrl(s.enacted_by)}">${esc(s.enacted_by_citation || s.enacted_by)}</a>` : "—";
    let html = `<p class="meta">${esc(t.name)}${s.related ? " · related section" : ""}</p>
      <h1>${esc(p.citation)} ${esc(p.heading)}</h1>
      <p class="meta"><a href="${uscUrl(pid)}">Read it on the US Code site</a> · Enacted by ${enactedBy}${p.added_by ? ` · This subsection: ${esc(p.added_by)}` : ""}</p>
      <details class="more"><summary>Source credit</summary><p class="small">${esc(s.credit)}</p></details>`;
    if (pid.startsWith("/us/usc/t20/s1683")) html += NOTE_903;
    if (pid.startsWith("/us/usc/t20/s1681")) html += `<p class="alert"><a href="#/report/title-ix-901">Title IX, § 901</a> traces each part of this section to the Act that enacted it.</p>`;
    if (s.part_of_title === false) html += `<p><span class="flag">Placed here by OLRC</span> OLRC placed this section in the Code's ${esc(t.label)} unit; Congress enacted it outside ${esc(t.name)}.</p>`;
    const empty = [], shown = new Set();
    let groups = "";
    for (const rel of ["enacted-with", "amending-act", "names-title", "names-passing", "names-act"]) {
      const passing = (l) => (statements.get(l.statement).review || {}).mention === "passing";
      const ls = all.filter((l) => (rel === "names-passing" ? l.relation === "names-title" && passing(l) : l.relation === rel && !(rel === "names-title" && passing(l)))
        && live(l) && isStatement(statements.get(l.statement)));
      const seen = new Set(); const uniq = ls.filter((l) => !seen.has(l.statement) && seen.add(l.statement));
      if (!uniq.length) { if (rel !== "names-act" && rel !== "names-passing") empty.push(REL[rel][0]); continue; }
      uniq.sort((a, b) => (statements.get(a.statement).enacted || "").localeCompare(statements.get(b.statement).enacted || ""));
      const cards = uniq.map((l) => {
        const st = statements.get(l.statement);
        if (shown.has(l.statement)) return `<p class="again"><a href="#/s${enc(st.identifier)}">${esc(st.citation)}</a> (${esc(KIND[st.kind] || st.kind)}, ${esc(actName(st))}), shown above.</p>`;
        shown.add(l.statement);
        return card(st, l);
      }).join("");
      if (rel === "names-passing") groups += `<details class="group"><summary>${esc(REL[rel][0])} (${uniq.length})</summary><p class="small meta">${esc(REL[rel][1])}</p>${cards}</details>`;
      else groups += `<h2>${esc(REL[rel][0])} (${uniq.length})</h2><p class="small meta">${esc(REL[rel][1])}</p>${cards}`;
    }
    if (empty.length) html += `<p class="none">None found: ${empty.map((e) => esc(e.toLowerCase())).join("; ")}. <a href="#/method">Method</a> describes the search.</p>`;
    html += groups;
    const lt = all.filter((l) => l.relation === "long-title" && live(l));
    const cons = all.filter((l) => statements.get(l.statement) && statements.get(l.statement).kind === "construction" && live(l));
    const rej = all.filter((l) => !live(l));
    if (lt.length || cons.length || rej.length) html += `<h2>Also on record</h2>`;
    if (lt.length) html += `<details><summary>Long titles (${lt.length})</summary><p class="small">The long title precedes the enacting clause. Courts consult it to resolve ambiguity.</p>${dedupe(lt).map((l) => card(statements.get(l.statement), l)).join("")}</details>`;
    if (cons.length) html += `<details><summary>Rules of construction (${cons.length})</summary>${dedupe(cons).map((l) => card(statements.get(l.statement), l)).join("")}</details>`;
    if (rej.length) html += `<details><summary>Proposed by the pipeline and rejected on review (${rej.length})</summary>${dedupe(rej).map((l) => card(statements.get(l.statement), l)).join("")}</details>`;
    if (p.level === "section") {
      const subs = s.passages.filter((x) => x.level === "subsection");
      if (subs.length) html += `<h2>Subsections</h2><ul>${subs.map((x) => `<li><a href="#/p${enc(x.identifier)}">${esc(x.citation)} ${esc(x.heading)}</a>${total(x.identifier)}</li>`).join("")}</ul>`;
    }
    return html;
  }
  const dedupe = (ls) => { const s = new Set(); return ls.filter((l) => !s.has(l.statement) && s.add(l.statement)); };

  function viewHome() {
    const rows = CROWTHER.filter(([id]) => passages.has(id)).map(([id, why]) => {
      const c = counts(id);
      return `<tr><td><a href="#/p${enc(id)}">${esc(passages.get(id).citation)}</a></td><td>${esc(why)}</td><td>${c.E}</td><td>${c.A}</td><td>${c.N}</td></tr>`;
    }).join("");
    const st = D.statements.filter((x) => isStatement(x) && linked(x))
      .sort((a, b) => (a.enacted || "").localeCompare(b.enacted || ""));
    return `<h1>Crowther v. Board of Regents, No. 25-183</h1>
      <p class="lede">Findings, purposes, statements of policy and the sense of Congress, and legislative history directives that Congress enacted and that bear on Title IX of the Education Amendments of 1972 and Titles VI and VII of the Civil Rights Act of 1964.</p>
      <ul class="start">
        <li><a href="#/report">Reports</a>: the findings in summary, state immunity under § 2000d-7, and how Title IX's § 901 is put together.</li>
        <li><a href="#/statements">Findings/Purposes</a>: each statement, with its text and where it sits in the Code.</li>
        <li>A passage on the left, or one of those below: the statements that bear on it.</li>
      </ul>
      <h2>Passages at issue in Crowther</h2>
      <p class="small meta">Counts of statements: enacted with the passage, from Acts that amended it, and naming its title.</p>
      <div class="scroll"><table><thead><tr><th>Passage</th><th>Description</th><th>Enacted with it</th><th>Amending Acts</th><th>Naming the title</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${NOTE_903}
      <p>The ${st.length} statements found are listed by kind under <a href="#/statements">Findings/Purposes</a>.</p>
      <p class="small meta">Collected ${esc(date(D.generated))} from the two sites' APIs.${D.review && D.review.reviewer ? " Reviewed by " + esc(D.review.reviewer) + ", " + esc(date(D.review.date)) + "." : ""}</p>`;
  }
  function viewReport(slug) {
    const all = window.REPORTS || {};
    const r = all[slug];
    if (!r) return `<h1>Not found</h1><p>No report at ${esc(slug)}.</p>`;
    const tabs = Object.entries(all).map(([s, x]) => `<a href="${esc(x.route)}"${s === slug ? ' aria-current="page"' : ""}>${esc(x.label)}</a>`).join("");
    return `<nav class="tabs noprint" aria-label="Reports">${tabs}</nav><p class="noprint"><a class="button" href="${esc(r.pdf)}" download>Download PDF</a></p><div class="report">${r.html}</div>`;
  }
  function viewStatement(sid) {
    const st = statements.get(sid);
    if (!st) return `<h1>Not found</h1>`;
    const ls = (linksByStatement.get(sid) || []).filter(live);
    const by = {};
    for (const l of ls) (by[l.relation] = by[l.relation] || []).push(l);
    let html = `<h1>${esc(st.citation)}</h1>${card(st)}<h2>Passages it covers</h2>`;
    if (!ls.length) html += `<p class="none">Under the rules in Method, this statement covers none of the three titles' passages.</p>`;
    for (const [rel, arr] of Object.entries(by)) {
      html += `<h3>${esc((REL[rel] || ["Long title"])[0])}</h3><ul>${arr.map((l) => `<li><a href="#/p${enc(l.passage)}">${esc(passages.get(l.passage) ? passages.get(l.passage).citation : l.passage)}</a> <span class="basis">${esc(l.evidence)}</span></li>`).join("")}</ul>`;
    }
    return html;
  }
  function viewStatements() {
    const groups = {};
    const shown = D.statements.filter((st) => !rejected(st) && linked(st));
    const rest = D.statements.filter((st) => !shown.includes(st) && st.kind !== "long-title");
    for (const st of shown) (groups[st.kind] = groups[st.kind] || []).push(st);
    let html = `<h1>Findings/Purposes</h1><p>Every statement linked to a passage, by kind. Long titles, rules of construction, and statements read without a link are at the end.</p>`;
    const tail = [];
    for (const k of Object.keys(KIND)) {
      if (!groups[k]) continue;
      const late = k === "long-title" || k === "construction";
      if (late) tail.push(k);
      html += `${late ? `<details class="group"><summary>${esc(KIND[k])} (${groups[k].length})</summary>` : ""}<h2${late ? ' class="sr"' : ""}>${esc(KIND[k])} (${groups[k].length})</h2><div class="scroll"><table><thead><tr><th>Provision</th><th>Act</th><th>In the Code</th><th>Passages</th></tr></thead><tbody>${groups[k].map((st) => `<tr><td><a href="#/s${enc(st.identifier)}">${esc(st.citation)}</a></td><td>${esc(actName(st))}${actName(st) ? ", " : ""}${esc((st.enacted || "").slice(0, 4))}${st.review && st.review.subject ? `<br><span class="small meta">${esc(st.review.subject)}</span>` : ""}</td><td>${esc([...new Set((st.lodging || []).map((x) => ({ codified: "Code text, ", "set-out": "note under ", described: "described in a note under ", referenced: "referred to under ", "cited-in-text": "cited in the text of " }[x.kind] || "") + x.citation))].join("; ") || (k === "long-title" ? "" : "Statutes at Large only"))}</td><td>${new Set((linksByStatement.get(st.identifier) || []).filter(live).map((l) => l.passage)).size}</td></tr>`).join("")}</tbody></table></div>${late ? "</details>" : ""}`;
    }
    html += `<details><summary>Read without a link, or rejected (${rest.length})</summary><ul>${rest.map((st) => `<li><a href="#/s${enc(st.identifier)}">${esc(st.citation)}</a> — ${esc(KIND[st.kind] || st.kind)}: ${esc(st.heading)}${rejected(st) ? " <b>(rejected: " + esc(st.review.note || "") + ")</b>" : ""}</li>`).join("")}</ul></details>`;
    return html;
  }
  function viewLaws() {
    const item = (law) => {
      const found = (law.read || []).filter((r) => r.result === "statement");
      const headingOnly = (law.read || []).filter((r) => r.result === "heading only, no formula in text");
      return `<details class="law"><summary>${esc(law.label)}${law.short_titles[0] ? " — " + esc(law.short_titles[0]) : ""} (${esc((law.enacted || "").slice(0, 4))})${found.length ? `: ${found.length} statement${found.length > 1 ? "s" : ""}` : ""}</summary>
        <p class="small">${esc(law.citation)}, enacted ${esc(date(law.enacted))}. ${(law.read || []).length} of ${law.sections} sections read.</p>
        <p class="small"><b>Long title:</b> ${esc(law.long_title)}</p>
        <p class="small"><b>Provisions touching the passages:</b> ${law.touching.map((t) => `<a href="${statUrl(t)}">${esc(t)}</a>`).join(", ") || "found by the keyword search"}</p>
        ${found.length ? `<p class="small"><b>Statements:</b> ${found.map((r) => `<a href="#/s${enc(r.statement)}">${esc(r.statement)}</a> (${esc(r.kinds.join(", "))})`).join("; ")}</p>` : ""}
        ${headingOnly.length ? `<p class="small"><b>Heading matched only:</b> ${headingOnly.map((r) => esc(r.identifier + " " + (r.heading || ""))).join("; ")}</p>` : ""}
      </details>`;
    };
    const all = Object.values(D.laws);
    const has = (law) => (law.read || []).some((r) => r.result === "statement");
    const withSt = all.filter(has), without = all.filter((l) => !has(l));
    return `<h1>Laws read</h1><p>Every law that enacted or amended a passage, that a note under a passage cites, or that the keyword search found. Open a law to see its long title, the sections read and what was found.</p>
      <h2>Laws where the search found a statement (${withSt.length})</h2>${withSt.map(item).join("")}
      <details class="group"><summary>Laws where it found none (${without.length})</summary>${without.map(item).join("")}</details>`;
  }
  function viewMethod() {
    const cmp = (D.comparison || []).map((c) => `<tr><td>${esc(c.item)}</td><td>${esc(c.human)}</td><td>${esc(c.pipeline)}</td><td>${esc(c.cause)}</td></tr>`).join("");
    const qs = (D.sweep || {}).queries || [];
    const sw = qs.map((q) => `<li>${esc(q.query)}: HTTP ${esc(q.status)}, ${esc(q.hits)} results read</li>`).join("");
    const swOk = qs.filter((q) => +q.status === 200).length;
    return `<h1>Method</h1>
      <h2>Sources</h2><p>The US Code site (<a href="${USC}">uscode.linkedlegislation.org</a>), OLRC's USLM for each Code section with its source credit and notes; the Statutes at Large site (<a href="${STAT}">statutes.linkedlegislation.org</a>), each law's table of contents, long title and section text as enacted, and its citation index of Code sections that cite a law section.</p>
      <h2>Scope of the search</h2><p>Enacted laws reached three ways: by amending these sections, by a note under them, or by the keyword search. Committee reports, floor statements and unenacted bills are outside it.</p>
      <h2>Steps</h2><ol>
        <li>The passages: every section of 20 U.S.C. ch. 38 and 42 U.S.C. ch. 21 subch. V and VI, and each subsection; 42 U.S.C. 1981a as a related section.</li>
        <li>The laws: every law in those sections' source credits and amendment notes, and every law a statutory note under them sets out or describes.</li>
        <li>The statements: in each law, every section of a law of 70 sections or fewer, and for a larger law its top-level sections, the sections whose headings name findings, purposes, policy or the sense of Congress, and the sections in each unit that holds a provision touching a passage. A section is a statement when its text, outside quotation marks, opens a statement: "Congress finds", "The purposes of this Act are", "It is the policy of", "the sense of Congress", "It is the intent of Congress", "considered legislative history", "Whereas".</li>
        <li>Scope: the unit the statement's own words name ("this Act", "this title", "this section"); otherwise its section for a subsection of an operative section, and for an opening section the Act or the unit that holds it.</li>
        <li>Links: enacted with the original passage (the enacting provision is within the statement's scope); amending Act (an amendment note names the subsection, or the source credit the section, and the amending provision is within scope); names the title (the text names it).</li>
        <li>Lodging: the citation index's Code sections citing the statement; for a note, whether the note quotes the statement (set out) or describes it.</li>
        <li>A keyword search of the Statutes at Large site for statements that name a title in laws that never amended it: ${qs.length} queries, ${swOk} answered.${sw ? `<details class="more"><summary>The queries</summary><ul>${sw}</ul></details>` : ""}</li>
      </ol>
      <h2>Legal status of the Code placement</h2><p>Titles 20 and 42 of the Code are not positive law. Where OLRC places a provision, in the text or in a note, is editorial, and the Statutes at Large govern (1 U.S.C. 204(a)).</p>
      <h2>Person and program compared</h2>
      ${cmp ? `<p>A person's reading of the Code's notes and the Statutes at Large, set beside what the pipeline found, item by item.</p><details class="group"><summary>The comparison (${(D.comparison || []).length} items)</summary><p class="small">The middle column is a read of the US Code site's notes and the Statutes at Large site's text the way a person would do it, done by Claude and awaiting a person's check.</p><div class="scroll"><table><thead><tr><th>Item</th><th>Reading the Code and Statutes at Large</th><th>The pipeline</th><th>Cause of a difference</th></tr></thead><tbody>${cmp}</tbody></table></div></details>` : "<p>No comparison recorded.</p>"}
      ${D.log && D.log.length ? `<details class="group"><summary>Pipeline log (${D.log.length})</summary><ul>${D.log.map((l) => `<li>${esc(l)}</li>`).join("")}</ul></details>` : ""}`;
  }

  function route() {
    const h = decodeURI(location.hash || "#/");
    const main = document.getElementById("main");
    let html;
    if (h.startsWith("#/p/")) html = viewPassage(h.slice(3));
    else if (h.startsWith("#/s/")) html = viewStatement(h.slice(3));
    else if (h === "#/report") html = viewReport("report");
    else if (h.startsWith("#/report/")) html = viewReport(h.slice(9));
    else if (h === "#/statements") html = viewStatements();
    else if (h === "#/laws") html = viewLaws();
    else if (h === "#/method") html = viewMethod();
    else if (h === "#/" || h === "#" || h === "") html = viewHome();
    else html = `<h1>Not found</h1><p>Nothing at ${esc(h)}. Passages are at #/p/us/usc/…, statements at #/s/us/pl/….</p>`;
    main.innerHTML = html;
    markCurrent();
    const section = h.startsWith("#/report") ? "#/report" : h.startsWith("#/s/") || h === "#/statements" ? "#/statements" : ["#/laws", "#/method"].includes(h) ? h : "#/";
    document.querySelectorAll(".top nav a").forEach((a) => { if (a.getAttribute("href") === section) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    const h1 = main.querySelector("h1");
    document.title = (h1 ? h1.textContent + " · " : "") + "Enacted findings and purposes";
    if (window.matchMedia("(max-width: 52rem)").matches) { document.getElementById("treebox").open = false; }
    if (h !== "#/" && h !== "") { main.focus({ preventScroll: true }); main.scrollIntoView(); } else window.scrollTo(0, 0);
  }
  document.getElementById("filter").addEventListener("input", (e) => renderTree(e.target.value));
  window.addEventListener("hashchange", route);
  if (window.matchMedia("(max-width: 52rem)").matches) document.getElementById("treebox").open = false;
  renderTree("");
  route();
})();
