"""تشغيل مرة واحدة: python init_db.py [--demo]"""
import os
import sys
from datetime import timedelta
from app import create_app
from app.extensions import db
from app.models import User, Driver, Setting, Ride, Area
from app.utils import app_now
from app import payments

DEFAULTS = {
    'base_fare': '5.00', 'per_km': '1.50',
    'min_offer': '0', 'max_offer': '0',
    'commission_pct': '10', 'currency': 'ر.س',
    'quick_amounts': '10,15,20,25,30,50',
    'eta_options': '5,10,15,20,30,45,60',
    'bank_name': 'مصرف الراجحي', 'bank_iban': 'SA0000000000000000000000',
    'bank_account_name': 'مؤسسة مشاوير للنقل',
    'map_lat': '20.0007', 'map_lng': '42.6052', 'map_zoom': '13',
    'debt_enabled': '1', 'debt_limit': '200',
}
# أحياء ومعالم بيشة (إحداثيات تقريبية)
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
    db.create_all()
    for k, v in DEFAULTS.items():
        if not db.session.get(Setting, k):
            db.session.add(Setting(key=k, value=v))
    s = db.session.get(Setting, 'currency')
    if s:
        s.value = 'ر.س'

    if Area.query.count() == 0:
        for i, (ar, en, ur, lat, lng) in enumerate(AREAS):
            db.session.add(Area(name_ar=ar, name_en=en, name_ur=ur, lat=lat, lng=lng, sort=i))

    admin_phone = os.environ.get('ADMIN_PHONE', '0790000000')
    admin_pass = os.environ.get('ADMIN_PASSWORD', 'admin123')
    if not User.query.filter_by(phone=admin_phone).first():
        a = User(name='Admin', phone=admin_phone, role='admin')
        a.set_password(admin_pass)
        db.session.add(a)
        print(f'[OK] Admin: {admin_phone} / {admin_pass}  ← غيّر كلمة المرور فوراً!')

    if '--demo' in sys.argv:
        if not User.query.filter_by(phone='0791111111').first():
            p = User(name='راكب تجريبي', phone='0791111111', role='passenger')
            p.set_password('123456')
            db.session.add(p)
            du = User(name='سائق تجريبي', phone='0792222222', role='driver')
            du.set_password('123456')
            db.session.add(du)
            db.session.flush()
            db.session.add(Driver(user_id=du.id, car_model='Toyota Camry',
                                  car_color='أبيض', plate='ب ش 1234',
                                  is_approved=True, is_available=True))
            db.session.flush()

            r1 = Ride(passenger_id=p.id, pickup='وسط بيشة', dropoff='جامعة بيشة',
                      distance_km=6.5, trip_type='now', payment_method='cash',
                      pickup_lat=20.0007, pickup_lng=42.6052,
                      dropoff_lat=19.9720, dropoff_lng=42.5780)
            payments.init_payment(r1)
            db.session.add(r1)

            r2 = Ride(passenger_id=p.id, pickup='حي النخيل، بيشة', dropoff='مطار بيشة',
                      distance_km=4.2, trip_type='scheduled',
                      scheduled_at=app_now() + timedelta(hours=5),
                      round_trip=True, return_at=app_now() + timedelta(hours=10),
                      payment_method='transfer',
                      pickup_lat=20.0120, pickup_lng=42.6150,
                      dropoff_lat=20.0140, dropoff_lng=42.6230)
            payments.init_payment(r2)
            db.session.add(r2)

            r3 = Ride(passenger_id=p.id, pickup='حي العزيزية', dropoff='سوق السبت',
                      distance_km=2.1, trip_type='now', payment_method='debt',
                      debt_note='يُسدد نهاية الأسبوع',
                      pickup_lat=19.9900, pickup_lng=42.6200,
                      dropoff_lat=19.9980, dropoff_lng=42.6080)
            payments.init_payment(r3)
            db.session.add(r3)
            print('[OK] Demo: rider 0791111111 / driver 0792222222 (pw: 123456)')

    db.session.commit()
    print('[DONE] Database ready — Bisha / SAR — cash / transfer / debt.')