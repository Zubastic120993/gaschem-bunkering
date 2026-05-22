from app.bunker_fuel import (
    FuelGradesActive,
    apply_fuel_grade_from_form,
    fuel_grade_view,
    fuel_grades_active,
    fuel_metrics,
    parse_optional_float,
    tank_capacity_matches_active,
)


class _Form(dict):
    def get(self, key, default=None):
        return super().get(key, default)


def test_empty_density_not_defaulted():
    form = _Form({"hfo_ordered_mt": "100", "hfo_density": "", "hfo_load_temp": "40"})
    info = type("Info", (), {})()
    info.hfo_ordered_mt = 0
    info.hfo_density = 940
    info.hfo_load_temp = 40
    apply_fuel_grade_from_form(info, "hfo", form)
    assert info.hfo_density is None
    assert info.hfo_load_temp == 40


def test_zero_ordered_clears_density_temp():
    form = _Form({"hfo_ordered_mt": "", "hfo_density": "940", "hfo_load_temp": "40"})
    info = type("Info", (), {})()
    info.hfo_ordered_mt = 100
    info.hfo_density = 940
    info.hfo_load_temp = 40
    apply_fuel_grade_from_form(info, "hfo", form)
    assert info.hfo_ordered_mt == 0
    assert info.hfo_density is None
    assert info.hfo_load_temp is None


def test_fuel_metrics_empty_when_not_ordered():
    vcf, vol = fuel_metrics(0, 940, 40)
    assert vcf is None
    assert vol is None


def test_fuel_grade_view_display():
    view = fuel_grade_view(0, 940, 40)
    assert view.ordered_display == ""
    assert view.density_display == ""
    assert view.vcf_display == ""


def test_tank_filter_hfo_only():
    class Cap:
        def __init__(self, tank_id, grade_group):
            self.tank_id = tank_id
            self.grade_group = grade_group

    active = FuelGradesActive(hfo=True, mgo=False)
    assert tank_capacity_matches_active(Cap("FO3C", "VLSFO"), active)
    assert not tank_capacity_matches_active(Cap("GOV1", "LSMGO"), active)


def test_fuel_grades_active_from_info():
    info = type("Info", (), {"hfo_ordered_mt": 100, "mgo_ordered_mt": 0})()
    active = fuel_grades_active(info)
    assert active.hfo
    assert not active.mgo
