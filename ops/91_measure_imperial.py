# ruff: noqa
#!/usr/bin/env python3
"""Measure panel: imperial units (inches + oz/lb) with mm/g conversion
at the API boundary. The backend stays metric; the user sees English."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
p = ROOT / "web/index.html"
t = p.read_text()

if "toIn" in t:
    print("  skip (already applied): imperial measure panel")
    raise SystemExit(0)

# 1. swap the measure form for imperial inputs
OLD_FORM = """  const num = (k, v) => `<input class="mnum" id="m_${k}" type="number" min="1" value="${v ?? ''}">`;
  return `<div class="row"><span class="nm"><b>${esc(p.brand)}</b>${esc(p.description)}</span></div>
    <div class="row">${num('width_mm', p.width_mm)}<span class="muted">w</span>
      ${num('height_mm', p.height_mm)}<span class="muted">h</span></div>
    <div class="row">${num('depth_mm', p.depth_mm)}<span class="muted">d</span>
      ${num('weight_g', Math.round(p.weight_g))}<span class="muted">g</span></div>
    <div class="row"><button id="m_save" class="primary">Save — verify</button>
      <button id="m_back">back</button></div>`;"""
NEW_FORM = """  const toIn = mm => (mm / 25.4).toFixed(2);
  const toOz = g => g < 453.6 ? (g / 28.35).toFixed(1) : (g / 453.6).toFixed(2) + ' lb';
  const num = (k, v) => `<input class="mnum" id="m_${k}" type="number" step="0.1" min="0" value="${v}">`;
  return `<div class="row"><span class="nm"><b>${esc(p.brand)}</b>${esc(p.description)}</span></div>
    <div class="row">${num('w_in', toIn(p.width_mm))}<span class="muted">in w</span>
      ${num('h_in', toIn(p.height_mm))}<span class="muted">in h</span></div>
    <div class="row">${num('d_in', toIn(p.depth_mm))}<span class="muted">in d</span>
      ${num('wt_lb', +(p.weight_g / 453.59237).toFixed(2))}<span class="muted">lb</span></div>
    <div class="row"><button id="m_save" class="primary">Save — verify</button>
      <button id="m_back">back</button></div>`;"""
if OLD_FORM in t:
    t = t.replace(OLD_FORM, NEW_FORM, 1)
    print("  applied: imperial form")
else:
    print("  WARN: form anchor not found")

# 2. swap the save handler for imperial->metric conversion
OLD_SAVE = """    const body = {};
    for (const k of ['width_mm', 'height_mm', 'depth_mm', 'weight_g']) {
      const v = Number($('m_' + k).value);
      if (v) body[k] = Math.round(v);
    }"""
NEW_SAVE = """    const body = {};
    const wIn = Number($('m_w_in').value);
    const hIn = Number($('m_h_in').value);
    const dIn = Number($('m_d_in').value);
    const wtLb = Number($('m_wt_lb').value);
    if (wIn) body.width_mm = Math.round(wIn * 25.4);
    if (hIn) body.height_mm = Math.round(hIn * 25.4);
    if (dIn) body.depth_mm = Math.round(dIn * 25.4);
    if (wtLb) body.weight_g = Math.round(wtLb * 453.59237);"""
if OLD_SAVE in t:
    t = t.replace(OLD_SAVE, NEW_SAVE, 1)
    print("  applied: imperial save handler")
else:
    print("  WARN: save anchor not found")

# 3. the queue listing shows imperial too
OLD_LIST = """`<div class="row mq-row" data-id="${p.id}"><span class="nm" title="${esc(p.description)}"><b>${esc(p.brand)}</b>${esc(p.description)}</span></div>`"""
NEW_LIST = """`<div class="row mq-row" data-id="${p.id}"><span class="nm" title="${esc(p.description)}"><b>${esc(p.brand)}</b>${esc(p.description)} <span style="float:right;color:var(--dim)">${(p.width_mm/25.4).toFixed(1)}×${(p.height_mm/25.4).toFixed(1)}in · ${(p.weight_g/453.59237).toFixed(1)}lb</span></span></div>`"""
if OLD_LIST in t:
    t = t.replace(OLD_LIST, NEW_LIST, 1)
    print("  applied: imperial queue listing")
else:
    print("  WARN: queue-list anchor not found")

p.write_text(t)
print("91_measure_imperial: OK — reload the editor")
