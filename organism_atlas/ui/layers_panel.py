"""Панель слоёв слева: круглые флажки слоёв и органов (Toggle), органы по системам (системы сворачиваются
стрелкой, у каждой - значок её цвета и сколько её органов видно), строка поиска органа, прокручиваемый список
и ползунок прозрачности кожи. SearchBox и ScrollArea нужны и справочнику болезней (diseases.py),
Toggle - списку частей в 3D-просмотре."""

import colorsys
from functools import partial

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPalette, QPen
from PySide6.QtWidgets import QFrame, QLabel, QLineEdit, QScrollArea, QSizePolicy, QSlider, QWidget

from ..organs import ORGANS, SYSTEM_COLORS
from ..theme import C
from .scaling import get_scale, px
from .widgets import Dot, _hex, _mix, _rgb, bar, clear, color, flat_button, font, hbox, label, put, set_fg, vbox


def dot_colors(on, state):
    """(заливка, рамка, галочка) круглого флажка; state: normal, hover, press"""
    accent, ring, tick = C["accent"], C["muted"], C["on_accent"]
    if on:
        fill = {"normal": accent, "hover": _hex(_mix(accent, "#ffffff", 0.22)),
                "press": _hex(_mix(accent, "#000000", 0.25))}[state]
        return QColor(fill), QColor(fill), QColor(tick)
    outline = ring if state == "normal" else _hex(_mix(accent, "#ffffff", 0.22))
    fill = {"normal": QColor(0, 0, 0, 0), "hover": QColor(*_mix(accent, "#000000", 0.45), 110),
            "press": QColor(*_mix(accent, "#000000", 0.2), 200)}[state]
    return fill, QColor(outline), None


