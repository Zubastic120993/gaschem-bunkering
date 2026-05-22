"""Operation naming from Bunker Info."""

from datetime import date

from app.models import BunkerInfo
from app.operations import operation_name_from_bunker_info


def test_operation_name_date_and_port():
    info = BunkerInfo(port="Singapore", date_start=date(2026, 5, 21))
    assert operation_name_from_bunker_info(info) == "2026-05-21, Singapore"


def test_operation_name_port_only():
    info = BunkerInfo(port="Rotterdam", date_start=None)
    assert operation_name_from_bunker_info(info) == "Rotterdam"


def test_operation_name_empty():
    info = BunkerInfo(port="", date_start=None)
    assert operation_name_from_bunker_info(info) is None
