/* متابعة المشوار: حالة + عروض + خريطة حية + دفع (كاش/تحويل/دين) + نطق */
(function () {
  const root = document.getElementById('ride-root');
  if (!root) return;
  const id = root.dataset.id, owner = root.dataset.owner === '1';
  const steps = ['open', 'accepted', 'arrived', 'in_progress', 'completed'];
  const $ = i => document.getElementById(i);
  let map = null, lastState = null;
  const num = v => (v === '' || v == null) ? null : parseFloat(v);

  function bootMap() {
    map = MapKit.init('ride-map', {});
    if (!map) return;
    const p = {lat: num(root.dataset.plat), lng: num(root.dataset.plng)};
    const d = {lat: num(root.dataset.dlat), lng: num(root.dataset.dlng)};
    if (p.lat != null) map.setPoint('pickup', p.lat, p.lng, t('pickup'));
    if (d.lat != null) map.setPoint('dropoff', d.lat, d.lng, t('dropoff'));
    map.fit();
  }
  if (document.readyState === 'complete') bootMap();
  else window.addEventListener('load', bootMap);

  function renderPayment(p) {
    if (!p) return;
    $('pay-method').textContent = t('pay_' + p.method);
    const st = $('pay-status');
    st.textContent = t('pay_' + p.status);
    st.className = 'chip pay-' + p.status;
    $('pay-amount').textContent = money(p.amount);

    const tb = $('transfer-box');
    if (tb) {
      tb.classList.toggle('hidden', !(p.method === 'transfer' && p.status !== 'paid'));
      if (p.transfer) {
        $('tr-name').textContent = p.transfer.name || '';
        $('tr-account').textContent = p.transfer.account || '';
        $('tr-iban').textContent = p.transfer.iban || '';
      }
    }
    const db = $('debt-box');
    if (db) {
      db.classList.toggle('hidden', p.method !== 'debt');
      const dn = $('debt-note-view'); if (dn) dn.textContent = p.note || '—';
      const dv = $('debt-out-view');
      if (dv && p.debt && p.debt.outstanding != null) dv.textContent = money(p.debt.outstanding);
    }
    const pc = $('pay-change');
    if (pc) {
      pc.classList.toggle('hidden', !p.can_change);
      const sel = $('pay-select');
      if (sel) {
        sel.value = p.method;
        const opt = sel.querySelector('option[value="debt"]');
        if (opt) opt.disabled = !!(p.debt && p.debt.allowed === false && p.method !== 'debt');
      }
    }
    const note = $('pay-note');
    if (note) note.textContent = p.method === 'cash' ? t('cash_collect_note')
      : p.method === 'transfer' ? t('transfer_note') : t('pay_later_note');
  }

  function render(s) {
    lastState = s;
    const idx = steps.indexOf(s.status);
    document.querySelectorAll('#stepper .step').forEach(el => {
      const i = steps.indexOf(el.dataset.step);
      el.classList.toggle('done', idx > i);
      el.classList.toggle('active', i === idx);
    });
    const b = $('status-banner');
    b.textContent = t('st_' + s.status + '_desc');
    b.className = 'alert st-' + s.status;
    if (s.driver) {
      $('driver-card').classList.remove('hidden');
      $('driver-name').textContent = s.driver.name;
      const ph = $('driver-phone'); ph.textContent = s.driver.phone; ph.href = 'tel:' + s.driver.phone;
      $('driver-car').textContent = s.driver.car;
      $('driver-rating').textContent = s.driver.rating ? '★ ' + s.driver.rating : t('no_rating');
      if (map && s.driver.lat != null) map.setPoint('driver', s.driver.lat, s.driver.lng, t('driver_location') + ' · ' + (s.driver.loc_at || ''));
    }
    if (map) {
      if (s.pickup?.lat != null) map.setPoint('pickup', s.pickup.lat, s.pickup.lng, s.pickup.text);
      if (s.dropoff?.lat != null) map.setPoint('dropoff', s.dropoff.lat, s.dropoff.lng, s.dropoff.text);
    }
    if (s.final_price != null) { $('final-price-row').classList.remove('hidden'); $('final-price').textContent = money(s.final_price); }
    renderPayment(s.payment);
    const ow = $('offers-wrap');
    if (ow) {
      if (owner && s.status === 'open') {
        ow.classList.remove('hidden');
        $('bids-list').innerHTML = s.bids.length ? s.bids.map(bid => `
          <div class="ride-card">
            <div class="bid-head"><strong>${esc(bid.driver_name)}</strong>
              <span class="stars">${bid.rating ? '★ ' + bid.rating : t('no_rating')}</span></div>
            <div class="muted">${esc(bid.car)}</div>
            <div class="bid-foot">
              <span class="price-big">${money(bid.price)}</span>
              <span class="chip" title="${t('eta_min')}">⏱ ${esc(bid.eta)} ${t('minutes')}</span>
              <button class="btn btn-primary btn-sm" data-accept="${bid.id}">${t('accept_offer')}</button>
            </div></div>`).join('') : `<p class="muted">${t('no_offers')}</p>`;
      } else ow.classList.add('hidden');
    }
    const cf = $('cancel-form'); if (cf) cf.classList.toggle('hidden', !s.can_cancel);
    if (s.status === 'completed') {
      const rw = $('rate-wrap'), rm = $('rated-msg');
      if (s.rated) { if (rw) rw.classList.add('hidden'); if (rm) rm.classList.remove('hidden'); }
      else if (owner && rw) rw.classList.remove('hidden');
    }
    const final = s.status === 'completed' || s.status === 'cancelled';
    return final ? 15000 : 4000;
  }

  poll(async () => render(await api(`/api/ride/${id}/state`)), 4000);

  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-accept]');
    if (!b) return;
    b.disabled = true;
    try { await api(`/api/ride/${id}/accept/${b.dataset.accept}`, 'POST'); toast('offer_accepted'); setTimeout(() => location.reload(), 700); }
    catch (err) { toast(err, false); b.disabled = false; }
  });
  $('speak-btn')?.addEventListener('click', () => {
    const s = lastState || {};
    speak(`${t('pickup')}: ${root.querySelector('.route span')?.textContent || ''}. ${t('dropoff')}: ${root.querySelectorAll('.route span')[2]?.textContent || ''}. ${t('status')}: ${t('st_' + (s.status || 'open'))}. ${s.final_price != null ? t('final_price') + ': ' + money(s.final_price) : ''}`);
  });
})();