# ruff: noqa
#!/usr/bin/env python3
"""Measure panel: inspector block + CSS + JS module, anchored insertions."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
p = ROOT / "web/index.html"
t = p.read_text()

if "measureLoad" in t:
    print("  skip (already applied): measure panel present")
    raise SystemExit(0)

CSS = """  .mnum{width:56px}
  #measureBox .mq-row{cursor:pointer}
  #measureBox .mq-row:hover{border-color:var(--acc)}
  #measureBox input{padding:2px 4px;font-size:10px}
  #measureBox .sel-row{background:#1e293b;border-color:var(--acc)}
</style>"""
t = t.replace("</style>", CSS, 1)
print("  applied: CSS")

HTML = """    <div id="placementList" class="muted">—</div>
    <div class="hdr" style="display:flex;justify-content:space-between;align-items:center">
      <span>Measure</span><button id="measureLoad" class="primary">Queue</button>
    </div>
    <div id="measureBox" class="muted">Click <b>Queue</b> to load pending rows.</div>"""
t = t.replace('    <div id="placementList" class="muted">—</div>', HTML, 1)
print("  applied: inspector block")

JS = r"""
/* ---------- measure queue ---------- */
let MQ = [];
let MQsel = null;

async function measureLoad() {
  try { MQ = await api('/products/pending-measurements'); }
  catch (e) { alert(`${e.code}: ${e.detail}`); return; }
  MQsel = null;
  measurePaint();
}

function measurePaint() {
  const box = $('measureBox');
  if (!MQ.length) {
    box.innerHTML = '<span class="ok">Everything is measured.</span>';
    return;
  }
  const items = S.brand ? MQ.filter(p => p.brand === S.brand) : MQ;
  const head = `<div class="muted" style="margin-bottom:4px">${items.length} pending${S.brand ? ` in ${esc(S.brand)}` : ''}</div>`;
  if (MQsel) { box.innerHTML = head + measureForm(); wireMeasure(); return; }
  box.innerHTML = head + items.slice(0, 60).map(p =>
    `<div class="row mq-row" data-id="${p.id}"><span class="nm" title="${esc(p.description)}"><b>${esc(p.brand)}</b>${esc(p.description)}</span></div>`).join('') +
    (items.length > 60 ? `<div class="muted">…${items.length - 60} more — filter by brand</div>` : '');
  box.querySelectorAll('.mq-row').forEach(el => el.onclick = () => {
    MQsel = MQ.find(x => x.id === Number(el.dataset.id));
    measurePaint();
  });
}

function measureForm() {
  const p = MQsel;
  const num = (k, v) => `<input class="mnum" id="m_${k}" type="number" min="1" value="${v ?? ''}">`;
  return `<div class="row"><span class="nm"><b>${esc(p.brand)}</b>${esc(p.description)}</span></div>
    <div class="row">${num('width_mm', p.width_mm)}<span class="muted">w</span>
      ${num('height_mm', p.height_mm)}<span class="muted">h</span></div>
    <div class="row">${num('depth_mm', p.depth_mm)}<span class="muted">d</span>
      ${num('weight_g', Math.round(p.weight_g))}<span class="muted">g</span></div>
    <div class="row"><button id="m_save" class="primary">Save — verify</button>
      <button id="m_back">back</button></div>`;
}

function wireMeasure() {
  $('m_back').onclick = () => { MQsel = null; measurePaint(); };
  $('m_save').onclick = async () => {
    const body = {};
    for (const k of ['width_mm', 'height_mm', 'depth_mm', 'weight_g']) {
      const v = Number($('m_' + k).value);
      if (v) body[k] = Math.round(v);
    }
    try {
      await api(`/products/${MQsel.id}/measurements`, json('PATCH', body));
      MQ = MQ.filter(x => x.id !== MQsel.id);
      MQsel = null;
      await loadCatalogue();
      await refresh();
      measurePaint();
    } catch (e) { alert(`${e.code}: ${e.detail}`); }
  };
}

$('measureLoad').onclick = measureLoad;
measureLoad();

/* --- end measure queue --- */
"""

ANCHOR = "boot().catch(e => alert(`${e.code}: ${e.detail}`));"
if ANCHOR not in t:
    print("  WARN: boot anchor not found — paste web/index.html script tail")
    raise SystemExit(1)
t = t.replace(ANCHOR, ANCHOR + "\n" + JS, 1)
print("  applied: JS module")

p.write_text(t)
print("86_measure_panel: OK — reload the editor (Ctrl+Shift+R)")
