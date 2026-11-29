import pytest
from matplotlib.figure import Figure
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QFontMetrics, QWheelEvent
from PySide6.QtWidgets import QLineEdit

from alula.gui.aircraft_summary import KeyFigure
from alula.gui.components import FigureStrip, NumberField, PlotPanel
from alula.gui.theme import STYLE_SHEET


@pytest.fixture
def field(qtbot):
    number = NumberField("Altitude", "m", 0.0, 15000.0, 1000.0, 100.0, 0)
    number.setStyleSheet(STYLE_SHEET)
    qtbot.addWidget(number)
    number.show()
    qtbot.waitExposed(number)
    return number


def test_number_field_text_is_vertically_centred_so_it_is_not_clipped(field):
    alignment = field.input.alignment()
    assert alignment & Qt.AlignmentFlag.AlignVCenter
    assert alignment & Qt.AlignmentFlag.AlignLeft


def test_number_field_editor_uses_the_full_width(field):
    editor = field.input.findChild(QLineEdit)
    assert editor.width() >= 0.8 * field.input.width()


def test_number_field_is_tall_enough_to_show_its_value(field):
    text_height = QFontMetrics(field.input.font()).height()
    assert field.input.height() >= text_height + 8


def test_number_field_shows_value_and_unit(field):
    assert field.input.text() == "1000  m"
    assert field.value() == 1000.0


def test_number_field_uses_a_decimal_point_whatever_the_system_language(qtbot):
    from PySide6.QtCore import QLocale

    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Spain))
    try:
        speed = NumberField("Airspeed", "m/s", 0.0, 100.0, 55.0, 1.0, 1)
        qtbot.addWidget(speed)
        assert speed.input.text() == "55.0  m/s"
    finally:
        QLocale.setDefault(QLocale.c())


def test_number_field_emits_only_committed_values(qtbot, field):
    assert not field.input.keyboardTracking()
    with qtbot.waitSignal(field.value_changed, timeout=1000) as blocker:
        field.set_value(1500.0)
    assert blocker.args == [1500.0]


def test_number_field_clamps_to_its_range(field):
    field.set_value(99999.0)
    assert field.value() == 15000.0


def test_figure_strip_replaces_tiles_and_hides_when_empty(qtbot):
    strip = FigureStrip()
    qtbot.addWidget(strip)
    strip.show_figures([KeyFigure("Mass", "1000", "kg"), KeyFigure("Span", "11", "m")])
    assert [tile.value.text() for tile in strip.tiles] == ["1000", "11"]
    assert not strip.isHidden()
    strip.show_figures([])
    assert strip.tiles == []
    assert strip.isHidden()


def wheel_down(position: QPointF) -> QWheelEvent:
    return QWheelEvent(
        position,
        position,
        QPoint(0, -120),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )


def test_plot_passes_the_scroll_wheel_on_to_the_page(qtbot):
    panel = PlotPanel(minimum_height=300)
    qtbot.addWidget(panel)
    panel.show_figure(Figure())
    wheel = wheel_down(QPointF(10, 10))
    panel.canvas.wheelEvent(wheel)
    assert not wheel.isAccepted()
    assert not panel.canvas.testAttribute(Qt.WidgetAttribute.WA_NoMousePropagation)


def test_plot_panel_embeds_and_clears_a_figure(qtbot):
    panel = PlotPanel(minimum_height=300)
    qtbot.addWidget(panel)
    figure = Figure()
    panel.show_figure(figure)
    assert panel.figure() is figure
    assert panel.canvas.minimumHeight() == 300
    panel.clear()
    assert panel.figure() is None
