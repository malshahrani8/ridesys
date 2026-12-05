"""ترقية قاعدة SQLite قائمة إلى v2 بأمان (idempotent)."""
from sqlalchemy import text
from app import create_app
from app.extensions import db
from app.models import Setting, Area

NEW_COLS = {
    'pickup_lat': 'FLOAT', 'pickup_lng': 'FLOAT',
    'dropoff_lat': 'FLOAT', 'dropoff_lng': 'FLOAT',
    'driver_lat': 'FLOAT', 'driver_lng': 'FLOAT', 'driver_loc_at': 'DATETIME',
    'payment_method': "VARCHAR(12) NOT NULL DEFAULT 'cash'",
    'payment_status': "VARCHAR(20) NOT NULL DEFAULT 'cash_on_delivery'",
    'payment_ref': "VARCHAR(64) NOT NULL DEFAULT ''",
    'paid_at': 'DATETIME',
}
NEW_SETTINGS = {
    'quick_amounts': '10,15,20,25,30,50', 'eta_options': '5,10,15,20,30,45,60',
    'bank_name': 'مصرف الراجحي', 'bank_iban': 'SA0000000000000000000000',
    'bank_account_name': 'مؤسسة مشاوير للنقل',
    'map_lat': '20.0007', 'map_lng': '42.6052', 'map_zoom': '13',
}
AREAS = [
    ('وسط بيشة', 'Bisha Downtown', 'بیشہ مرکز', 20.0007, 42.6052),
    ('حي النخيل', 'Al Nakheel', 'النخیل', 20.0120, 42.6150),
    ('حي العزيزية', 'Al Aziziyah', 'العزیزیہ', 19.9900, 42.6200),
    ('حي الملك فهد', 'King Fahd', 'کنگ فہد', 20.0200, 42.5950),
    ('حي الشفاء', 'Al Shifa', 'الشفاء', 19.9850, 42.5900),
    ('حي الخزامى', 'Al Khuzama', 'الخزامی', 20.0050, 42.6300),
    ('جامعة بيشة', 'University of Bisha', 'بیشہ یونیورسٹی', 19.9720, 42.5780),
    ('مستشفى الملك عبدالله', 'King Abdullah Hospital', 'کنگ عبداللہ ہسپتال', 20.0080, 42.6010),
    ('مطار بيشة', 'Bisha Airport', 'بیشہ ایئرپورٹ', 20.0140, 42.6230),
    ('سوق السبت', 'Saturday Market', 'ہفتہ بازار', 19.9980, 42.6080),
]

app = create_app()
with app.app_context():
    if db.engine.dialect.name != 'sqlite':
        print('非 SQLite: شغّل db.create_all() وأضف الأعمدة يدوياً حسب models.py')
    else:
        db.create_all()  # الجداول الجديدة
        cols = {r[1] for r in db.session.execute(text('PRAGMA table_info(rides)'))}
        for name, typ in NEW_COLS.items():
            if name not in cols:
                db.session.execute(text(f'ALTER TABLE rides ADD COLUMN {name} {typ}'))
                print('[ADD]', name)
        db.session.execute(text(
            "UPDATE rides SET payment_status='paid' WHERE status='completed' AND payment_method='cash' AND payment_status='cash_on_delivery'"))
    for k, v in NEW_SETTINGS.items():
        if not db.session.get(Setting, k):
            db.session.add(Setting(key=k, value=v))
    cur = db.session.get(Setting, 'currency')
    if cur: cur.value = 'ر.س'
    else: db.session.add(Setting(key='currency', value='ر.س'))
    if Area.query.count() == 0:
        for i, (ar, en, ur, lat, lng) in enumerate(AREAS):
            db.session.add(Area(name_ar=ar, name_en=en, name_ur=ur, lat=lat, lng=lng, sort=i))
    db.session.commit()
    print('[DONE] v2 migration complete.')