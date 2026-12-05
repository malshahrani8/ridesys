import json
from flask import current_app
from .extensions import db
from .models import PushSubscription


def send_push(user_id, title, body, url):
    priv = current_app.config.get('PUSH_VAPID_PRIVATE_KEY')
    pub = current_app.config.get('PUSH_VAPID_PUBLIC_KEY')
    if not priv or not pub:
        return
    try:
        from pywebpush import webpush, WebPushException
    except ImportError:
        return
    payload = json.dumps({'title': title, 'body': body, 'url': url or '/'})
    for s in PushSubscription.query.filter_by(user_id=user_id).all():
        try:
            webpush(subscription_info={'endpoint': s.endpoint,
                                       'keys': {'p256dh': s.p256dh, 'auth': s.auth}},
                    data=payload, vapid_private_key=priv,
                    vapid_claims={'sub': current_app.config['PUSH_VAPID_EMAIL']},
                    ttl=120, timeout=5)
        except WebPushException as e:
            code = getattr(getattr(e, 'response', None), 'status_code', 0)
            if code in (404, 410):
                db.session.delete(s)
        except Exception:
            pass