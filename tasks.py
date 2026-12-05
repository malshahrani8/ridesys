"""تنظيف الطلبات المفتوحة المنتهية — تُجدول يومياً على PythonAnywhere."""
from datetime import timedelta
from app import create_app
from app.extensions import db
from app.models import Ride
from app.utils import app_now

app = create_app()
with app.app_context():
    now = app_now()
    n = 0
    stale = Ride.query.filter(
        Ride.status == 'open',
        db.or_(
            db.and_(Ride.trip_type == 'now',
                    Ride.created_at < now - timedelta(hours=3)),
            db.and_(Ride.trip_type == 'scheduled',
                    Ride.scheduled_at < now - timedelta(hours=2)),
        )).all()
    for r in stale:
        r.status = 'cancelled'
        for b in r.bids:
            if b.status == 'pending':
                b.status = 'rejected'
        n += 1
    db.session.commit()
    print(f'Cancelled {n} stale open rides.')