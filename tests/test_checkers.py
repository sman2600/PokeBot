import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pokebot.checkers import pokemoncenter, target, walmart
from pokebot.models import Availability

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def _read(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


# -- Target ---------------------------------------------------------------

def test_target_in_stock():
    import json
    st = target.parse(json.loads(_read("target_in_stock.json")), "u")
    assert st.availability is Availability.IN_STOCK
    assert st.price == "$49.99"


def test_target_out_of_stock():
    import json
    st = target.parse(json.loads(_read("target_out_of_stock.json")), "u")
    assert st.availability is Availability.OUT_OF_STOCK


def test_target_missing_fields_is_unknown():
    st = target.parse({"data": {"product": {}}}, "u")
    assert st.availability is Availability.UNKNOWN


# -- Walmart --------------------------------------------------------------

def test_walmart_in_stock():
    st = walmart.parse(_read("walmart_in_stock.html"), "u")
    assert st.availability is Availability.IN_STOCK
    assert st.price == "$49.98"


def test_walmart_out_of_stock():
    st = walmart.parse(_read("walmart_out_of_stock.html"), "u")
    assert st.availability is Availability.OUT_OF_STOCK


def test_walmart_no_next_data_is_unknown():
    st = walmart.parse("<html><body>challenge page</body></html>", "u")
    assert st.availability is Availability.UNKNOWN


# -- Pokémon Center -------------------------------------------------------

def test_pc_in_stock():
    st = pokemoncenter.parse(_read("pokemoncenter_in_stock.html"), "u")
    assert st.availability is Availability.IN_STOCK
    assert st.price == "$49.99"


def test_pc_out_of_stock_graph():
    st = pokemoncenter.parse(_read("pokemoncenter_out_of_stock.html"), "u")
    assert st.availability is Availability.OUT_OF_STOCK


def test_pc_no_ldjson_is_unknown():
    st = pokemoncenter.parse("<html><body>blocked</body></html>", "u")
    assert st.availability is Availability.UNKNOWN
