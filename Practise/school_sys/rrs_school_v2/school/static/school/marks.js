/* Excel-like mark entry: every subject of the class in one window. */
(() => {
  const $ = s => document.querySelector(s);
  let D, cols = [], rows = [], cell = {}, dirty = new Set(), sel = null, anchor = null, dragging = false, focus = {r: 0, c: 0};
  const KEYS = ['cq', 'short', 'mcq', 'practical', 'other'];

  const fmt = v => (v === null || v === undefined || v === '') ? '' : (Number.isInteger(+v) ? String(+v) : String(+(+v).toFixed(1)));
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

  async function load() {
    const r = await fetch(GRID.url + '?' + GRID.qs);
    D = await r.json();
    build();
  }

  function build() {
    rows = D.students;
    cols = [];
    D.subjects.forEach((s, si) => s.components.forEach((c, ci) => cols.push({si, ci, s, c, key: c.key, max: +c.max})));
    const subjSel = $('#f-subj');
    subjSel.innerHTML = '<option value="">All subjects</option>' + D.subjects.map((s, i) => `<option value="${i}">${esc(s.code)} · ${esc(s.name)}</option>`).join('');
    let h1 = `<tr><th class="stick c0" rowspan="2">Roll</th><th class="stick c1" rowspan="2">Student</th>`;
    let h2 = '';
    D.subjects.forEach((s, si) => {
      const span = s.components.length + 1;
      h1 += `<th colspan="${span}" class="sub subject-col" data-subj="${si}" title="${esc(s.name)}${s.optional ? ' (optional / 4th)' : ''}">${esc(s.code)} · ${esc(s.name.length > 22 ? s.name.slice(0, 21) + '…' : s.name)}${s.optional ? ' *' : ''}</th>`;
      s.components.forEach((c, ci) => {
        const pg = s.pass[c.pg];
        h2 += `<th class="subject-col" data-subj="${si}" data-col="${cols.findIndex(x => x.si === si && x.ci === ci)}" title="Double-click: fill full marks. Pass group ${c.pg}: min ${pg}">${esc(c.label)}<br><b>${c.max}</b></th>`;
      });
      h2 += `<th class="sub subject-col" data-subj="${si}">Σ<br><b>${s.total}</b></th>`;
    });
    h1 += `<th rowspan="2" class="sub">Total</th></tr>`;
    let body = '';
    rows.forEach((st, r) => {
      body += `<tr data-r="${r}"><td class="stick c0" data-row="${r}" style="cursor:pointer">${esc(st.roll ?? '')}</td><td class="stick c1"><b class="student-name">${esc(st.name)}</b> <small class="student-meta muted">${esc(st.sid)} · ${esc(st.section)}${st.group ? ' · ' + esc(st.group) : ''}</small></td>`;
      D.subjects.forEach((s, si) => {
        const ok = st.subjects.includes(s.id);
        const m = D.marks[st.id + ':' + s.id];
        s.components.forEach((c, ci) => {
          const col = cols.findIndex(x => x.si === si && x.ci === ci);
          if (!ok) { body += `<td class="na subject-col" data-subj="${si}"></td>`; return; }
          const v = m ? (m.a ? 'AB' : fmt(m[c.key])) : '';
          body += `<td class="subject-col${m && m.a ? ' abs' : ''}" data-subj="${si}" data-r="${r}" data-c="${col}"><input value="${v}" inputmode="decimal" autocomplete="off"></td>`;
        });
        body += ok ? `<td class="tot subject-col" data-subj="${si}" data-t="${r}:${si}"></td>` : `<td class="na subject-col" data-subj="${si}"></td>`;
      });
      body += `<td class="tot" data-gt="${r}"></td></tr>`;
    });
    $('#sheet').innerHTML = `<table><thead>${h1}<tr>${h2}</tr></thead><tbody>${body}</tbody></table>`;
    cell = {};
    document.querySelectorAll('td[data-c]').forEach(td => { cell[td.dataset.r + ':' + td.dataset.c] = td; });
    rows.forEach((_, r) => { D.subjects.forEach((__, si) => total(r, si)); grand(r); });
    dirty.clear();
    if (localStorage.getItem('rrs-mark-subject')) {
      $('#f-subj').value = localStorage.getItem('rrs-mark-subject');
      applySubjectFilter();
    }
    status();
  }

  const input = (r, c) => { const td = cell[r + ':' + c]; return td ? td.firstChild : null; };
  const colsOf = si => cols.map((c, i) => c.si === si ? i : -1).filter(i => i >= 0);

  function total(r, si) {
    let t = 0, any = false, abs = false;
    colsOf(si).forEach(c => { const i = input(r, c); if (!i) return; const v = i.value.trim(); if (/^a/i.test(v)) abs = true; else if (v !== '') { t += parseFloat(v) || 0; any = true; } });
    const td = document.querySelector(`[data-t="${r}:${si}"]`);
    if (td) td.textContent = abs ? 'AB' : any ? fmt(t) : '';
  }
  function grand(r) {
    let t = 0;
    document.querySelectorAll(`[data-t^="${r}:"]`).forEach(td => { const v = parseFloat(td.textContent); if (!isNaN(v)) t += v; });
    const td = document.querySelector(`[data-gt="${r}"]`);
    if (td) td.textContent = t ? fmt(t) : '';
  }

  function validate(r, c) {
    const td = cell[r + ':' + c], i = td.firstChild, v = i.value.trim();
    let bad = false;
    if (v !== '' && !/^a/i.test(v)) { const n = Number(v); bad = isNaN(n) || n < 0 || n > cols[c].max; }
    td.classList.toggle('bad', bad);
    td.classList.toggle('abs', /^a/i.test(v));
    return !bad;
  }

  function changed(r, c, silent) {
    const i = input(r, c);
    let v = i.value.trim();
    const si = cols[c].si;
    if (/^a/i.test(v)) {            // A / AB = absent for whole subject
      colsOf(si).forEach(cc => { const x = input(r, cc); if (x) { x.value = 'AB'; validate(r, cc); cell[r + ':' + cc].classList.add('dirty'); } });
    } else {
      colsOf(si).forEach(cc => { const x = input(r, cc); if (x && /^a/i.test(x.value) && cc !== c) { x.value = ''; validate(r, cc); } });
    }
    validate(r, c);
    cell[r + ':' + c].classList.add('dirty');
    dirty.add(r + ':' + si);
    total(r, si); grand(r);
    if (!silent) status();
  }

  function status(extra) {
    const bad = document.querySelectorAll('td.bad').length;
    $('#status').innerHTML = `${rows.length} students · ${D.subjects.length} subjects · <b>${dirty.size}</b> unsaved subject sheets${bad ? ` · <span class="fail">${bad} invalid cells</span>` : ''}${sel ? ` · ${selCells().length} selected` : ''}${extra ? ' · ' + extra : ''}`;
  }
  function toggleTools() {
    const hidden=$('#mark-tools').classList.toggle('tools-hidden');
    $('#mark-tips').classList.toggle('tools-hidden',hidden);
    $('#toggle-tools').textContent=hidden?'Show tools':'Hide tools';
    localStorage.setItem('rrs-mark-tools-hidden',hidden?'1':'0');
  }
  function toggleMarkControls() {
    const hidden=$('#mark-controls').classList.toggle('mark-controls-hidden');
    $('#toggle-mark-controls').textContent=hidden?'Show controls':'Hide controls';
    localStorage.setItem('rrs-mark-controls-hidden',hidden?'1':'0');
  }
  function toggleIdentity() {
    const hidden=$('#sheet').classList.toggle('identity-hidden');
    $('#toggle-identity').textContent=hidden?'Show student details':'Hide student details';
    localStorage.setItem('rrs-mark-identity-hidden',hidden?'1':'0');
  }
  function applySubjectFilter() {
    const selected=$('#f-subj').value;
    $('#sheet').classList.toggle('single-subject', selected !== '');
    document.querySelectorAll('.subject-col').forEach(el=>el.classList.toggle('is-hidden',selected!=='' && el.dataset.subj!==selected));
    localStorage.setItem('rrs-mark-subject',selected);
  }

  /* ---------- selection ---------- */
  function setSel(a, b) {
    document.querySelectorAll('td.sel').forEach(t => t.classList.remove('sel'));
    if (!a) { sel = null; return; }
    sel = {r1: Math.min(a.r, b.r), r2: Math.max(a.r, b.r), c1: Math.min(a.c, b.c), c2: Math.max(a.c, b.c)};
    selCells().forEach(([r, c]) => cell[r + ':' + c].classList.add('sel'));
    status();
  }
  function selCells() {
    const out = [];
    if (!sel) return out;
    for (let r = sel.r1; r <= sel.r2; r++) for (let c = sel.c1; c <= sel.c2; c++) if (cell[r + ':' + c]) out.push([r, c]);
    return out;
  }

  /* ---------- navigation ---------- */
  function go(r, c, dr, dc) {
    let nr = r + dr, nc = c + dc;
    while (nr >= 0 && nr < rows.length && nc >= 0 && nc < cols.length) {
      const i = input(nr, nc);
      if (i) { i.focus(); i.select(); return true; }
      nr += dr; nc += dc;
    }
    return false;
  }

  function fillRange(mode) {          // Ctrl+D / Ctrl+R
    if (!sel) return;
    selCells().forEach(([r, c]) => {
      const src = mode === 'down' ? cell[sel.r1 + ':' + c] : cell[r + ':' + sel.c1];
      if (!src || (mode === 'down' && r === sel.r1) || (mode === 'right' && c === sel.c1)) return;
      const t = input(r, c);
      if (t && cols[c].max >= 0) { t.value = src.firstChild.value; changed(r, c, true); }
    });
    status();
  }

  /* ---------- fill tools ---------- */
  function applyFill() {
    const si = $('#f-subj').value, comp = $('#f-comp').value, mode = $('#f-mode').value, scope = $('#f-scope').value;
    const val = parseFloat($('#f-val').value) || 0, rmin = parseFloat($('#f-rmin').value) || 0, rmax = parseFloat($('#f-rmax').value) || 100;
    if (scope === 'sel' && !sel) { status('select some cells first'); return 0; }
    let n = 0;
    const list = scope === 'sel' ? selCells() : Object.keys(cell).map(k => k.split(':').map(Number));
    list.forEach(([r, c]) => {
      const col = cols[c];
      if (si !== '' && col.si !== +si) return;
      if (comp && col.key !== comp) return;
      const i = input(r, c);
      if (!i || (scope === 'empty' && i.value.trim() !== '')) return;
      let v;
      if (mode === 'full') v = col.max;
      else if (mode === 'fixed') v = Math.min(val, col.max);
      else if (mode === 'pct') v = Math.round(col.max * val / 100);
      else v = Math.round(col.max * (rmin + Math.random() * (rmax - rmin)) / 100);
      i.value = fmt(v);
      changed(r, c, true); n++;
    });
    status(`${n} cells filled`);
    return n;
  }

  function clearScope() {
    const scope = $('#f-scope').value;
    const si = $('#f-subj').value, comp = $('#f-comp').value;
    if (scope === 'sel' && !sel) return;
    const list = scope === 'sel' ? selCells() : Object.keys(cell).map(k => k.split(':').map(Number));
    if (scope !== 'sel' && !confirm('Clear every matching cell?')) return;
    list.forEach(([r, c]) => {
      const col = cols[c];
      if ((si !== '' && col.si !== +si) || (comp && col.key !== comp)) return;
      const i = input(r, c);
      if (i && i.value !== '') { i.value = ''; changed(r, c, true); }
    });
    status('cleared');
  }

  /* ---------- save ---------- */
  async function save() {
    if (document.querySelector('td.bad')) { status('<span class="fail">fix the red cells first</span>'); return; }
    const cells = [];
    dirty.forEach(k => {
      const [r, si] = k.split(':').map(Number);
      const st = rows[r], s = D.subjects[si], v = {};
      let a = false;
      colsOf(si).forEach(c => {
        const i = input(r, c); if (!i) return;
        const x = i.value.trim();
        if (/^a/i.test(x)) a = true; else v[cols[c].key] = x;
      });
      cells.push({s: st.id, j: s.id, a, v});
    });
    if (!cells.length) { status('nothing to save'); return; }
    $('#save').disabled = true;
    const r = await fetch(GRID.save, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRFToken': GRID.csrf}, body: JSON.stringify({cells})});
    $('#save').disabled = false;
    if (!r.ok) { status('<span class="fail">save failed (' + r.status + ')</span>'); return; }
    const d = await r.json();
    const failed = new Set((d.errors || []).map(e => e.s + ':' + e.j));
    const next = new Set();
    dirty.forEach(k => {
      const [r2, si] = k.split(':').map(Number);
      if (failed.has(rows[r2].id + ':' + D.subjects[si].id)) next.add(k);
      else colsOf(si).forEach(c => cell[r2 + ':' + c] && cell[r2 + ':' + c].classList.remove('dirty'));
    });
    dirty = next;
    const box = $('#errs');
    box.style.display = d.errors && d.errors.length ? 'block' : 'none';
    box.innerHTML = '<b class="fail">Not saved:</b><ul>' + (d.errors || []).map(e => `<li>${esc(e.msg)}</li>`).join('') + '</ul>';
    status(`<b>${d.saved}</b> saved${d.deleted ? ', ' + d.deleted + ' cleared' : ''}`);
  }

  /* ---------- events ---------- */
  document.addEventListener('DOMContentLoaded', () => {
    const sheet = $('#sheet');
    sheet.addEventListener('input', e => { const td = e.target.closest('td[data-c]'); if (td) changed(+td.dataset.r, +td.dataset.c); });
    sheet.addEventListener('focusin', e => {
      const td = e.target.closest('td[data-c]'); if (!td) return;
      focus = {r: +td.dataset.r, c: +td.dataset.c};
      if (!dragging) { e.target.select(); if (!anchor || !e.shiftKey) { anchor = focus; } }
    });
    sheet.addEventListener('mousedown', e => {
      const rn = e.target.closest('td[data-row]');
      if (rn) { const r = +rn.dataset.row; setSel({r, c: 0}, {r, c: cols.length - 1}); return; }
      const th = e.target.closest('th[data-col],th[data-subj]');
      if (th) {
        if (th.dataset.col !== undefined) { const c = +th.dataset.col; setSel({r: 0, c}, {r: rows.length - 1, c}); }
        else { const cs = colsOf(+th.dataset.subj); setSel({r: 0, c: cs[0]}, {r: rows.length - 1, c: cs[cs.length - 1]}); }
        return;
      }
      const td = e.target.closest('td[data-c]'); if (!td) return;
      const p = {r: +td.dataset.r, c: +td.dataset.c};
      if (e.shiftKey && anchor) { e.preventDefault(); setSel(anchor, p); return; }
      anchor = p; dragging = true; setSel(null);
    });
    sheet.addEventListener('mouseover', e => {
      if (!dragging || !(e.buttons & 1)) return;
      const td = e.target.closest('td[data-c]'); if (!td) return;
      const p = {r: +td.dataset.r, c: +td.dataset.c};
      if (p.r !== anchor.r || p.c !== anchor.c) { setSel(anchor, p); window.getSelection().removeAllRanges(); }
    });
    document.addEventListener('mouseup', () => { dragging = false; });
    sheet.addEventListener('dblclick', e => {
      const th = e.target.closest('th[data-col]'); if (!th) return;
      const c = +th.dataset.col;
      rows.forEach((_, r) => { const i = input(r, c); if (i) { i.value = fmt(cols[c].max); changed(r, c, true); } });
      status('column filled with full marks');
    });
    sheet.addEventListener('keydown', e => {
      const td = e.target.closest('td[data-c]'); if (!td) return;
      const r = +td.dataset.r, c = +td.dataset.c, k = e.key;
      if ((e.ctrlKey || e.metaKey) && k.toLowerCase() === 's') { e.preventDefault(); save(); return; }
      if ((e.ctrlKey || e.metaKey) && k.toLowerCase() === 'd') { e.preventDefault(); if (!sel) setSel({r: Math.max(r - 1, 0), c}, {r, c}); fillRange('down'); return; }
      if ((e.ctrlKey || e.metaKey) && k.toLowerCase() === 'r') { e.preventDefault(); if (!sel) setSel({r, c: Math.max(c - 1, 0)}, {r, c}); fillRange('right'); return; }
      if (e.shiftKey && k.startsWith('Arrow')) {
        e.preventDefault();
        const d = {ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1]}[k];
        const cur = sel ? {r: focus.r === sel.r1 && anchor.r !== sel.r1 ? sel.r1 : (anchor.r === sel.r1 ? sel.r2 : sel.r1), c: anchor.c === sel.c1 ? sel.c2 : sel.c1} : focus;
        const nxt = {r: Math.min(Math.max(cur.r + d[0], 0), rows.length - 1), c: Math.min(Math.max(cur.c + d[1], 0), cols.length - 1)};
        setSel(anchor, nxt); return;
      }
      if (k === 'Enter' || k === 'ArrowDown') { e.preventDefault(); setSel(null); go(r, c, e.shiftKey ? -1 : 1, 0); }
      else if (k === 'ArrowUp') { e.preventDefault(); setSel(null); go(r, c, -1, 0); }
      else if (k === 'ArrowRight') { e.preventDefault(); setSel(null); go(r, c, 0, 1); }
      else if (k === 'ArrowLeft') { e.preventDefault(); setSel(null); go(r, c, 0, -1); }
      else if ((k === 'Delete' || k === 'Backspace') && sel && selCells().length > 1) {
        e.preventDefault();
        selCells().forEach(([rr, cc]) => { const i = input(rr, cc); if (i && i.value !== '') { i.value = ''; changed(rr, cc, true); } });
        status();
      }
    });
    sheet.addEventListener('copy', e => {
      if (!sel || selCells().length < 2) return;
      e.preventDefault();
      let out = [];
      for (let r = sel.r1; r <= sel.r2; r++) { const line = []; for (let c = sel.c1; c <= sel.c2; c++) { const i = input(r, c); line.push(i ? i.value : ''); } out.push(line.join('\t')); }
      e.clipboardData.setData('text/plain', out.join('\n'));
    });
    sheet.addEventListener('paste', e => {
      const td = e.target.closest('td[data-c]'); if (!td) return;
      const text = (e.clipboardData || window.clipboardData).getData('text');
      if (!/[\t\n]/.test(text.trim())) {
        if (sel && selCells().length > 1) { e.preventDefault(); selCells().forEach(([r, c]) => { const i = input(r, c); if (i) { i.value = text.trim(); changed(r, c, true); } }); status(); }
        return;
      }
      e.preventDefault();
      const r0 = +td.dataset.r, c0 = +td.dataset.c;
      text.replace(/\r/g, '').replace(/\n+$/, '').split('\n').forEach((line, dr) => line.split('\t').forEach((v, dc) => {
        const i = input(r0 + dr, c0 + dc); if (i) { i.value = v.trim(); changed(r0 + dr, c0 + dc, true); }
      }));
      status('pasted');
    });
    $('#save').onclick = save;
    $('#toggle-tools').onclick=toggleTools;
    $('#toggle-mark-controls').onclick=toggleMarkControls;
    $('#toggle-identity').onclick=toggleIdentity;
    $('#f-subj').onchange=applySubjectFilter;
    if(localStorage.getItem('rrs-mark-tools-hidden')==='1') toggleTools();
    if(localStorage.getItem('rrs-mark-controls-hidden')==='1') toggleMarkControls();
    if(localStorage.getItem('rrs-mark-identity-hidden')==='1') toggleIdentity();
    $('#f-apply').onclick = applyFill;
    $('#f-clear').onclick = clearScope;
    $('#f-random').onclick = () => {
      if (!confirm('TEST ONLY: fill every cell of this view with random marks (overwrites existing)?')) return;
      $('#f-subj').value = ''; $('#f-comp').value = ''; $('#f-mode').value = 'rand'; $('#f-scope').value = 'all';
      $('#f-rmin').value = 55; $('#f-rmax').value = 98; applyFill();
    };
    $('#f-mode').onchange = e => {
      const m = e.target.value;
      $('#w-val').style.display = (m === 'fixed' || m === 'pct') ? '' : 'none';
      $('#w-rand').style.display = m === 'rand' ? '' : 'none';
      $('#l-val').textContent = m === 'pct' ? 'Percent of full marks' : 'Value';
    };
    $('#f-mode').onchange({target: $('#f-mode')});
    window.addEventListener('beforeunload', e => { if (dirty.size) { e.preventDefault(); e.returnValue = ''; } });
    load();
  });
})();
