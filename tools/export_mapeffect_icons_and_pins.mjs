/**
 * Executes MapEffect's cloned JS canvas engine (c-ARGU2GHS.js) in Node v24
 * using a Canvas2D-to-SVG recorder to export genuine vector SVGs for all
 * non-human Icon Dong icons and Tien ich pins into assets/mapeffect/icons/.
 */
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')), '..');
const SRC_JS = path.join(ROOT, 'assets', 'mapeffect', 'js_source', 'c-ARGU2GHS.js');
const OUT_ICON_DONG = path.join(ROOT, 'assets', 'mapeffect', 'icons', 'icon_dong');
const OUT_TIEN_ICH = path.join(ROOT, 'assets', 'mapeffect', 'icons', 'tien_ich');
fs.mkdirSync(OUT_ICON_DONG, { recursive: true });
fs.mkdirSync(OUT_TIEN_ICH, { recursive: true });

const HUMAN_BLOCKED = new Set([
  'vui_ve', 'cuoi_lon', 'nhay_mat', 'yeu_thich', 'ngac_nhien',
  'buon_ba', 'khoc', 'tuc_gian', 'lo_lang', 'suy_nghi',
  'tu_tin', 'buon_ngu', 'boi_roi', 'an_mung', 'dong_tinh',
]);

