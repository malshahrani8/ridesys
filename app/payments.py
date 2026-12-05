"""
طبقة الدفع الموحدة — كاش / تحويل / دين (بدون أي بوابات خارجية).
"""
from .extensions import db
from .models import PaymentTxn, Ride, User
from .utils import app_now
from .helpers import notify, tr_lang, get_float, get_setting

METHODS = ('cash', 'transfer', 'debt')
LEGACY_MAP = {'bank': 'transfer', 'mada': 'transfer', 'applepay': 'transfer'}


# ---------------- أدوات مساعدة ----------------
def normalize_method(m):
    m = (m or '').strip().lower()
    if m in METHODS:
        return m
    return LEGACY_MAP.get(m, 'cash')


def online_enabled():
    """توافق خلفي: لا بوابات إلكترونية."""
    return False


def transfer_details():
    return {'name': get_setting('bank_name', ''),
            'iban': get_setting('bank_iban', ''),
            'account': get_setting('bank_account_name', '')}


def debt_enabled():
    return get_float('debt_enabled', 1) >= 1


def debt_limit():
    return get_float('debt_limit', 200)


def debt_outstanding(user_id):
    rows = Ride.query.filter(
        Ride.passenger_id == user_id,
        Ride.payment_method == 'debt',
        Ride.payment_status == 'debt_pending',
        Ride.status != 'cancelled').all()
    return round(sum(r.final_price or 0 for r in rows), 2)


def debt_total():
    rows = Ride.query.filter(
        Ride.payment_method == 'debt',
        Ride.payment_status == 'debt_pending',
        Ride.status != 'cancelled').all()
    return round(sum(r.final_price or 0 for r in rows), 2)


def can_use_debt(user_id, amount=0):
    if not debt_enabled():
        return False, 'debt_disabled'
    lim = debt_limit()
    try:
        amount = float(amount or 0)
    except (TypeError, ValueError):
        amount = 0
    if lim > 0 and debt_outstanding(user_id) + amount > lim:
        return False, 'debt_exceeded'
    return True, ''


def log(ride, note='', amount=None):
    """
    الإصلاح الجوهري: نربط السجل بالكائن (العلاقة) بدل ride.id الخام.
    هكذا يضمن SQLAlchemy إنشاء/إدراج المشوار أولاً ثم سجل الدفع،
    حتى لو كان المشوار جديداً لم يُضف للجلسة بعد.
    """
    db.session.add(PaymentTxn(
        ride=ride,                      # ← كان: ride_id=ride.id  (يسبب None)
        method=ride.payment_method,
        status=ride.payment_status,
        amount=amount if amount is not None else ride.final_price,
        ref=ride.payment_ref or '',
        note=(note or '')[:200]))


# ---------------- دورة الدفع ----------------
def init_payment(ride):
    m = normalize_method(ride.payment_method)
    ride.payment_method = m
    if m == 'cash':
        ride.payment_status = 'cash_on_delivery'
    elif m == 'transfer':
        ride.payment_status = 'awaiting_confirmation'
    else:
        ride.payment_status = 'debt_pending'
    log(ride, 'init')


def change_method(ride, method, note=None):
    if ride.payment_status == 'paid':
        return False, 'invalid_input'
    if ride.status in ('completed', 'cancelled'):
        return False, 'invalid_status'
    m = normalize_method(method)
    if m == 'debt':
        ok, err = can_use_debt(ride.passenger_id, ride.final_price or 0)
        if not ok:
            return False, err
    ride.payment_method = m
    ride.payment_ref = ''
    if note is not None:
        ride.debt_note = (note or '').strip()[:200] if m == 'debt' else ''
    init_payment(ride)
    notify(ride.passenger_id, 'payment', 'n_payment', 'n_payment_b',
           ride_id=ride.id, url=f'/p/ride/{ride.id}',
           status=tr_lang(ride.passenger.lang, 'pay_' + ride.payment_status))
    return True, ''


def submit_transfer_ref(ride, ref):
    ref = (ref or '').strip()
    if ride.payment_method != 'transfer' or ride.payment_status == 'paid' or not ref:
        return False
    if ride.status == 'cancelled':
        return False
    ride.payment_ref = ref[:64]
    ride.payment_status = 'awaiting_confirmation'
    log(ride, 'transfer_ref')
    for a in User.query.filter_by(role='admin', is_active=True).all():
        notify(a.id, 'payment', 'n_bank_ref', 'n_bank_ref_b', ride_id=ride.id,
               url='/admin/rides', id=ride.id, ref=ride.payment_ref)
    return True


submit_bank_ref = submit_transfer_ref  # توافق خلفي


def confirm_payment(ride, ref=''):
    if ride.payment_status == 'paid' or ride.status == 'cancelled':
        return False
    ref = (ref or '').strip()
    if ref:
        ride.payment_ref = ref[:64]
    was_debt = ride.payment_method == 'debt'
    ride.payment_status = 'paid'
    ride.paid_at = app_now()
    log(ride, 'debt_settled' if was_debt else 'confirmed')
    notify(ride.passenger_id, 'payment',
           'debt_settled' if was_debt else 'payment_confirmed',
           'n_payment_b', ride_id=ride.id, url=f'/p/ride/{ride.id}',
           status=tr_lang(ride.passenger.lang, 'pay_paid'))
    return True


def cash_collected(ride):
    if ride.payment_method == 'cash' and ride.payment_status != 'paid':
        ride.payment_status = 'paid'
        ride.paid_at = app_now()
        log(ride, 'cash_collected')


def cancel_payment(ride):
    if ride.payment_status != 'paid':
        ride.payment_status = 'cancelled'
        log(ride, 'cancelled')