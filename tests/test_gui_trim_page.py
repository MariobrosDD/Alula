import pytest

from alula.gui.analysis import trim_report
from alula.gui.trim_page import TrimPage


@pytest.fixture
def page(qtbot):
    trim_page = TrimPage()
    qtbot.addWidget(trim_page)
    return trim_page


@pytest.fixture
def loaded(page, light_aircraft):
    page.set_aircraft(light_aircraft)
    return page


def shown_figures(page):
    return [(tile.label.text(), tile.value.text(), tile.unit.text()) for tile in page.figures.tiles]


def test_without_aircraft_asks_to_load_one(page):
    assert not page.notice.isHidden()
    assert not page.inputs.isEnabled()
    assert page.figures.tiles == []
    assert page.details is None


def test_shows_the_trim_solution_for_the_chosen_condition(loaded, light_aircraft):
    expected = trim_report(light_aircraft, 1000.0, 55.0, 0.0)
    assert shown_figures(loaded) == [
        (figure.label.upper(), figure.value, figure.unit) for figure in expected.figures
    ]
    assert [row[0] for row in loaded.details.rows()] == ["Rate of climb", "Newton iterations", "Residual acceleration"]
    assert loaded.notice.isHidden()
    assert loaded.error.isHidden()


def test_recomputes_as_soon_as_an_input_changes(loaded, light_aircraft):
    loaded.airspeed.set_value(45.0)
    assert loaded.report == trim_report(light_aircraft, 1000.0, 45.0, 0.0)


def test_impossible_condition_explains_why_and_hides_results(loaded):
    loaded.airspeed.set_value(75.0)
    assert not loaded.error.isHidden()
    assert loaded.error.text().startswith("No equilibrium.")
    assert "throttle" in loaded.error.text()
    assert loaded.figures.tiles == []
    assert loaded.details is None


def test_results_return_when_the_condition_becomes_possible_again(loaded):
    loaded.airspeed.set_value(75.0)
    loaded.airspeed.set_value(55.0)
    assert loaded.error.isHidden()
    assert len(loaded.figures.tiles) == 4
    assert loaded.details is not None


def test_removing_the_aircraft_clears_the_page(loaded):
    loaded.set_aircraft(None)
    assert not loaded.notice.isHidden()
    assert loaded.figures.tiles == []
    assert loaded.report is None
