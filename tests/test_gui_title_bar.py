import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QVBoxLayout, QWidget

from alula.gui.theme import BACKGROUND, STYLE_SHEET
from alula.gui.title_bar import (
    CORNER_SIZE,
    GLYPH_SIZE,
    GRIP_EDGES,
    RESIZE_MARGIN,
    TITLE_BAR_HEIGHT,
    WINDOW_BUTTON_WIDTH,
    TitleBar,
    WindowAction,
    WindowButton,
    create_resize_grips,
    grip_geometry,
    is_corner,
    resize_cursor,
)

TOP_LEFT = Qt.Edge.TopEdge | Qt.Edge.LeftEdge
TOP_RIGHT = Qt.Edge.TopEdge | Qt.Edge.RightEdge
BOTTOM_LEFT = Qt.Edge.BottomEdge | Qt.Edge.LeftEdge
BOTTOM_RIGHT = Qt.Edge.BottomEdge | Qt.Edge.RightEdge


@pytest.fixture
def host(qtbot):
    window = QWidget()
    window.setStyleSheet(STYLE_SHEET)
    bar = TitleBar()
    layout = QVBoxLayout(window)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(bar)
    layout.addStretch(1)
    window.bar = bar
    qtbot.addWidget(window)
    window.resize(800, 600)
    window.show()
    qtbot.waitExposed(window)
    return window


def glyph_pixels(action: WindowAction) -> set[tuple[int, int]]:
    button = WindowButton(action)
    button.setStyleSheet(STYLE_SHEET)
    image = QImage(button.size(), QImage.Format.Format_RGB32)
    image.fill(QColor(BACKGROUND))
    button.render(image)
    background = QColor(BACKGROUND).rgb()
    return {
        (x, y)
        for x in range(image.width())
        for y in range(image.height())
        if image.pixel(x, y) != background
    }


@pytest.mark.parametrize("action", list(WindowAction))
def test_every_window_button_draws_a_centred_glyph(qtbot, action):
    pixels = glyph_pixels(action)
    assert pixels
    xs = [x for x, _ in pixels]
    ys = [y for _, y in pixels]
    centre_x = WINDOW_BUTTON_WIDTH / 2
    centre_y = TITLE_BAR_HEIGHT / 2
    assert min(xs) >= centre_x - GLYPH_SIZE and max(xs) <= centre_x + GLYPH_SIZE
    assert min(ys) >= centre_y - GLYPH_SIZE and max(ys) <= centre_y + GLYPH_SIZE


def test_glyphs_are_all_different(qtbot):
    drawings = [frozenset(glyph_pixels(action)) for action in WindowAction]
    assert len(set(drawings)) == len(WindowAction)


def test_minimize_glyph_is_a_single_horizontal_line(qtbot):
    rows = {y for _, y in glyph_pixels(WindowAction.MINIMIZE)}
    assert len(rows) == 1


def test_close_button_is_named_apart_for_its_inverted_hover():
    assert WindowButton(WindowAction.CLOSE).objectName() == "CloseButton"
    assert WindowButton(WindowAction.MINIMIZE).objectName() == "WindowButton"


def test_window_buttons_never_take_keyboard_focus():
    assert WindowButton(WindowAction.CLOSE).focusPolicy() is Qt.FocusPolicy.NoFocus


def test_title_is_shown_in_capitals_across_the_whole_bar(host):
    host.bar.set_title("Alula - Light aircraft")
    assert host.bar.title.text() == "ALULA - LIGHT AIRCRAFT"
    assert host.bar.title.geometry() == host.bar.rect()
    assert host.bar.height() == TITLE_BAR_HEIGHT


def test_title_lets_clicks_through_to_the_bar(host):
    assert host.bar.title.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


def test_maximize_button_toggles_the_window(qtbot, host):
    host.bar.maximize_button.click()
    qtbot.waitUntil(host.isMaximized)
    host.bar.maximize_button.click()
    qtbot.waitUntil(lambda: not host.isMaximized())


def test_double_click_on_the_bar_toggles_maximize(qtbot, host):
    qtbot.mouseDClick(host.bar, Qt.MouseButton.LeftButton, pos=host.bar.rect().center())
    qtbot.waitUntil(host.isMaximized)


def test_minimize_button_minimizes_the_window(qtbot, host):
    host.bar.minimize_button.click()
    qtbot.waitUntil(host.isMinimized)