function escXml(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function fmt(n) {
  const v = Number(n);
  return Number.isFinite(v) ? Number(v.toFixed(3)) : 0;
}

class SVGGradient {
  constructor(kind, id, coords) {
    this.kind = kind;
    this.id = id;
    this.coords = coords;
    this.stops = [];
  }
  addColorStop(offset, color) {
    this.stops.push({ offset: fmt(offset), color: String(color) });
  }
  toDef() {
    const stopsXml = this.stops
      .map((s) => `<stop offset="${s.offset}" stop-color="${escXml(s.color)}"/>`)
      .join('');
    if (this.kind === 'linear') {
      const [x1, y1, x2, y2] = this.coords.map(fmt);
      return `<linearGradient id="${this.id}" gradientUnits="userSpaceOnUse" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}">${stopsXml}</linearGradient>`;
    }
    const [x0, y0, r0, x1, y1, r1] = this.coords.map(fmt);
    return `<radialGradient id="${this.id}" gradientUnits="userSpaceOnUse" cx="${x1}" cy="${y1}" r="${Math.max(0.01, r1)}" fx="${x0}" fy="${y0}">${stopsXml}</radialGradient>`;
  }
}

class SvgCanvas2DContext {
  constructor(width = 160, height = 160, uidState = { gid: 0 }) {
    this.width = width;
    this.height = height;
    this._uidState = uidState;
    this.defs = [];
    this.elements = [];
    this._path = [];
    this._cur = [0, 0];
    this._start = [0, 0];
    this._stateStack = [];
    this._state = this._defaultState();
  }
  _defaultState() {
    return {
      m: [1, 0, 0, 1, 0, 0],
      fillStyle: '#000000',
      strokeStyle: '#000000',
      lineWidth: 1,
      lineCap: 'butt',
      lineJoin: 'miter',
      miterLimit: 10,
      globalAlpha: 1,
      lineDash: [],
      lineDashOffset: 0,
      font: '12px sans-serif',
      textAlign: 'start',
      textBaseline: 'alphabetic',
      shadowColor: 'rgba(0,0,0,0)',
      shadowBlur: 0,
      shadowOffsetX: 0,
      shadowOffsetY: 0,
      clipId: null,
    };
  }
  save() {
    this._stateStack.push({
      ...this._state,
      m: [...this._state.m],
      lineDash: [...this._state.lineDash],
    });
  }
  restore() {
    if (this._stateStack.length) this._state = this._stateStack.pop();
  }
  _mulMatrix(a, b, c, d, e, f) {
    const [m0, m1, m2, m3, m4, m5] = this._state.m;
    this._state.m = [
      m0 * a + m2 * b,
      m1 * a + m3 * b,
      m0 * c + m2 * d,
      m1 * c + m3 * d,
      m0 * e + m2 * f + m4,
      m1 * e + m3 * f + m5,
    ];
  }
  setTransform(a, b, c, d, e, f) {
    if (typeof a === 'object' && a !== null) {
      this._state.m = [a.a ?? 1, a.b ?? 0, a.c ?? 0, a.d ?? 1, a.e ?? 0, a.f ?? 0];
    } else {
      this._state.m = [a, b, c, d, e, f];
    }
  }
  transform(a, b, c, d, e, f) { this._mulMatrix(a, b, c, d, e, f); }
  translate(x, y) { this._mulMatrix(1, 0, 0, 1, x, y); }
  scale(sx, sy = sx) { this._mulMatrix(sx, 0, 0, sy, 0, 0); }
  rotate(rad) {
    const co = Math.cos(rad);
    const si = Math.sin(rad);
    this._mulMatrix(co, si, -si, co, 0, 0);
  }
  get fillStyle() { return this._state.fillStyle; }
  set fillStyle(v) { this._state.fillStyle = v; }
  get strokeStyle() { return this._state.strokeStyle; }
  set strokeStyle(v) { this._state.strokeStyle = v; }
  get lineWidth() { return this._state.lineWidth; }
  set lineWidth(v) { this._state.lineWidth = Number(v) || 1; }
  get lineCap() { return this._state.lineCap; }
  set lineCap(v) { this._state.lineCap = v; }
  get lineJoin() { return this._state.lineJoin; }
  set lineJoin(v) { this._state.lineJoin = v; }
  get globalAlpha() { return this._state.globalAlpha; }
  set globalAlpha(v) { this._state.globalAlpha = Number(v); }
  get font() { return this._state.font; }
  set font(v) { this._state.font = String(v); }
  get textAlign() { return this._state.textAlign; }
  set textAlign(v) { this._state.textAlign = v; }
  get textBaseline() { return this._state.textBaseline; }
  set textBaseline(v) { this._state.textBaseline = v; }
  get shadowColor() { return this._state.shadowColor; }
  set shadowColor(v) { this._state.shadowColor = v; }
  get shadowBlur() { return this._state.shadowBlur; }
  set shadowBlur(v) { this._state.shadowBlur = Number(v) || 0; }
  get shadowOffsetX() { return this._state.shadowOffsetX; }
  set shadowOffsetX(v) { this._state.shadowOffsetX = Number(v) || 0; }
  get shadowOffsetY() { return this._state.shadowOffsetY; }
  set shadowOffsetY(v) { this._state.shadowOffsetY = Number(v) || 0; }
  setLineDash(arr) { this._state.lineDash = Array.isArray(arr) ? arr.map(fmt) : []; }
  getLineDash() { return [...this._state.lineDash]; }
  get lineDashOffset() { return this._state.lineDashOffset; }
  set lineDashOffset(v) { this._state.lineDashOffset = Number(v) || 0; }

  createLinearGradient(x1, y1, x2, y2) {
    const id = `lg_${++this._uidState.gid}`;
    const g = new SVGGradient('linear', id, [x1, y1, x2, y2]);
    g._owner = this;
    return g;
  }
  createRadialGradient(x0, y0, r0, x1, y1, r1) {
    const id = `rg_${++this._uidState.gid}`;
    const g = new SVGGradient('radial', id, [x0, y0, r0, x1, y1, r1]);
    g._owner = this;
    return g;
  }
  _resolvePaint(p) {
    if (p instanceof SVGGradient) {
      if (!p._added) {
        this.defs.push(p.toDef());
        p._added = true;
      }
      return `url(#${p.id})`;
    }
    return String(p || 'none');
  }
  clearRect() {
    this.defs = [];
    this.elements = [];
  }
  beginPath() { this._path = []; }
  moveTo(x, y) {
    this._path.push(`M${fmt(x)},${fmt(y)}`);
    this._cur = [x, y];
    this._start = [x, y];
  }
  lineTo(x, y) {
    if (!this._path.length) this.moveTo(x, y);
    else this._path.push(`L${fmt(x)},${fmt(y)}`);
    this._cur = [x, y];
  }
  closePath() {
    this._path.push('Z');
    this._cur = [...this._start];
  }
  bezierCurveTo(cp1x, cp1y, cp2x, cp2y, x, y) {
    this._path.push(`C${fmt(cp1x)},${fmt(cp1y)} ${fmt(cp2x)},${fmt(cp2y)} ${fmt(x)},${fmt(y)}`);
    this._cur = [x, y];
  }
  quadraticCurveTo(cpx, cpy, x, y) {
    this._path.push(`Q${fmt(cpx)},${fmt(cpy)} ${fmt(x)},${fmt(y)}`);
    this._cur = [x, y];
  }
  rect(x, y, w, h) {
    this.moveTo(x, y);
    this.lineTo(x + w, y);
    this.lineTo(x + w, y + h);
    this.lineTo(x, y + h);
    this.closePath();
  }
  roundRect(x, y, w, h, radii = 0) {
    let r = Array.isArray(radii) ? Number(radii[0] || 0) : Number(radii || 0);
    r = Math.max(0, Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2));
    if (r <= 0.01) { this.rect(x, y, w, h); return; }
    this.moveTo(x + r, y);
    this.lineTo(x + w - r, y);
    this.quadraticCurveTo(x + w, y, x + w, y + r);
    this.lineTo(x + w, y + h - r);
    this.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    this.lineTo(x + r, y + h);
    this.quadraticCurveTo(x, y + h, x, y + h - r);
    this.lineTo(x, y + r);
    this.quadraticCurveTo(x, y, x + r, y);
    this.closePath();
  }
  arc(cx, cy, r, startAngle, endAngle, ccw = false) {
    this.ellipse(cx, cy, r, r, 0, startAngle, endAngle, ccw);
  }
  arcTo(x1, y1, x2, y2, r) {
    const [x0, y0] = this._cur;
    const dx1 = x0 - x1, dy1 = y0 - y1;
    const dx2 = x2 - x1, dy2 = y2 - y1;
    const l1 = Math.hypot(dx1, dy1), l2 = Math.hypot(dx2, dy2);
    if (l1 < 1e-6 || l2 < 1e-6 || r <= 0) { this.lineTo(x1, y1); return; }
    const ux1 = dx1 / l1, uy1 = dy1 / l1, ux2 = dx2 / l2, uy2 = dy2 / l2;
    const cosA = Math.max(-1, Math.min(1, ux1 * ux2 + uy1 * uy2));
    const ang = Math.acos(cosA);
    if (ang < 1e-5 || Math.abs(ang - Math.PI) < 1e-5) { this.lineTo(x1, y1); return; }
    const t = r / Math.tan(ang / 2);
    const tx1 = x1 + ux1 * t, ty1 = y1 + uy1 * t;
    const tx2 = x1 + ux2 * t, ty2 = y1 + uy2 * t;
    this.lineTo(tx1, ty1);
    const cross = ux1 * uy2 - uy1 * ux2;
    const sweep = cross < 0 ? 1 : 0;
    this._path.push(`A${fmt(r)},${fmt(r)} 0 0 ${sweep} ${fmt(tx2)},${fmt(ty2)}`);
    this._cur = [tx2, ty2];
  }
  ellipse(cx, cy, rx, ry, rot = 0, a0 = 0, a1 = Math.PI * 2, ccw = false) {
    rx = Math.abs(rx); ry = Math.abs(ry);
    if (rx <= 0 || ry <= 0) return;
    let delta = a1 - a0;
    if (ccw) {
      while (delta > 0) delta -= Math.PI * 2;
      if (delta <= -Math.PI * 2 + 1e-4) delta = -Math.PI * 2;
    } else {
      while (delta < 0) delta += Math.PI * 2;
      if (delta >= Math.PI * 2 - 1e-4) delta = Math.PI * 2;
    }
    const steps = Math.max(8, Math.ceil(Math.abs(delta) / (Math.PI / 12)));
    const cr = Math.cos(rot), sr = Math.sin(rot);
    for (let i = 0; i <= steps; i++) {
      const a = a0 + delta * (i / steps);
      const lx = rx * Math.cos(a), ly = ry * Math.sin(a);
      const px = cx + lx * cr - ly * sr;
      const py = cy + lx * sr + ly * cr;
      if (i === 0) {
        if (!this._path.length) this.moveTo(px, py);
        else this.lineTo(px, py);
      } else {
        this._path.push(`L${fmt(px)},${fmt(py)}`);
      }
      this._cur = [px, py];
    }
  }
  _transformAttr() {
    const [a, b, c, d, e, f] = this._state.m.map(fmt);
    if (a === 1 && b === 0 && c === 0 && d === 1 && e === 0 && f === 0) return '';
    return ` transform="matrix(${a} ${b} ${c} ${d} ${e} ${f})"`;
  }
  _clipAttr() {
    return this._state.clipId ? ` clip-path="url(#${this._state.clipId})"` : '';
  }
  clip() {
    if (!this._path.length) return;
    const id = `cp_${++this._uidState.gid}`;
    this.defs.push(`<clipPath id="${id}"><path d="${this._path.join(' ')}"${this._transformAttr()}/></clipPath>`);
    this._state.clipId = id;
  }
  fill(rule = 'nonzero') {
    if (!this._path.length) return;
    const paint = this._resolvePaint(this._state.fillStyle);
    const op = this._state.globalAlpha < 1 ? ` fill-opacity="${fmt(this._state.globalAlpha)}"` : '';
    const fr = rule === 'evenodd' ? ' fill-rule="evenodd"' : '';
    this.elements.push(`<path d="${this._path.join(' ')}" fill="${paint}"${fr}${op}${this._clipAttr()}${this._transformAttr()}/>`);
  }
  stroke() {
    if (!this._path.length) return;
    const paint = this._resolvePaint(this._state.strokeStyle);
    const op = this._state.globalAlpha < 1 ? ` stroke-opacity="${fmt(this._state.globalAlpha)}"` : '';
    const dash = this._state.lineDash.length ? ` stroke-dasharray="${this._state.lineDash.join(' ')}"` : '';
    this.elements.push(`<path d="${this._path.join(' ')}" fill="none" stroke="${paint}" stroke-width="${fmt(this._state.lineWidth)}" stroke-linecap="${this._state.lineCap}" stroke-linejoin="${this._state.lineJoin}"${dash}${op}${this._clipAttr()}${this._transformAttr()}/>`);
  }
  fillRect(x, y, w, h) {
    this.save();
    this.beginPath();
    this.rect(x, y, w, h);
    this.fill();
    this.restore();
  }
  strokeRect(x, y, w, h) {
    this.save();
    this.beginPath();
    this.rect(x, y, w, h);
    this.stroke();
    this.restore();
  }
  measureText(text) {
    const m = /(\d+(?:\.\d+)?)px/.exec(this._state.font);
    const px = m ? parseFloat(m[1]) : 12;
    return { width: String(text || '').length * px * 0.58 };
  }
  fillText(text, x, y) {
    const txt = String(text ?? '');
    if (!txt) return;
    const paint = this._resolvePaint(this._state.fillStyle);
    const m = /(\d+(?:\.\d+)?)px/.exec(this._state.font);
    const fz = m ? parseFloat(m[1]) : 12;
    const weight = /bold|[6789]00/i.test(this._state.font) ? '700' : '500';
    const anchor = this._state.textAlign === 'center' ? 'middle' : this._state.textAlign === 'right' || this._state.textAlign === 'end' ? 'end' : 'start';
    const dy = this._state.textBaseline === 'middle' ? fz * 0.35 : this._state.textBaseline === 'top' || this._state.textBaseline === 'hanging' ? fz * 0.85 : 0;
    const op = this._state.globalAlpha < 1 ? ` fill-opacity="${fmt(this._state.globalAlpha)}"` : '';
    this.elements.push(`<text x="${fmt(x)}" y="${fmt(y + dy)}" font-family="Be Vietnam Pro, Arial, sans-serif" font-size="${fmt(fz)}" font-weight="${weight}" text-anchor="${anchor}" fill="${paint}"${op}${this._clipAttr()}${this._transformAttr()}>${escXml(txt)}</text>`);
  }
  drawImage(img, dx, dy, dw, dh) {
    if (!img || !img._ctx) return;
    const sub = img._ctx;
    for (const d of sub.defs) this.defs.push(d);
    const sx = dw && img.width ? dw / img.width : 1;
    const sy = dh && img.height ? dh / img.height : 1;
    const scaleStr = (sx !== 1 || sy !== 1) ? ` scale(${fmt(sx)} ${fmt(sy)})` : '';
    const op = this._state.globalAlpha < 1 ? ` opacity="${fmt(this._state.globalAlpha)}"` : '';
    this.elements.push(`<g${this._transformAttr()}${op}><g transform="translate(${fmt(dx)} ${fmt(dy)})${scaleStr}">${sub.elements.join('')}</g></g>`);
  }
  toSvg() {
    const defsBlock = this.defs.length ? `<defs>${this.defs.join('')}</defs>` : '';
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${this.width} ${this.height}">${defsBlock}${this.elements.join('')}</svg>\n`;
  }
}

