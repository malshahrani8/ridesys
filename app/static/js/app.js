/* مشاوير v2 — أدوات مشتركة + ثيم + إشعارات + صوت */
window.t = k => (window.I18N && window.I18N[k]) || k;
window.esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
window.money = v => v == null ? '—' : Number(v).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' ' + (window.CURRENCY || 'ر.س');
window.CFG = window.APP_CONFIG || {};

window.api = async function (url, method = 'GET', data = null) {
  const o = {method, headers: {'X-CSRF-Token': window.CSRF}};
  if (data) { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(data); }
  const r = await fetch(url, o);
  const j = await r.json().catch(() => null);
  if (!r.ok || !j || j.ok === false) throw (j && j.msg) || 'error';
  return j;
};
window.toast = function (key, ok = true) {
  const w = document.getElementById('toasts'); if (!w) return;
  const d = document.createElement('div');
  d.className = 'toast' + (ok ? '' : ' err');
  d.textContent = window.I18N[key] ? t(key) : key;
  w.appendChild(d); setTimeout(() => d.remove(), 3500);
};
/* Polling: false=توقف، رقم=الفاصل التالي */
window.poll = function (fn, ms) {
  let stopped = false;
  async function tick() {
    if (stopped) return;
    let next = ms;
    if (document.visibilityState === 'visible') {
      try { const r = await fn(); if (r === false) { stopped = true; return; } if (typeof r === 'number') next = r; } catch (e) {}
    }
    setTimeout(tick, next);
  }
  tick();
};

/* ---------- الثيم ---------- */
const THEME_KEY = 'mshawer_theme';
function themeMode() { return localStorage.getItem(THEME_KEY) || localStorage.getItem('theme') || 'auto'; }
function applyTheme(mode) {
  const dark = mode === 'dark' || (mode === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  const b = document.getElementById('theme-btn');
  if (b) { b.textContent = mode === 'auto' ? '🖥' : (dark ? '🌙' : '☀️'); b.title = t('theme_' + mode); }
  document.dispatchEvent(new CustomEvent('themechange', {detail: {dark}}));
}
document.getElementById('theme-btn')?.addEventListener('click', () => {
  const order = ['auto', 'light', 'dark'];
  const next = order[(order.indexOf(themeMode()) + 1) % 3];
  localStorage.setItem(THEME_KEY, next); localStorage.setItem('theme', next);
  applyTheme(next);
});
matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => { if (themeMode() === 'auto') applyTheme('auto'); });
applyTheme(themeMode());

/* ---------- الصوت ---------- */
const SND = {on: localStorage.getItem('snd_on') !== '0', vol: parseFloat(localStorage.getItem('snd_vol') || '0.8'), ctx: null};
function audioCtx() {
  if (!SND.ctx) { try { SND.ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) {} }
  if (SND.ctx?.state === 'suspended') SND.ctx.resume().catch(() => {});
  return SND.ctx;
}
window.beep = function (kind = 'info') {
  if (!SND.on) return;
  const ctx = audioCtx(); if (!ctx) return;
  const seq = kind === 'new_ride' ? [[880, 0], [1175, .18], [880, .36]] : kind === 'accepted' ? [[660, 0], [990, .15]] : [[740, 0]];
  seq.forEach(([f, at]) => {
    const o = ctx.createOscillator(), gn = ctx.createGain();
    o.type = 'sine'; o.frequency.value = f;
    gn.gain.setValueAtTime(0.0001, ctx.currentTime + at);
    gn.gain.exponentialRampToValueAtTime(Math.max(SND.vol, .001) * .5, ctx.currentTime + at + .02);
    gn.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + at + .16);
    o.connect(gn).connect(ctx.destination);
    o.start(ctx.currentTime + at); o.stop(ctx.currentTime + at + .2);
  });
};
function soundBtn() {
  const b = document.getElementById('sound-btn');
  if (b) { b.textContent = SND.on ? '🔊' : '🔇'; b.title = t(SND.on ? 'sound_on' : 'sound_off'); }
  const v = document.getElementById('vol-range'); if (v) v.value = Math.round(SND.vol * 100);
}
document.getElementById('sound-btn')?.addEventListener('click', () => {
  SND.on = !SND.on; localStorage.setItem('snd_on', SND.on ? '1' : '0'); soundBtn(); if (SND.on) beep('info');
});
document.getElementById('vol-range')?.addEventListener('input', e => {
  SND.vol = e.target.value / 100; localStorage.setItem('snd_vol', String(SND.vol));
});
document.addEventListener('click', () => audioCtx(), {once: true});
soundBtn();

