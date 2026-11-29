import pytest

from alula.gui.modes_page import ModesPage


@pytest.fixture
def page(qtbot):
    modes_page = ModesPage()
    qtbot.addWidget(modes_page)
    return modes_page


@pytest.fixture
def loaded(page, light_aircraft):
    page.set_aircraft(light_aircraft)
    return page


def test_without_aircraft_asks_to_load_one(page):
    assert not page.notice.isHidden()
    assert page.table_rows() == []
    assert page.plot.figure() is None


def test_lists_the_five_modes_with_their_response(loaded):
    rows = loaded.table_rows()
    assert [row[0] for row in rows] == ["Short period", "Phugoid", "Roll subsidence", "Dutch roll", "Spiral"]
    phugoid = rows[1]
    assert phugoid[2] == "period 32.68 s"
    assert phugoid[3] == "0.119"
    assert phugoid[4] == "stable"


def test_embeds_the_eigenvalue_map(loaded):
    figure = loaded.plot.figure()
    assert figure is not None
    assert "eigenvalues" in figure.axes[0].get_title(loc="left")


def test_recomputing_replaces_the_rows_instead_of_adding_more(loaded):
    loaded.airspeed.set_value(50.0)
    assert len(loaded.table_rows()) == 5


def test_condition_without_trim_explains_why(loaded):
    loaded.airspeed.set_value(20.0)
    assert not loaded.error.isHidden()
    assert loaded.error.text().startswith("No analysis.")
    assert loaded.table_rows() == []
    assert loaded.plot.figure() is None
    assert loaded.table_section.isHidden()


def test_removing_the_aircraft_clears_the_page(loaded):
    loaded.set_aircraft(None)
    assert not loaded.notice.isHidden()
    assert loaded.table_rows() == []
