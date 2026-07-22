import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pokebot.models import Availability, StockStatus, Watch
from pokebot.state import State

URL = "https://example.com/p"


def _status(av):
    return StockStatus(av, url=URL)


def watch(**kw):
    base = dict(retailer="target", id="123", label="x")
    base.update(kw)
    return Watch(**base)


def test_restock_transition_alerts_once(tmp_path):
    st = State(str(tmp_path / "state.json"))
    w = watch()

    # First-ever reading: out of stock -> no alert, but recorded.
    oos = _status(Availability.OUT_OF_STOCK)
    assert st.should_alert(w, oos) is False
    st.record(w, oos)

    # Now in stock -> alert.
    ins = _status(Availability.IN_STOCK)
    assert st.should_alert(w, ins) is True
    st.record(w, ins)

    # Still in stock on the next poll -> no repeat alert.
    assert st.should_alert(w, ins) is False


def test_first_reading_in_stock_alerts(tmp_path):
    st = State(str(tmp_path / "state.json"))
    w = watch()
    ins = _status(Availability.IN_STOCK)
    # No prior state: seeing stock for the first time is worth an alert.
    assert st.should_alert(w, ins) is True


def test_unknown_never_alerts_and_never_overwrites(tmp_path):
    st = State(str(tmp_path / "state.json"))
    w = watch()

    st.record(w, _status(Availability.IN_STOCK))
    unknown = StockStatus.unknown(URL, note="403 block")
    assert st.should_alert(w, unknown) is False
    st.record(w, unknown)  # should be a no-op
    assert st.last(w) is Availability.IN_STOCK


def test_soldout_alert_opt_in(tmp_path):
    st = State(str(tmp_path / "state.json"))

    w_default = watch()  # alert_on_soldout defaults False
    st.record(w_default, _status(Availability.IN_STOCK))
    assert st.should_alert(w_default, _status(Availability.OUT_OF_STOCK)) is False

    w_opt = watch(alert_on_soldout=True)
    st.record(w_opt, _status(Availability.IN_STOCK))
    assert st.should_alert(w_opt, _status(Availability.OUT_OF_STOCK)) is True


def test_state_persists_across_instances(tmp_path):
    p = str(tmp_path / "state.json")
    w = watch()
    st1 = State(p)
    st1.record(w, _status(Availability.IN_STOCK))

    st2 = State(p)
    assert st2.last(w) is Availability.IN_STOCK