/* ---------- النطق والإدخال الصوتي ---------- */
window.speak = function (text) {
  if (!('speechSynthesis' in window)) { toast('voice_unsupported', false); return; }
  try {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = {ar: 'ar-SA', en: 'en-US', ur: 'ur-PK'}[CFG.lang || 'ar'];
    u.rate = .95; u.volume = Math.max(SND.vol, .3);
    speechSynthesis.speak(u);
  } catch (e) { toast('voice_unsupported', false); }
};
window.voiceInput = function (input) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { toast('voice_unsupported', false); return; }
  try {
    const rec = new SR();
    rec.lang = {ar: 'ar-SA', en: 'en-US', ur: 'ur-PK'}[CFG.lang || 'ar'];
    rec.interimResults = false; rec.maxAlternatives = 1;
    input.focus();
    rec.onresult = e => { input.value = e.results[0][0].transcript; input.dispatchEvent(new Event('input', {bubbles: true})); };
    rec.onerror = e => toast(e.error === 'not-allowed' ? 'voice_denied' : 'voice_unsupported', false);
    rec.start(); toast('voice_input');
  } catch (e) { toast('voice_unsupported', false); }
};
document.addEventListener('click', e => {
  const m = e.target.closest('.mic-btn');
  if (m) { const el = document.querySelector(m.dataset.mic); if (el) voiceInput(el); }
  const sp = e.target.closest('[data-speak]');
  if (sp) speak(sp.dataset.speak);
});

/* ---------- الإشعارات ---------- */
let lastNotifId = 0, notifReady = false;
function setBadge(n) {
  const b = document.getElementById('bell-badge');
  if (b) { b.textContent = n > 99 ? '99+' : n; b.classList.toggle('hidden', !n); }
}
function notifItem(n) {
  return `<a class="notif-item ${n.is_read ? '' : 'unread'}" href="${esc(n.url || '#')}" data-nid="${n.id}">
    <strong>${esc(n.title)}</strong><span class="muted">${esc(n.body)}</span>
    <span class="muted small">${esc(n.created_at || '')}</span></a>`;
}
async function loadBell() {
  const list = document.getElementById('bell-list'); if (!list) return;
  try {
    const r = await api('/api/notifications?limit=15');
    list.innerHTML = r.items.length ? r.items.slice().reverse().map(notifItem).join('') : `<p class="muted" style="padding:12px">${t('no_notifications')}</p>`;
    setBadge(r.unread);
  } catch (e) {}
}
async function pollNotifs() {
  if (!CFG.userId) return;
  const r = await api(`/api/notifications?after=${lastNotifId}&limit=20`);
  if (!notifReady) { notifReady = true; if (r.items.length) lastNotifId = r.items[r.items.length - 1].id; setBadge(r.unread); return; }
  for (const n of r.items) {
    lastNotifId = Math.max(lastNotifId, n.id);
    toast(n.title); beep(n.kind);
    if (document.visibilityState === 'hidden' && Notification?.permission === 'granted') {
      try { new Notification(n.title, {body: n.body, tag: 'mshawer-' + n.id}); } catch (e) {}
    }
  }
  setBadge(r.unread);
  if (!document.getElementById('bell-panel')?.classList.contains('hidden')) loadBell();
}
document.getElementById('bell-btn')?.addEventListener('click', () => {
  const p = document.getElementById('bell-panel');
  p.classList.toggle('hidden');
  if (!p.classList.contains('hidden')) loadBell();
});
document.getElementById('notif-readall')?.addEventListener('click', async () => {
  try { await api('/api/notifications/read', 'POST', {}); setBadge(0); loadBell(); } catch (e) {}
});
document.addEventListener('click', e => {
  const a = e.target.closest('.notif-item[data-nid]');
  if (a) api('/api/notifications/read', 'POST', {id: a.dataset.nid}).catch(() => {});
});
document.getElementById('notif-enable')?.addEventListener('click', async () => {
  if (!('Notification' in window)) { toast('voice_unsupported', false); return; }
  const perm = await Notification.requestPermission();
  if (perm !== 'granted') { toast('notifications_denied', false); return; }
  toast('notifications');
  if (CFG.vapidPublicKey && 'serviceWorker' in navigator && 'PushManager' in window) {
    try {
      const reg = await navigator.serviceWorker.register('/sw.js');
      const sub = await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: urlB64(CFG.vapidPublicKey)});
      await api('/api/push/subscribe', 'POST', sub.toJSON());
    } catch (e) { /* البقاء على إشعارات Polling */ }
  }
});
function urlB64(s) {
  const pad = '='.repeat((4 - s.length % 4) % 4);
  const b = (s + pad).replace(/-/g, '+').replace(/_/g, '/');
  const raw = atob(b); return Uint8Array.from([...raw].map(c => c.charCodeAt(0)));
}
if (CFG.userId) { poll(pollNotifs, 8000); }

/* ---------- عام ---------- */
document.addEventListener('click', e => {
  const b = e.target.closest('.fill-btn');
  if (b) { const el = document.querySelector(b.dataset.target); if (el) { el.value = b.dataset.value; el.focus(); el.dispatchEvent(new Event('input', {bubbles: true})); } }
});
document.addEventListener('submit', e => {
  const f = e.target.closest('form[data-confirm]');
  if (f && !confirm(t(f.dataset.confirm))) e.preventDefault();
});