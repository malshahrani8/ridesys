/* Service Worker — Web Push اختياري + فتح الشاشة المعنية */
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data.json(); } catch (err) { d = {title: 'مشاوير', body: ''}; }
  e.waitUntil(self.registration.showNotification(d.title || 'مشاوير', {
    body: d.body || '', icon: '/static/icon.png', badge: '/static/icon.png',
    data: {url: d.url || '/'}, tag: 'mshawer'
  }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || '/';
  e.waitUntil(clients.matchAll({type: 'window', includeUncontrolled: true}).then(cs => {
    for (const c of cs) { if ('focus' in c) { c.navigate(url); return c.focus(); } }
    return clients.openWindow(url);
  }));
});