def test_close_button_closes_the_window(qtbot, host):
    host.bar.close_button.click()
    qtbot.waitUntil(lambda: not host.isVisible())


def test_maximize_button_turns_into_restore_when_maximized(host):
    host.bar.sync_window_state(maximized=True)
    assert host.bar.maximize_button.action is WindowAction.RESTORE
    assert host.bar.maximize_button.toolTip() == "Restore"
    host.bar.sync_window_state(maximized=False)
    assert host.bar.maximize_button.action is WindowAction.MAXIMIZE


def test_menu_bar_stays_inside_the_window():
    assert not TitleBar().menu_bar.isNativeMenuBar()


@pytest.mark.parametrize(
    ("edges", "expected"),
    [
        (Qt.Edge.LeftEdge, QRect(0, CORNER_SIZE, RESIZE_MARGIN, 600 - 2 * CORNER_SIZE)),
        (Qt.Edge.RightEdge, QRect(800 - RESIZE_MARGIN, CORNER_SIZE, RESIZE_MARGIN, 600 - 2 * CORNER_SIZE)),
        (Qt.Edge.TopEdge, QRect(CORNER_SIZE, 0, 800 - 2 * CORNER_SIZE, RESIZE_MARGIN)),
        (Qt.Edge.BottomEdge, QRect(CORNER_SIZE, 600 - RESIZE_MARGIN, 800 - 2 * CORNER_SIZE, RESIZE_MARGIN)),
        (TOP_LEFT, QRect(0, 0, CORNER_SIZE, CORNER_SIZE)),
        (TOP_RIGHT, QRect(800 - CORNER_SIZE, 0, CORNER_SIZE, CORNER_SIZE)),
        (BOTTOM_LEFT, QRect(0, 600 - CORNER_SIZE, CORNER_SIZE, CORNER_SIZE)),
        (BOTTOM_RIGHT, QRect(800 - CORNER_SIZE, 600 - CORNER_SIZE, CORNER_SIZE, CORNER_SIZE)),
    ],
)
def test_grips_hug_each_edge_and_corner(edges, expected):
    assert grip_geometry(edges, 800, 600) == expected


def test_grips_cover_the_whole_border_without_overlapping():
    width, height = 300, 200
    border = {
        (x, y)
        for x in range(width)
        for y in range(height)
        if min(x, y, width - 1 - x, height - 1 - y) < RESIZE_MARGIN
    }
    covered = []
    for edges in GRIP_EDGES:
        rect = grip_geometry(edges, width, height)
        covered.extend(
            (x, y) for x in range(rect.left(), rect.right() + 1) for y in range(rect.top(), rect.bottom() + 1)
        )
    assert len(covered) == len(set(covered))
    assert border <= set(covered)


@pytest.mark.parametrize(
    ("edges", "cursor"),
    [
        (Qt.Edge.LeftEdge, Qt.CursorShape.SizeHorCursor),
        (Qt.Edge.RightEdge, Qt.CursorShape.SizeHorCursor),
        (Qt.Edge.TopEdge, Qt.CursorShape.SizeVerCursor),
        (Qt.Edge.BottomEdge, Qt.CursorShape.SizeVerCursor),
        (TOP_LEFT, Qt.CursorShape.SizeFDiagCursor),
        (BOTTOM_RIGHT, Qt.CursorShape.SizeFDiagCursor),
        (TOP_RIGHT, Qt.CursorShape.SizeBDiagCursor),
        (BOTTOM_LEFT, Qt.CursorShape.SizeBDiagCursor),
    ],
)
def test_each_grip_shows_the_matching_resize_cursor(edges, cursor):
    assert resize_cursor(edges) is cursor


def test_only_combined_edges_are_corners():
    assert [is_corner(edges) for edges in GRIP_EDGES] == [False] * 4 + [True] * 4


def test_grips_are_placed_on_top_of_the_content(qtbot, host):
    grips = create_resize_grips(host)
    for grip in grips:
        grip.place(host.width(), host.height())
    assert len(grips) == 8
    assert {grip.cursor().shape() for grip in grips} == {
        Qt.CursorShape.SizeHorCursor,
        Qt.CursorShape.SizeVerCursor,
        Qt.CursorShape.SizeFDiagCursor,
        Qt.CursorShape.SizeBDiagCursor,
    }
    assert host.childAt(1, 300) is grips[0]
    assert host.childAt(host.width() - 2, 2) is grips[5]
