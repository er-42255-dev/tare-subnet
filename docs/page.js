'use strict';
/* Fetches 25 finished blocks, runs the codecs in a worker, and applies the same rule as tare/royalty.py. */
const $ = id => document.getElementById(id);
const nf = n => Math.round(n).toLocaleString('en-US');
const pc = x => (100 * x).toFixed(1) + '%';
const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0));
const EVENTS = '0x26aa394eea5630e07c48ae0c9558cef780d41e5e16056765bc8461851072c9d7';
const NOW = '0xf0c365c3cf59d671eb72da0e7a4113c49f1f0515f462cdcf84e0f1d6045dfcbb';
const NODES = ['wss://archive.chain.opentensor.ai:443', 'wss://entrypoint-finney.opentensor.ai:443'];
const SPAN = 25, STEP = 0.005, FULL = 0.25;

/* ---- data ---- */
function rpc(url) {
  return new Promise((ok, no) => {
    const ws = new WebSocket(url), wait = new Map(); let id = 0;
    const t = setTimeout(() => { ws.close(); no(new Error('node is slow')); }, 25000);
    ws.onerror = () => { clearTimeout(t); no(new Error('no connection')); };
    ws.onclose = () => { for (const w of wait.values()) w[1](new Error('connection closed')); };
    ws.onmessage = e => { const r = JSON.parse(e.data), w = wait.get(r.id); if (!w) return; wait.delete(r.id); r.error ? w[1](new Error(r.error.message)) : w[0](r.result); };
    ws.onopen = () => ok({ call: (method, params) => new Promise((a, b) => { wait.set(++id, [a, b]); ws.send(JSON.stringify({ jsonrpc: '2.0', id, method, params })); }), close: () => { clearTimeout(t); ws.close(); } });
  });
}
const hex = s => { const a = new Uint8Array((s.length - 2) / 2); for (let i = 0; i < a.length; i++) a[i] = parseInt(s.substr(2 + 2 * i, 2), 16); return a; };
async function newest() {
  let last;
  for (const url of NODES) {
    try {
      const c = await rpc(url), head = await c.call('chain_getFinalizedHead', []);
      const end = parseInt((await c.call('chain_getHeader', [head])).number, 16), first = end - SPAN + 1;
      const hashes = await Promise.all([...Array(SPAN).keys()].map(i => c.call('chain_getBlockHash', [first + i])));
      const parts = (await Promise.all(hashes.map(h => c.call('state_getStorage', [EVENTS, h])))).map(hex);
      const t = hex(await c.call('state_getStorage', [NOW, head])); c.close();
      const when = Number(new DataView(t.buffer).getBigUint64(0, true));
      const seg = new Uint8Array(parts.reduce((a, p) => a + p.length, 0)); let o = 0; for (const p of parts) { seg.set(p, o); o += p.length; }
      return { seg, first, end, when, live: true };
    } catch (e) { last = e; }
  }
  throw last;
}

/* ---- the sandbox ---- */
const WORKER = `onmessage = async e => { const { module, name, data, same } = e.data; const t = performance.now();
  try {
    const m = await WebAssembly.compile(module);
    if (WebAssembly.Module.imports(m).length) throw new Error('a codec may not import anything');
    const have = new Set(WebAssembly.Module.exports(m).map(x => x.name));
    for (const n of ['memory','src','dst','pack','unpack']) if (!have.has(n)) throw new Error('missing export: ' + n);
    const x = (await WebAssembly.instantiate(m, {})).exports;
    const run = (fn, d) => { new Uint8Array(x.memory.buffer).set(d, x.src() >>> 0); const n = x[fn](d.length) >>> 0; const at = x.dst() >>> 0; return new Uint8Array(x.memory.buffer).slice(at, at + n); };
    let out = run(name, data), size = out.length;
    if (same) out = run('unpack', out);
    postMessage({ out, size, ms: performance.now() - t });
  } catch (err) { postMessage({ error: String(err.message || err) }); } };`;
const workerUrl = URL.createObjectURL(new Blob([WORKER], { type: 'text/javascript' }));
/* Every call gets its own worker and its own instance: nothing can be carried from pack to unpack. */
function call(module, name, data, same = false) {
  return new Promise((ok, no) => {
    const w = new Worker(workerUrl), t = setTimeout(() => { w.terminate(); no(new Error('out of time')); }, 120000);
    w.onmessage = e => { clearTimeout(t); w.terminate(); e.data.error ? no(new Error(e.data.error)) : ok(e.data); };
    w.onerror = e => { clearTimeout(t); w.terminate(); no(new Error(e.message)); };
    w.postMessage({ module, name, data, same });
  });
}
const equal = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);

