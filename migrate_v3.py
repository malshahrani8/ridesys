"""
ترقية v3: كاش / تحويل / دين — idempotent، لا يحذف أي بيانات.
تشغيل: python migrate_v3.py
"""
from sqlalchemy import text
from app import create_app
from app.extensions import db
from app.models import Setting, Ride

NEW_SETTINGS = {'debt_enabled': '1', 'debt_limit': '200'}
LEGACY = (('bank', 'transfer'), ('mada', 'transfer'), ('applepay', 'transfer'))

app = create_app()
with app.app_context():
    db.create_all()

    if db.engine.dialect.name == 'sqlite':
        cols = {r[1] for r in db.session.execute(text('PRAGMA table_info(rides)'))}
        if 'debt_note' not in cols:
            db.session.execute(text(
                "ALTER TABLE rides ADD COLUMN debt_note VARCHAR(200) NOT NULL DEFAULT ''"))
            print('[ADD] rides.debt_note')
    else:
        print('MySQL: تأكد من وجود العمود debt_note VARCHAR(200) حسب models.py')

    # تطبيع الطرق القديمة
    for old, new in LEGACY:
        n = Ride.query.filter_by(payment_method=old).update(
            {'payment_method': new}, synchronize_session=False)
        if n:
            print(f'[MAP] {old} → {new}: {n}')

    # تطبيع الحالات (استثناء الملغاة والمدفوعة)
    live = Ride.status != 'cancelled'
    Ride.query.filter(Ride.payment_method == 'transfer', live,
                      Ride.payment_status.in_(('pending', 'failed', 'cash_on_delivery'))) \
        .update({'payment_status': 'awaiting_confirmation'}, synchronize_session=False)
    Ride.query.filter(Ride.payment_method == 'cash', live,
                      Ride.payment_status.in_(('pending', 'failed', 'awaiting_confirmation'))) \
        .update({'payment_status': 'cash_on_delivery'}, synchronize_session=False)
    Ride.query.filter(Ride.payment_method == 'debt', live,
                      Ride.payment_status != 'paid') \
        .update({'payment_status': 'debt_pending'}, synchronize_session=False)

    for k, v in NEW_SETTINGS.items():
        if not db.session.get(Setting, k):
            db.session.add(Setting(key=k, value=v))

    db.session.commit()
    print('[DONE] v3 ready — cash / transfer / debt.')