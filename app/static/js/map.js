/* غلاف Leaflet آمن: يعمل بدون اتصال بالخريطة دون كسر النظام */
window.MapKit = (function () {
  const DEF = () => (window.CFG && CFG.map) || {lat: 20.0007, lng: 42.6052, zoom: 13};
  function init(elId, opts = {}) {
    const el = document.getElementById(elId);
    if (!el) return null;
    if (typeof L === 'undefined') {
      el.innerHTML = `<div class="map-fallback">${t('map_unavailable')}</div>`;
      return null;
    }
    try {
      const c = opts.center || DEF();
      const map = L.map(el, {zoomControl: true}).setView([c.lat, c.lng], opts.zoom || c.zoom || DEF().zoom);
      const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19, attribution: '&copy; OpenStreetMap'
      }).addTo(map);
      let warned = false;
      tiles.on('tileerror', () => {
        if (!warned) { warned = true; toast('map_unavailable', false); }
      });
      const markers = {}, line = {v: null};
      const icons = {
        pickup: '🟢', dropoff: '🔴', driver: '🚕'
      };
      function icon(k) { return L.divIcon({className: 'map-emoji', html: icons[k] || '📍', iconSize: [26, 26], iconAnchor: [13, 13]}); }
      const h = {
        map,
        setPoint(k, lat, lng, label) {
          if (lat == null || lng == null) return;
          if (!markers[k]) markers[k] = L.marker([lat, lng], {icon: icon(k)}).addTo(map);
          else markers[k].setLatLng([lat, lng]);
          if (label) markers[k].bindPopup(esc(label));
          h.redraw();
        },
        clearPoint(k) { if (markers[k]) { map.removeLayer(markers[k]); delete markers[k]; h.redraw(); } },
        redraw() {
          if (markers.pickup && markers.dropoff) {
            const pts = [markers.pickup.getLatLng(), markers.dropoff.getLatLng()];
            if (line.v) line.v.setLatLngs(pts);
            else line.v = L.polyline(pts, {color: '#0d9488', weight: 4, dashArray: '8 8'}).addTo(map);
          }
        },
        fit() {
          const pts = Object.values(markers).map(m => m.getLatLng());
          if (pts.length) map.fitBounds(L.latLngBounds(pts).pad(.25));
          else map.setView([DEF().lat, DEF().lng], DEF().zoom);
        },
        onClick(fn) { map.on('click', e => fn(e.latlng.lat, e.latlng.lng)); },
        invalidate() { setTimeout(() => map.invalidateSize(), 150); }
      };
      h.invalidate();
      return h;
    } catch (e) {
      el.innerHTML = `<div class="map-fallback">${t('map_unavailable')}</div>`;
      return null;
    }
  }
  function distance(a, b) {
    if (!a || !b || a.lat == null || b.lat == null) return null;
    const R = 6371, rad = x => x * Math.PI / 180;
    const dLat = rad(b.lat - a.lat), dLng = rad(b.lng - a.lng);
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
    return Math.round(R * 2 * Math.asin(Math.sqrt(h)) * 1.35 * 10) / 10;
  }
  function nearestArea(areas, lat, lng) {
    let best = null, bd = 1e9;
    for (const a of areas || []) {
      const d = (a.lat - lat) ** 2 + (a.lng - lng) ** 2;
      if (d < bd) { bd = d; best = a; }
    }
    return bd < 0.0004 ? best : null; // ضمن ~2كم تقريباً
  }
  function locate(cb) {
    if (!navigator.geolocation) { toast('geo_denied', false); return; }
    navigator.geolocation.getCurrentPosition(
      p => cb(p.coords.latitude, p.coords.longitude),
      () => toast('geo_denied', false),
      {enableHighAccuracy: true, timeout: 10000, maximumAge: 30000});
  }
  return {init, distance, nearestArea, locate};
})();