class Toggle(QWidget):
    """строка панели слоёв: круглый флажок и подпись; c - цветная метка органа слева.
    Щелчок по любому месту строки переключает, а подсвечивается при наведении и нажатии только кружок"""

    def __init__(self, text, on, command, c=None):
        super().__init__()
        self.px = partial(px, scale=get_scale())
        self.command, self.on, self.c, self.text = command, on, c, text
        self.state = "normal"
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(font(9))
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def set(self, text, on):
        """обновить на месте (без пересоздания панели: так щелчок срабатывает сразу)"""
        if (text, on) != (self.text, self.on):
            self.text, self.on = text, on
            self.updateGeometry()
            self.update()

    def sizeHint(self):
        fm = QFontMetrics(self.font())
        return QSize(self.px(4 + 8 + 16 + 7) + fm.horizontalAdvance(self.text),
                     max(fm.height(), self.px(16)) + 2 * self.px(3))

    def minimumSizeHint(self):
        return QSize(self.px(40), self.sizeHint().height())

    def show_state(self, state):
        self.state = state
        self.update()

    def enterEvent(self, e):
        self.show_state("hover")

    def leaveEvent(self, e):
        self.show_state("normal")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.show_state("press")

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.rect().contains(e.position().toPoint()):
            self.show_state("hover")
            self.command()
        else:
            self.show_state("normal")

    def paintEvent(self, _e):
        px = self.px
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        if self.c:
            p.fillRect(0, 0, px(4), h, color(self.c))
        size = px(16)
        x, y = px(4 + 8), (h - size) / 2
        fill, outline, tick = dot_colors(self.on, self.state)
        w = max(1.0, size * 0.11)
        p.setPen(QPen(outline, w) if not self.on else Qt.NoPen)
        p.setBrush(fill)
        p.drawEllipse(QRectF(x + w / 2, y + w / 2, size - w, size - w))
        if tick is not None:
            pen = QPen(tick, size * 0.12)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPolyline([QPointF(x + a * size, y + b * size) for a, b in ((0.28, 0.52), (0.44, 0.68), (0.73, 0.36))])
        p.setPen(color("text" if self.on else "muted"))
        p.setFont(self.font())
        p.drawText(self.rect().adjusted(px(4 + 8 + 16 + 7), 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text)


def color_family(c):
    """семейство цвета #rrggbb для группировки органов в панели: 0 - розовые, 1 - красные, 2 - тёмно-красные,
    3 - тёплые (персиковые, песочные), 4 - зелёные, 5 - прочие. Возвращает (семейство, светлота)"""
    h, light, _ = colorsys.rgb_to_hls(*(v / 255 for v in _rgb(c)))
    h *= 360
    if h >= 300 or h < 15:                                   # красные тона делятся по светлоте
        fam = 0 if light >= 0.65 else 2 if light < 0.4 else 1
    elif h < 60:
        fam = 3
    elif h < 180:
        fam = 4
    else:
        fam = 5
    return fam, light


def by_color(keys):
    """органы по семействам цвета, внутри семейства - от светлых к тёмным"""
    def order(k):
        fam, light = color_family(ORGANS[k]["color"])
        return fam, -light
    return sorted(keys, key=order)


SHOW_ALL = "_show_all"            # ключи кнопок в заголовках в словаре, который отдаёт fill_layers
ORGANS_ALL = "_organs_all"
ORGANS_LIST = "_organs_list"      # прокручиваемый список органов (ScrollArea)
SEARCH = "_search"                # строка поиска органа (SearchBox)
GROUPS = "_groups"                # [SystemHead] - подзаголовки систем с их органами: для фильтра и сворачивания
NOTHING = "_nothing"              # надпись «ничего не найдено»
SKIN = "_skin"                    # ползунок прозрачности кожи (Slider)


class SearchBox(QLineEdit):
    """строка поиска с подсказкой внутри (видна, пока поле пустое).
    on_change(текст) - при каждом изменении, on_enter(текст) - по Enter; Esc очищает поле"""

    def __init__(self, placeholder, text, on_change, on_enter):
        super().__init__(text)
        self.px = partial(px, scale=get_scale())
        self.setPlaceholderText(placeholder)
        self.setFont(font(9))
        self.textChanged.connect(on_change)
        self.returnPressed.connect(lambda: on_enter(self.text()))
        self.retheme()

    def keyPressEvent(self, e):
        """Esc очищает поле; пустое поле Esc не трогает - он закроет панель поверх окна"""
        if e.key() == Qt.Key_Escape and self.text():
            self.clear()
            e.accept()
            return
        if e.key() == Qt.Key_Escape:
            e.ignore()
            return
        super().keyPressEvent(e)

    def retheme(self):
        px = self.px
        self.setStyleSheet("QLineEdit {background: %s; color: %s; border: %dpx solid %s; border-radius: %dpx;"
                           " padding: %dpx %dpx; selection-background-color: %s; selection-color: %s}"
                           " QLineEdit:focus {border-color: %s}"
                           % (C["bg"], C["text"], max(1, px(1)), C["border"], px(6), px(3), px(6), C["accent"],
                              C["on_accent"], C["accent"]))
        pal = self.palette()
        pal.setColor(QPalette.PlaceholderText, color("muted"))
        self.setPalette(pal)


class ScrollArea(QScrollArea):
    """прокручиваемый список: содержимое - в self.lay, высота растёт за ним, пока хватает места в окне,
    а дальше список листается колесом, тачпадом или тонким ползунком справа"""

    def __init__(self):
        super().__init__()
        self.px = partial(px, scale=get_scale())
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.inner = QWidget()
        self.inner.setObjectName("scrollInner")
        self.lay = vbox(self.inner)
        self.lay.setContentsMargins(0, 0, px(8), 0)                  # место под ползунок - всегда
        self.setWidget(self.inner)
        self.viewport().setAutoFillBackground(False)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.retheme()

    def sizeHint(self):
        return QSize(self.inner.sizeHint().width(), self.inner.sizeHint().height())

    def minimumSizeHint(self):
        return QSize(self.inner.minimumSizeHint().width(), self.px(60))

    def retheme(self):
        px = self.px
        w = px(4)
        self.setStyleSheet("QScrollArea, QWidget#scrollInner {background: transparent}"
                           " QScrollBar:vertical {background: transparent; width: %dpx; margin: 0}"
                           " QScrollBar::handle:vertical {background: %s; border-radius: %dpx; min-height: %dpx}"
                           " QScrollBar::add-line, QScrollBar::sub-line {height: 0}"
                           " QScrollBar::add-page, QScrollBar::sub-page {background: transparent}"
                           % (w, C["muted"], w // 2, px(16)))

    def refit(self):
        self.updateGeometry()


def filter_organs(buttons, visible, folded=None, to_top=True):
    """оставить в списке органов панели слоёв только visible (и подзаголовки систем, где они есть);
    folded - свёрнутые системы: их органы спрятаны, а подзаголовок виден (None - поиск: свёрнутое не в счёт,
    видно всё найденное). Если не осталось ничего - надпись «ничего не найдено». Порядок прежний;
    to_top - прокрутить список к началу"""
    first = True
    for head in buttons[GROUPS]:
        shown = [k for k in head.keys if k in visible]
        is_open = folded is None or head.system not in folded
        head.setVisible(bool(shown))
        head.set_open(is_open)
        for k in head.keys:
            buttons[k].setVisible(k in visible and is_open)
        if shown:
            first = False
    buttons[NOTHING].setVisible(first)
    area = buttons[ORGANS_LIST]
    area.refit()
    if to_top:
        area.verticalScrollBar().setValue(0)


def count_organs(buttons):
    """обновить у подзаголовков систем, сколько их органов видно на схеме"""
    for head in buttons[GROUPS]:
        head.count.setText("%d/%d" % (sum(buttons[k].on for k in head.keys), len(head.keys)))


def show_all_button(buttons, visible):
    """показать или спрятать кнопку «Показать всё», не пересоздавая панель"""
    buttons[SHOW_ALL].setVisible(visible)


class ClickLabel(QLabel):
    """надпись, которая нажимается как кнопка: под курсором светлеет, щелчок вызывает command()"""

    def __init__(self, text, command, fg="muted", size=9, bold=False, tip=None):
        super().__init__(text)
        self.command, self.fg = command, fg
        self.setFont(font(size, bold))
        self.setCursor(Qt.PointingHandCursor)
        if tip:
            self.setToolTip(tip)
        set_fg(self, fg)

    def enterEvent(self, e):
        set_fg(self, "text")
        self._fg = self.fg                       # при смене темы - обычный цвет
        super().enterEvent(e)

    def leaveEvent(self, e):
        set_fg(self, self.fg)
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            QTimer.singleShot(0, self.command)  # панель может пересобраться: надпись ещё обрабатывает мышь


class Slider(QSlider):
    """горизонтальный ползунок в цветах темы"""

    def __init__(self, value, lo, hi, step, on_change, tip=None):
        super().__init__(Qt.Horizontal)
        self.px = partial(px, scale=get_scale())
        self.setRange(lo, hi)
        self.setSingleStep(step)
        self.setPageStep(step * 4)
        self.setValue(value)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        if tip:
            self.setToolTip(tip)
        self.valueChanged.connect(on_change)
        self.retheme()

    def retheme(self):
        px = self.px
        track = px(4)
        margin = (px(14) - track + 1) // 2
        # Qt задаёт высоту бегунка как высоту дорожки плюс два отступа.
        diameter = track + 2 * margin
        self.setStyleSheet(
            "QSlider {background: transparent; height: %dpx}"
            " QSlider::groove:horizontal {height: %dpx; background: %s; border-radius: %dpx}"
            " QSlider::sub-page:horizontal {background: %s; border-radius: %dpx}"
            " QSlider::handle:horizontal {background: %s; width: %dpx; margin: -%dpx 0; border-radius: %dpx}"
            % (diameter + 2, track, C["border"], track // 2, C["accent"], track // 2,
               C["text"], diameter, margin, diameter // 2))


class SystemHead(QWidget):
    """подзаголовок системы в списке органов: стрелка свернуть-развернуть, значок цвета системы, название
    (щелчок - скрыть или показать все органы системы) и справа - сколько органов системы видно"""

    def __init__(self, system, name, keys, on_fold=None, on_system=None, fold_tip=None, system_tip=None):
        super().__init__()
        self.system, self.keys = system, keys
        row = hbox(spacing=5)
        self.setLayout(row)
        self.arrow = ClickLabel("▾", on_fold or (lambda: None), size=8, tip=fold_tip)
        self.arrow.setFixedWidth(QFontMetrics(font(8)).horizontalAdvance("▾") + px(4))
        row.addWidget(self.arrow)
        if system in SYSTEM_COLORS:
            row.addWidget(Dot(SYSTEM_COLORS[system], 7), 0, Qt.AlignVCenter)
        if on_system:
            row.addWidget(ClickLabel(name, lambda: on_system(system), size=8, tip=system_tip))
        else:
            row.addWidget(label(name, "muted", 8, wrap=False))
        row.addStretch(1)
        self.count = label("", "muted", 8, wrap=False)
        row.addWidget(self.count)
        if on_fold is None:
            self.arrow.hide()

    def set_open(self, is_open):
        self.arrow.setText("▾" if is_open else "▸")


def header(lay, title, button, top, on_title=None, tip=None):
    """заголовок раздела панели с маленькой кнопкой справа; button - (текст, функция);
    on_title - щелчок по самому заголовку (свернуть раздел)"""
    row = hbox()
    if on_title:
        row.addWidget(ClickLabel(title.upper(), on_title, size=9, bold=True, tip=tip))
    else:
        row.addWidget(label(title.upper(), "muted", 9, bold=True, wrap=False))
    row.addStretch(1)
    b = flat_button(button[0], button[1], size=8, padx=6, pady=0)
    row.addWidget(b)
    put(lay, row, top=top, bottom=4, x=0)
    return b


def fill_layers(card, title, layers, organs_title, groups, on_layer, on_organ, show_all, organs_all, search=None,
                fold=None, skin=None, on_system=None, system_tip=None, folded=None, on_fold=None, fold_tip=None):
    """панель слоёв слева от схемы (только в режиме «Изучать»).
    layers - [(ключ, текст, виден)] слоёв тела; groups - [(система, название системы, [(ключ, название, цвет, виден)])]:
    органы по системам, у каждой группы - свой маленький подзаголовок; щелчок по нему - on_system(система);
    show_all - (текст, функция, видна ли) кнопки «Показать всё» (видна, когда что-то скрыто);
    organs_all - (текст, функция) кнопки «Скрыть все» / «Показать все» в заголовке органов;
    search - (подсказка, текст, on_change, on_enter, «ничего не найдено») строки поиска над списком органов;
    fold - (раскрыт ли раздел слоёв, функция): щелчок по заголовку «Слои» сворачивает и разворачивает его;
    skin - (прозрачность кожи 0..100, on_change, подсказка): ползунок под строкой кожи;
    folded - свёрнутые системы, on_fold(система) - щелчок по стрелке подзаголовка (fold_tip - подсказка).
    Кнопки - в строках заголовков, а список органов листается: низ панели может не поместиться в окно.
    Возвращает {ключ слоя или органа: Toggle}, кнопки заголовков под SHOW_ALL и ORGANS_ALL,
    ScrollArea списка органов под ORGANS_LIST, строку поиска под SEARCH, ползунок кожи под SKIN
    и всё нужное для filter_organs."""
    lay = card.lay
    clear(lay)
    bar(lay, "accent")
    box = vbox()
    put(lay, box, bottom=10, x=12)
    is_open = fold is None or fold[0]
    title = ("▾  " if is_open else "▸  ") + title if fold else title
    buttons = {SHOW_ALL: header(box, title, show_all, 8, on_title=fold and fold[1])}
    show_all_button(buttons, show_all[2])
    for key, text, on in layers:
        buttons[key] = Toggle(text, on, lambda k=key: on_layer(k))
        box.addWidget(buttons[key])
        box.addSpacing(px(1))
        if not is_open:                            # прятать - уже в раскладке: без родителя виджет стал бы окном
            buttons[key].hide()
        if key == "skin" and skin:
            buttons[SKIN] = Slider(skin[0], 0, 100, 5, skin[1], skin[2])
            row = hbox()
            row.setContentsMargins(px(4 + 8 + 16 + 7), 0, px(6), px(2))
            row.addWidget(buttons[SKIN])
            box.addLayout(row)
            if not (is_open and on):
                buttons[SKIN].hide()
    buttons[ORGANS_ALL] = header(box, organs_title, organs_all, 8)
    if search:
        buttons[SEARCH] = SearchBox(*search[:4])
        box.addWidget(buttons[SEARCH])
        box.addSpacing(px(6))
    area = buttons[ORGANS_LIST] = ScrollArea()
    box.addWidget(area, 1)
    buttons[GROUPS] = []
    area.lay.setSpacing(px(1))                     # спрятанные строки свёрнутых систем места не занимают
    for i, (system, name, organs) in enumerate(groups):
        head = SystemHead(system, name, [k for k, *_ in organs], on_fold and (lambda s=system: on_fold(s)),
                          on_system, fold_tip, system_tip)
        if i:
            area.lay.addSpacing(px(3))
        area.lay.addWidget(head)
        for key, text, c, on in organs:
            buttons[key] = Toggle(text, on, lambda k=key: on_organ(k), c=c)
            area.lay.addWidget(buttons[key])
        buttons[GROUPS].append(head)
    buttons[NOTHING] = label(search[4] if search else "", "muted", 9)
    buttons[NOTHING].hide()
    area.lay.addWidget(buttons[NOTHING])
    area.lay.addStretch(1)
    count_organs(buttons)
    filter_organs(buttons, {k for head in buttons[GROUPS] for k in head.keys}, folded or set())
    return buttons
