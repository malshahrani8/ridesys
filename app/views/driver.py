from flask import Blueprint, render_template, g
from ..models import Ride
from ..helpers import role_required, get_float

bp = Blueprint('driver', __name__, url_prefix='/d')


@bp.get('/')
@role_required('driver')
def dashboard():
    d = g.user.driver
    done = Ride.query.filter_by(driver_id=d.id, status='completed').all() if d else []
    gross = round(sum(x.final_price or 0 for x in done), 2)
    comm = round(gross * get_float('commission_pct', 10) / 100, 2)
    return render_template('driver/dashboard.html', d=d, count=len(done),
                           gross=gross, comm=comm, net=round(gross - comm, 2))