const uidState = { gid: 0 };
const createCanvasShim = (w = 160, h = 160) => {
  const c = { width: w, height: h, _ctx: null };
  c.getContext = () => {
    if (!c._ctx) c._ctx = new SvgCanvas2DContext(c.width, c.height, uidState);
    return c._ctx;
  };
  return c;
};

let rawCode = fs.readFileSync(SRC_JS, 'utf8');
rawCode = rawCode.replace(
  /export\{wn as a,Ge as b,Vt as c,\$e as d,ht as e,Ut as f,ut as g,M1 as h,We as i,bn as j,Ft as k,Yt as l,io as m\};?\s*$/,
  'return { a:wn, b:Ge, c:Vt, d:$e, e:ht, f:Ut, g:ut, h:M1, i:We, j:bn, k:Ft, l:Yt, m:io };'
);

const sandbox = {
  window: {},
  globalThis: {},
  devicePixelRatio: 1,
  innerWidth: 1080,
  innerHeight: 1920,
  performance: { now: () => 2200 },
  ResizeObserver: class { observe() {} unobserve() {} disconnect() {} },
  IntersectionObserver: class { observe() {} unobserve() {} disconnect() {} },
  matchMedia: () => ({ matches: false, addListener() {}, removeListener() {} }),
  Math,
  Date,
  WeakMap,
  Map,
  Set,
  Promise,
  Object,
  Array,
  String,
  Number,
  Boolean,
  Error,
  console,
  document: {
    createElement: (tag) => {
      const c = createCanvasShim(240, 240);
      c.style = {};
      c.getBoundingClientRect = () => ({ width: 240, height: 240, top: 0, left: 0 });
      c.addEventListener = () => {};
      c.removeEventListener = () => {};
      return c;
    },
    hidden: false,
    addEventListener: () => {},
    removeEventListener: () => {},
  },
  Image: class { set src(_) {} },
  requestAnimationFrame: () => 0,
  cancelAnimationFrame: () => {},
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;

const factory = vm.runInNewContext(`(() => { ${rawCode} })`, sandbox);
const mod = factory();
const M1 = mod.h;
const iconCatalog = mod.d;
const io = mod.m;

let iconDongCount = 0;
let skippedHumanCount = 0;
for (const entry of iconCatalog) {
  const k = entry.ma;
  if (HUMAN_BLOCKED.has(k) || /Biểu cảm người/i.test(entry.nhom || '')) {
    skippedHumanCount++;
    continue;
  }
  const c = createCanvasShim(128, 128);
  const ctx = c.getContext();
  M1(ctx, k, 64, 64, 108, 2.8, { veNet: false, tinh: true });
  const svg = ctx.toSvg();
  if (ctx.elements.length > 0) {
    fs.writeFileSync(path.join(OUT_ICON_DONG, `${k}.svg`), svg, 'utf8');
    iconDongCount++;
  }
}

let tienIchCount = 0;
for (const item of io.list || []) {
  const key = String(item.key || '');
  if (!key || key.startsWith('id-') || key === 'bt-anh' || HUMAN_BLOCKED.has(key)) continue;
  const c = createCanvasShim(160, 160);
  const ctx = c.getContext();
  try {
    io.veXem(ctx, key, 80, 86, 118, 2.2, { glow: 1, rings: true });
    if (ctx.elements.length > 0) {
      const safeName = key.replace(/[^a-zA-Z0-9._-]+/g, '_');
      fs.writeFileSync(path.join(OUT_TIEN_ICH, `${safeName}.svg`), ctx.toSvg(), 'utf8');
      tienIchCount++;
    }
  } catch {
    // Ignore optional image-dependent pin variants cleanly
  }
}

console.log(JSON.stringify({
  icon_dong_exported_svg: iconDongCount,
  icon_dong_skipped_human: skippedHumanCount,
  tien_ich_exported_svg: tienIchCount,
}, null, 2));
