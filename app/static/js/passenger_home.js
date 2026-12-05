/* صفحة الراكب: خريطة + أحياء + مسافة تلقائية + جدولة + تقدير سعر + طرق الدفع */
(function () {
  const f = document.getElementById('ride-form');
  if (!f) return;
  const $ = i => document.getElementById(i);
  let areas = [], map = null, mode = 'pickup';
  const pts = {pickup: {lat: null, lng: null}, dropoff: {lat: null, lng: null}};

  function syncInputs() {
    for (const k of ['pickup', 'dropoff']) {
      $(k + '_lat').value = pts[k].lat ?? '';
      $(k + '_lng').value = pts[k].lng ?? '';
    }
    const d = MapKit.distance(pts.pickup, pts.dropoff);
    if (d && d > 0.2) { $('distance').value = d; $('dist-auto').classList.remove('hidden'); }
    estimate();
  }
  function setPoint(k, lat, lng, name) {
    pts[k] = {lat, lng};
    const label = name || (MapKit.nearestArea(areas, lat, lng)?.name) || `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
    $(k).value = label;
    if (map) { map.setPoint(k, lat, lng, label); map.fit(); }
    syncInputs();
  }
  function estimate() {
    const d = parseFloat($('distance').value);
    const est = $('estimate');
    if (d > 0) {
      const p = parseFloat(f.dataset.base) + parseFloat(f.dataset.perkm) * d;
      $('estimate-val').textContent = money(p);
      est.classList.remove('hidden');
    } else est.classList.add('hidden');
  }
  function setMode(m) {
    mode = m;
    $('mode-pickup').className = 'btn btn-sm ' + (m === 'pickup' ? 'btn-primary' : 'btn-ghost');
    $('mode-dropoff').className = 'btn btn-sm ' + (m === 'dropoff' ? 'btn-primary' : 'btn-ghost');
  }
  $('mode-pickup').addEventListener('click', () => setMode('pickup'));
  $('mode-dropoff').addEventListener('click', () => setMode('dropoff'));
  $('geo-btn').addEventListener('click', () => MapKit.locate((lat, lng) => { setPoint(mode, lat, lng); toast('map_pick_done'); }));
  $('distance').addEventListener('input', () => { $('dist-auto').classList.add('hidden'); estimate(); });

  async function boot() {
    try { const r = await api('/api/areas'); areas = r.items; } catch (e) { areas = []; }
    $('area-chips').innerHTML = areas.length ? areas.map(a =>
      `<button type="button" class="qchip area-chip" data-id="${a.id}">${esc(a.name)}</button>`).join('')
      : `<span class="muted">${t('none')}</span>`;
    map = MapKit.init('home-map', {});
    if (map) map.onClick((lat, lng) => { setPoint(mode, lat, lng); setMode(mode === 'pickup' ? 'dropoff' : 'pickup'); toast('map_pick_done'); });
  }
  document.addEventListener('click', e => {
    const c = e.target.closest('.area-chip');
    if (!c) return;
    const a = areas.find(x => x.id == c.dataset.id);
    if (a) { setPoint(mode, a.lat, a.lng, a.name); setMode(mode === 'pickup' ? 'dropoff' : 'pickup'); }
  });
  if (document.readyState === 'complete') boot();
  else window.addEventListener('load', boot);

  /* الجدولة */
  const schedWrap = $('sched-wrap'), sched = $('scheduled_at'), rt = $('round_trip'),
        retWrap = $('return-wrap'), ret = $('return_at');
  const localMin = d => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  sched.min = localMin(new Date());
  f.querySelectorAll('input[name=trip_type]').forEach(r => r.addEventListener('change', () => {
    const on = f.trip_type.value === 'scheduled';
    schedWrap.classList.toggle('hidden', !on); sched.required = on;
  }));
  rt.addEventListener('change', () => {
    retWrap.classList.toggle('hidden', !rt.checked); ret.required = rt.checked;
    if (sched.value) ret.min = sched.value;
  });
  sched.addEventListener('change', () => { if (sched.value) ret.min = sched.value; });

  /* إظهار حقل ملاحظة الدين عند اختياره */
  const debtWrap = $('debt-note-wrap');
  function syncPay() {
    if (!debtWrap) return;
    const m = f.payment_method ? f.payment_method.value : 'cash';
    debtWrap.classList.toggle('hidden', m !== 'debt');
  }
  f.querySelectorAll('input[name=payment_method]').forEach(r => r.addEventListener('change', syncPay));
  syncPay();
})();