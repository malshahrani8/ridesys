/* لوحة السائق v2: سعر/وصول سريعان + تحقق فوري + عمولة + موقع حي + نطق */
(function () {
  const root = document.getElementById('driver-root');
  if (!root) return;
  const $ = i => document.getElementById(i);
  const NEXT = {accepted: 'btn_arrived', arrived: 'btn_start', in_progress: 'btn_complete'};
  const BIDCLS = {pending: 'st-open', accepted: 'st-completed', rejected: 'st-cancelled'};
  const BIDTXT = {pending: 'offer_pending', accepted: 'offer_accepted_short', rejected: 'offer_rejected'};
  let limits = {min: 0, max: 0}, prefs = {quick_amounts: [10, 15, 20, 25, 30, 50], eta_options: [5, 10, 15, 20, 30, 45, 60], commission_pct: 10};
  let activeIds = [], geoWatch = null;

  const fmtClock = mins => new Date(Date.now() + mins * 60000)
    .toLocaleTimeString('ar-SA-u-nu-latn', {hour: '2-digit', minute: '2-digit'});

  function setAvail(on) {
    const b = $('avail-btn');
    b.classList.toggle('on', on); b.classList.toggle('off', !on);
    b.textContent = t(on ? 'available' : 'unavailable');
  }
  function chips(r) {
    let h = '';
    if (r.trip_type === 'scheduled' && r.scheduled_at) h += `<span class="chip st-accepted">🗓️ ${t('scheduled_for')} ${esc(r.scheduled_at)}</span>`;
    if (r.round_trip) h += `<span class="chip st-arrived">${t('round_trip')}${r.return_at ? ' · ' + esc(r.return_at) : ''}</span>`;
    if (r.distance_km) h += `<span class="chip">${r.distance_km} ${t('km')}</span>`;
    if (r.indicative != null) h += `<span class="chip st-in_progress">${t('indicative_price')}: ${money(r.indicative)}</span>`;
    if (r.payment_method) h += `<span class="chip">${t('pay_' + r.payment_method)}</span>`;
    return h;
  }
  function offerForm(r) {
    const mb = r.my_bid, price = mb ? mb.price : '', eta = mb ? mb.eta : '';
    const range = (limits.min > 0 || limits.max > 0) ? `<span class="muted">${t('offer_range_note')}: ${limits.min || '—'} – ${limits.max || '—'}</span>` : '';
    return `<form class="offer-form2" data-ride="${r.id}">
      <div class="qrow">${prefs.quick_amounts.map(v => `<button type="button" class="qchip p-chip ${price == v ? 'active' : ''}" data-v="${v}">${v}</button>`).join('')}</div>
      <div class="price-line">
        <input type="number" name="price" step="0.25" min="0.25" required placeholder="${t('your_price')} ر.س" value="${price}">
        <span class="net-prev"></span>${range}</div>
      <div class="qrow">${prefs.eta_options.map(v => `<button type="button" class="qchip e-chip ${eta == v ? 'active' : ''}" data-v="${v}">${v} ${t('minutes')}</button>`).join('')}</div>
      <div class="eta-line">
        <button type="button" class="eta-step e-minus">−</button>
        <input type="number" name="eta" min="1" max="180" required placeholder="${t('custom')}" value="${eta}">
        <button type="button" class="eta-step e-plus">+</button>
        <span class="arrive-at"></span></div>
      <div class="form-err hidden"></div>
      <button class="btn btn-primary btn-block">${t(mb && mb.status === 'pending' ? 'update_offer' : 'send_offer')}</button>
    </form>`;
  }
  function openCard(r) {
    const mb = r.my_bid;
    return `<div class="ride-card">
      <div class="route"><span>${esc(r.pickup)}</span><span class="arrow">→</span><span>${esc(r.dropoff)}</span></div>
      <div class="chips">${chips(r)}${mb ? `<span class="chip ${BIDCLS[mb.status]}">${t(BIDTXT[mb.status])}</span>` : ''}</div>
      ${offerForm(r)}</div>`;
  }
  function activeCard(r) {
    const txt = `${t('pickup')}: ${r.pickup}. ${t('dropoff')}: ${r.dropoff}. ${t('final_price')}: ${money(r.final_price)}`;
    return `<div class="ride-card">
      <div class="route"><span>${esc(r.pickup)}</span><span class="arrow">→</span><span>${esc(r.dropoff)}</span></div>
      <div class="chips"><span class="chip st-${r.status}">${t('st_' + r.status)}</span>${chips(r)}
        <span class="chip st-completed">💵 ${money(r.final_price)}</span>
        <span class="chip pay-${r.payment_status}">${t('pay_' + r.payment_status)}</span></div>
      <div class="muted">${t('passenger_lbl')}: ${esc(r.passenger_name)} · <a href="tel:${esc(r.passenger_phone)}" dir="ltr">${esc(r.passenger_phone)}</a></div>
      <div class="actions-row">
        <button class="btn btn-success adv-btn" data-ride="${r.id}">${t(NEXT[r.status])}</button>
        <button class="icon-btn" data-speak="${esc(txt)}" title="${t('read_ride')}">🔈</button>
        <a class="btn btn-ghost btn-sm" href="/p/ride/${r.id}">${t('view_track')}</a></div></div>`;
  }
  function offerItem(o) {
    return `<div class="ride-card">
      <div class="route"><span>${esc(o.pickup)}</span><span class="arrow">→</span><span>${esc(o.dropoff)}</span></div>
      <div class="chips"><span class="chip ${BIDCLS[o.bid_status]}">${t(BIDTXT[o.bid_status])}</span>
        <span class="chip st-${o.ride_status}">${t('st_' + o.ride_status)}</span>
        <span class="chip">💵 ${money(o.price)}</span>
        ${o.scheduled_at ? `<span class="chip">🗓️ ${esc(o.scheduled_at)}</span>` : ''}</div></div>`;
  }
  const list = (el, arr, fn, empty) => { $(el).innerHTML = arr.length ? arr.map(fn).join('') : `<p class="muted">${t(empty)}</p>`; };

  function validate(form) {
    const p = parseFloat(form.elements.price.value), e = parseInt(form.elements.eta.value, 10);
    const err = form.querySelector('.form-err'), btn = form.querySelector('button.btn-primary');
    const net = form.querySelector('.net-prev'), arr = form.querySelector('.arrive-at');
    let msg = '';
    if (p > 0) net.textContent = `${t('net_preview')}: ${money(p * (1 - prefs.commission_pct / 100))}`; else net.textContent = '';
    arr.textContent = (e >= 1 && e <= 180) ? `${t('arrive_at')} ${fmtClock(e)}` : '';
    if (!p || p <= 0 || (limits.min > 0 && p < limits.min) || (limits.max > 0 && p > limits.max)) msg = t('invalid_price');
    else if (!e || e < 1 || e > 180) msg = t('invalid_input');
    err.textContent = msg; err.classList.toggle('hidden', !msg);
    btn.disabled = !!msg;
    form.querySelectorAll('.p-chip').forEach(c => c.classList.toggle('active', parseFloat(c.dataset.v) === p));
    form.querySelectorAll('.e-chip').forEach(c => c.classList.toggle('active', parseInt(c.dataset.v, 10) === e));
  }
  function validateAll() { document.querySelectorAll('.offer-form2').forEach(validate); }

  async function load() {
    const f = await api('/api/driver/feed');
    setAvail(f.available); limits = f.limits; prefs = f.prefs;
    activeIds = f.active.map(r => r.id);
    list('active-list', f.active, activeCard, 'no_active');
    list('now-list', f.now_rides, openCard, 'no_open_now');
    list('sched-list', f.scheduled_rides, openCard, 'no_scheduled');
    list('offers-list', f.my_bids, offerItem, 'no_offers_sent');
    $('earn-completed').textContent = f.earnings.count;
    $('earn-gross').textContent = money(f.earnings.gross);
    $('earn-comm').textContent = money(f.earnings.commission);
    $('earn-net').textContent = money(f.earnings.net);
    validateAll();
  }

  $('avail-btn').addEventListener('click', async () => {
    try { const r = await api('/api/availability', 'POST'); setAvail(r.available); load(); } catch (e) { toast(e, false); }
  });

  /* تفاعلات نموذج العرض */
  document.addEventListener('click', e => {
    const pc = e.target.closest('.p-chip');
    if (pc) { const f = pc.closest('form'); f.elements.price.value = pc.dataset.v; validate(f); return; }
    const ec = e.target.closest('.e-chip');
    if (ec) { const f = ec.closest('form'); f.elements.eta.value = ec.dataset.v; validate(f); return; }
    const st = e.target.closest('.eta-step');
    if (st) {
      const f = st.closest('form'), inp = f.elements.eta;
      inp.value = Math.min(180, Math.max(1, (parseInt(inp.value, 10) || 0) + (st.classList.contains('e-plus') ? 5 : -5)));
      validate(f); return;
    }
    const adv = e.target.closest('.adv-btn');
    if (adv) {
      adv.disabled = true;
      api(`/api/ride/${adv.dataset.ride}/advance`, 'POST')
        .then(() => { toast('ride_updated'); beep('accepted'); load(); })
        .catch(err => { toast(err, false); adv.disabled = false; });
    }
  });
  document.addEventListener('input', e => { const f = e.target.closest('.offer-form2'); if (f) validate(f); });
  document.addEventListener('submit', async e => {
    const f = e.target.closest('.offer-form2');
    if (!f) return;
    e.preventDefault(); validate(f);
    if (!f.querySelector('.form-err').classList.contains('hidden')) return;
    const btn = f.querySelector('button.btn-primary'); btn.disabled = true;
    try {
      const r = await api(`/api/ride/${f.dataset.ride}/bid`, 'POST', {price: f.elements.price.value, eta: f.elements.eta.value});
      toast(r.updated ? 'offer_updated' : 'offer_sent'); beep('info'); load();
    } catch (err) { toast(err, false); btn.disabled = false; }
  });

  /* مشاركة الموقع الحي أثناء المشاوير النشطة */
  function geoBtn(on) {
    const b = $('geo-share-btn');
    b.className = 'btn btn-block mt ' + (on ? 'btn-success' : 'btn-ghost');
    b.textContent = '📡 ' + t(on ? 'geo_on' : 'geo_off');
  }
  function stopGeo() { if (geoWatch != null) { navigator.geolocation.clearWatch(geoWatch); geoWatch = null; } localStorage.setItem('geo_share', '0'); geoBtn(false); }
  function startGeo() {
    if (!navigator.geolocation) { toast('geo_denied', false); return; }
    geoWatch = navigator.geolocation.watchPosition(p => {
      activeIds.forEach(rid => api(`/api/ride/${rid}/location`, 'POST',
        {lat: p.coords.latitude, lng: p.coords.longitude}).catch(() => {}));
    }, () => { toast('geo_denied', false); stopGeo(); },
    {enableHighAccuracy: true, maximumAge: 15000, timeout: 20000});
    localStorage.setItem('geo_share', '1'); geoBtn(true);
  }
  $('geo-share-btn').addEventListener('click', () => geoWatch != null ? stopGeo() : startGeo());
  if (localStorage.getItem('geo_share') === '1') startGeo();

  poll(load, 6000);
})();