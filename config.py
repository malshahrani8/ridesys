import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-change-me')
    INSTANCE_DIR = os.path.join(BASE_DIR, 'instance')
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL', 'sqlite:///' + os.path.join(INSTANCE_DIR, 'app.db'))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}
    TIMEZONE = os.environ.get('APP_TZ', 'Asia/Riyadh')
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    # الخرائط — بيشة
    MAP_LAT = float(os.environ.get('MAP_LAT', '20.0007'))
    MAP_LNG = float(os.environ.get('MAP_LNG', '42.6052'))
    MAP_ZOOM = int(os.environ.get('MAP_ZOOM', '13'))
    # Web Push (اختياري)
    PUSH_VAPID_PUBLIC_KEY = os.environ.get('PUSH_VAPID_PUBLIC_KEY', '')
    PUSH_VAPID_PRIVATE_KEY = os.environ.get('PUSH_VAPID_PRIVATE_KEY', '')
    PUSH_VAPID_EMAIL = os.environ.get('PUSH_VAPID_EMAIL', 'mailto:admin@example.com')
    # ملاحظة: أُلغيت كل متغيرات بوابات الدفع (PAYMENT_PROVIDER / GATEWAY_*)