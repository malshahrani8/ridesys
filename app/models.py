from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db
from .utils import app_now

ACTIVE_STATUSES = ('open', 'accepted', 'arrived', 'in_progress')
PAY_METHODS = ('cash', 'transfer', 'debt')
PAY_STATUSES = ('cash_on_delivery', 'awaiting_confirmation', 'debt_pending',
                'paid', 'cancelled', 'pending', 'failed')  # الأخيران: سجلات قديمة فقط


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False, default='passenger')
    lang = db.Column(db.String(2), nullable=False, default='ar')
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=app_now)
    driver = db.relationship('Driver', backref='user', uselist=False, cascade='all, delete-orphan')
    places = db.relationship('Place', backref='user', cascade='all, delete-orphan')

    def set_password(self, pw): self.password_hash = generate_password_hash(pw)
    def check_password(self, pw): return check_password_hash(self.password_hash, pw)


class Driver(db.Model):
    __tablename__ = 'drivers'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    car_model = db.Column(db.String(60), nullable=False, default='')
    car_color = db.Column(db.String(30), nullable=False, default='')
    plate = db.Column(db.String(20), nullable=False, default='')
    is_approved = db.Column(db.Boolean, nullable=False, default=False)
    is_available = db.Column(db.Boolean, nullable=False, default=False)


class Place(db.Model):
    __tablename__ = 'places'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    label = db.Column(db.String(60), nullable=False)
    address = db.Column(db.String(200), nullable=False)


class Area(db.Model):
    __tablename__ = 'areas'
    id = db.Column(db.Integer, primary_key=True)
    name_ar = db.Column(db.String(80), nullable=False)
    name_en = db.Column(db.String(80), nullable=False, default='')
    name_ur = db.Column(db.String(80), nullable=False, default='')
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    sort = db.Column(db.Integer, nullable=False, default=0)


class Ride(db.Model):
    __tablename__ = 'rides'
    id = db.Column(db.Integer, primary_key=True)
    passenger_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    driver_id = db.Column(db.Integer, db.ForeignKey('drivers.id'), nullable=True, index=True)
    pickup = db.Column(db.String(200), nullable=False)
    dropoff = db.Column(db.String(200), nullable=False)
    distance_km = db.Column(db.Float, nullable=True)
    trip_type = db.Column(db.String(10), nullable=False, default='now')
    scheduled_at = db.Column(db.DateTime, nullable=True)
    round_trip = db.Column(db.Boolean, nullable=False, default=False)
    return_at = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(12), nullable=False, default='open', index=True)
    final_price = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, default=app_now)
    accepted_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    # خرائط
    pickup_lat = db.Column(db.Float); pickup_lng = db.Column(db.Float)
    dropoff_lat = db.Column(db.Float); dropoff_lng = db.Column(db.Float)
    driver_lat = db.Column(db.Float); driver_lng = db.Column(db.Float)
    driver_loc_at = db.Column(db.DateTime)
    # الدفع: كاش / تحويل / دين
    payment_method = db.Column(db.String(12), nullable=False, default='cash')
    payment_status = db.Column(db.String(20), nullable=False, default='cash_on_delivery')
    payment_ref = db.Column(db.String(64), nullable=False, default='')
    debt_note = db.Column(db.String(200), nullable=False, default='')
    paid_at = db.Column(db.DateTime)

    passenger = db.relationship('User', backref='rides')
    driver = db.relationship('Driver', backref='rides')
    bids = db.relationship('Bid', backref='ride', order_by='Bid.id', cascade='all, delete-orphan')
    txns = db.relationship('PaymentTxn', backref='ride', cascade='all, delete-orphan')


class Bid(db.Model):
    __tablename__ = 'bids'
    __table_args__ = (db.UniqueConstraint('ride_id', 'driver_id', name='uq_bid_ride_driver'),)
    id = db.Column(db.Integer, primary_key=True)
    ride_id = db.Column(db.Integer, db.ForeignKey('rides.id'), nullable=False, index=True)
    driver_id = db.Column(db.Integer, db.ForeignKey('drivers.id'), nullable=False, index=True)
    price = db.Column(db.Float, nullable=False)
    eta_minutes = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(10), nullable=False, default='pending')
    created_at = db.Column(db.DateTime, default=app_now)
    driver = db.relationship('Driver', backref='bids')


class Rating(db.Model):
    __tablename__ = 'ratings'
    id = db.Column(db.Integer, primary_key=True)
    ride_id = db.Column(db.Integer, db.ForeignKey('rides.id'), unique=True, nullable=False)
    driver_id = db.Column(db.Integer, db.ForeignKey('drivers.id'), nullable=False, index=True)
    passenger_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    stars = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.String(300), nullable=False, default='')
    created_at = db.Column(db.DateTime, default=app_now)
    ride = db.relationship('Ride', backref=db.backref('rating', uselist=False))


class Setting(db.Model):
    __tablename__ = 'settings'
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.String(100), nullable=False, default='')


class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False, default='info')
    title = db.Column(db.String(120), nullable=False, default='')
    body = db.Column(db.String(250), nullable=False, default='')
    url = db.Column(db.String(200), nullable=False, default='')
    ride_id = db.Column(db.Integer, nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=app_now)


class PushSubscription(db.Model):
    __tablename__ = 'push_subscriptions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    endpoint = db.Column(db.String(500), unique=True, nullable=False)
    p256dh = db.Column(db.String(200), nullable=False)
    auth = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=app_now)


class PaymentTxn(db.Model):
    __tablename__ = 'payment_txns'
    id = db.Column(db.Integer, primary_key=True)
    ride_id = db.Column(db.Integer, db.ForeignKey('rides.id'), nullable=False, index=True)
    method = db.Column(db.String(12), nullable=False)
    status = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Float, nullable=True)
    ref = db.Column(db.String(64), nullable=False, default='')
    note = db.Column(db.String(200), nullable=False, default='')
    created_at = db.Column(db.DateTime, default=app_now)