/* ---- the first screen ---- */
const FILED = [
  { key: 'zero', name: 'LZMA, strongest setting', filed: 'zero' },
  { key: 'drift', name: 'Drift', filed: 'first', note: 'stores how much each payment changed' },
  { key: 'season', name: 'Season', filed: 'second', note: 'Drift, plus 50 old blocks learned by heart' }];
const wasm = Object.fromEntries(Object.entries(DATA.wasm).map(([k, v]) => [k, bytes(v)]));
let now = null, run = 0, saved = [DATA.day.drift, DATA.day.season];

function rows(state) {
  $('rows').innerHTML = FILED.map((f, i) => {
    const s = state[i] || {};
    const best = Math.min(...state.slice(0, i).map(x => x && x.size || Infinity));
    const cut = i && s.size && isFinite(best) ? (best - s.size) / best : null;
    return `<tr><td>${f.filed}</td><td>${f.name}${f.note ? `<br><span class="mute">${f.note}</span>` : ''}</td><td class="n">${s.size ? nf(s.size) : s.t0 ? `<span class="mute">working, ${((performance.now() - s.t0) / 1000).toFixed(0)} s</span>` : ''}</td><td class="n">${cut === null ? '' : pc(cut)}</td><td>${s.back === true ? '<span class="good">identical</span>' : s.back === false ? '<span class="bad">different</span>' : s.size ? '<span class="mute">checking</span>' : ''}</td></tr>`;
  }).join('');
}
function beam(state) {
  const z = state[0] && state[0].size; if (!z) return;
  let best = z;
  [1, 2].forEach(i => {
    const el = $('c' + (i - 1)), s = state[i] && state[i].size, cut = s && s < best ? best - s : 0;
    el.style.width = cut ? `calc(${100 * cut / z}% - 5px)` : '0'; el.classList.toggle('on', !!cut);
    const room = $('beam').clientWidth * cut / z > 62;   // a thin slice stays without a label; the table has the number
    el.children[0].textContent = cut && room ? '\u2212' + nf(cut) : ''; el.children[1].textContent = cut && room ? FILED[i].name : '';
    if (cut) best = s;
  });
  $('left').textContent = nf(best);
  $('leftnote').textContent = best < z ? `bytes left, ${pc(1 - best / z)} less than LZMA` : 'bytes under LZMA';
}
async function weigh(d) {
  const me = ++run, state = [];
  now = d; $('again').disabled = true; $('state').textContent = '';
  const age = () => { const s = Math.max(0, (Date.now() - d.when) / 1000); return s < 90 ? `${s.toFixed(0)} seconds` : s < 5400 ? `${(s / 60).toFixed(0)} minutes` : `${(s / 86400).toFixed(0)} days`; };
  $('what').innerHTML = d.live
    ? `On the scale: what happened in blocks ${nf(d.first)} to ${nf(d.end)} of the Bittensor network, <b>${nf(d.seg.length)} bytes</b>. The last of them is ${age()} old.`
    : `The public node did not answer, so this is a stored sample: blocks ${nf(d.first)} to ${nf(d.end)}, <b>${nf(d.seg.length)} bytes</b>.`;
  const draw = () => { if (me === run) { rows(state); beam(state); } };
  const tick = setInterval(draw, 1000);
  await Promise.all(FILED.map(async (f, i) => {
    state[i] = { t0: performance.now() }; draw();
    const p = await call(wasm[f.key], 'pack', d.seg); state[i].size = p.size; draw();
    const u = await call(wasm[f.key], 'unpack', p.out); state[i].back = equal(u.out, d.seg); draw();
  })).catch(e => { $('state').textContent = 'Stopped: ' + e.message; });
  clearInterval(tick); if (me !== run) return;
  draw(); now.state = state; $('again').disabled = false;
  const z = state[0].size; saved = [Math.max(0, z - state[1].size) / z, Math.max(0, Math.min(z, state[1].size) - state[2].size) / z]; pot();
}
async function live() {
  $('again').disabled = true; $('state').textContent = 'Fetching 25 blocks';
  let d; try { d = await newest(); } catch (e) { d = { seg: bytes(SAMPLE.data), first: SAMPLE.first, end: SAMPLE.end, when: SAMPLE.when, live: false }; }
  return weigh(d);
}
addEventListener('resize', () => { if (now && now.state) beam(now.state); });
$('again').onclick = live;
$('own').onclick = () => $('file').click();
$('file').onchange = async e => {
  const f = e.target.files[0]; if (!f || !now || !now.state) return; e.target.value = '';
  $('state').textContent = `Weighing ${f.name}`;
  try {
    const m = new Uint8Array(await f.arrayBuffer()); if (m.length > 524288) throw new Error('larger than 512 KB');
    const p = await call(m, 'pack', now.seg), u = await call(m, 'unpack', p.out);
    if (!equal(u.out, now.seg)) throw new Error('the data came back different');
    const best = Math.min(...now.state.map(s => s.size)), cut = (best - p.size) / best;
    $('state').textContent = `${f.name}: ${nf(p.size)} bytes. ` + (cut >= STEP ? `New saving ${pc(cut)}, worth a royalty on this segment.` : 'Not below what is already filed.');
  } catch (err) { $('state').textContent = `${f.name}: ${err.message}`; }
};

/* ---- the term ---- */
function pot() {
  const d = +$('day').value, on = [d <= 90, d >= 30 && d <= 120], w = saved.map((s, i) => on[i] ? s : 0), all = Math.max(FULL, w[0] + w[1]);
  $('dayname').textContent = 'Day ' + d;
  w.forEach((x, i) => { const el = $('p' + i); el.style.width = 100 * x / all + '%'; el.classList.toggle('on', x > 0); el.textContent = x / all > .1 ? ['Drift', 'Season'][i] : ''; });
  const burn = 1 - (w[0] + w[1]) / all, says = [`Drift ${pc(w[0] / all)}`, `Season ${pc(w[1] / all)}`].filter((_, i) => on[i]);
  $('pottext').textContent = (says.length ? `Share of today's pay: ${says.join(', ')}. ` : 'Both codecs are free for everyone. ') + `Burned: ${pc(burn)}.` + (d > 90 && on[1] ? ' Drift is free now, and Season still does not get credit for what Drift found.' : '');
}
$('day').oninput = pot;

/* ---- the cheats ---- */
$('cheats').onclick = async e => {
  const c = e.target.dataset.c; if (!c || !now || !now.state) return;
  const v = $('verdict'), say = (t, x) => { v.className = 'bad'; v.innerHTML = `<b>${t}</b>${x}`; };
  [...$('cheats').children].forEach(b => b.disabled = true); v.className = ''; v.innerHTML = '<span class="mute">Weighing</span>';
  try {
    if (c === 'copy') { const p = await call(wasm.season, 'pack', now.seg); say('Pays nothing.', `The copy packs to ${nf(p.size)} bytes. Season reached ${nf(now.state[2].size)} and was filed earlier, so the new saving is 0. Season's own pay does not change either.`); }
    if (c === 'liar') { const p = await call(wasm.liar, 'pack', now.seg), u = await call(wasm.liar, 'unpack', p.out); say('Void for the day.', `It said ${nf(p.size)} bytes. Unpacked, ${equal(u.out, now.seg) ? 'it matched' : 'the data came back different'}. One wrong byte in any segment and the filing earns nothing that day.`); }
    if (c === 'smuggler') { const n = await call(wasm.smuggler, 'pack', now.seg, true); let r = 'came back empty'; try { const u = await call(wasm.smuggler, 'unpack', new Uint8Array(4)); if (u.size) r = 'came back different'; } catch (x) { r = 'failed'; } say('Void for the day.', `A validator that packs and unpacks in one instance reads ${n.size} bytes and gets ${equal(n.out, now.seg) ? 'a perfect copy' : 'nonsense'}. Tare unpacks in a new instance. There the data ${r}.`); }
  } catch (x) { say('Refused.', x.message); }
  [...$('cheats').children].forEach(b => b.disabled = false);
};

/* ---- the private chain ---- */
(function chain() {
  const L = DATA.localnet; if (!L) return;
  $('lnintro').textContent = L.intro;
  $('ln').innerHTML = `<thead><tr><th>Author</th><th>What was filed</th><th class="n">First weighing</th><th class="n">Second weighing</th></tr></thead><tbody>${L.rows.map(r => `<tr>${r.map((x, i) => `<td${i > 1 ? ' class="n"' : ''}>${x}</td>`).join('')}</tr>`).join('')}</tbody>`;
})();
pot(); rows([]); live();
