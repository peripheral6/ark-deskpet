"""Shared visual tokens and small vector charts for the local dashboard."""
from math import ceil, cos, radians, sin
from random import Random

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QLinearGradient, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


def mix(a, b, t):
    return QColor.fromRgbF(*(x*(1-t)+y*t for x,y in zip(
        QColor(a).getRgbF()[:3], QColor(b).getRgbF()[:3]))).name()


def facet(painter, points, color):
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color))
    painter.drawPolygon(QPolygonF(points))


def glint(painter, center, radius):
    x, y = center.x(), center.y()
    points = [QPointF(x, y-radius), QPointF(x+.9, y-.9),
              QPointF(x+radius, y), QPointF(x+.9, y+.9),
              QPointF(x, y+radius), QPointF(x-.9, y+.9),
              QPointF(x-radius, y), QPointF(x-.9, y-.9)]
    facet(painter, points, QColor(245, 253, 255, 228))


class CrystalGrains:
    """Cache transparent gemstone textures shared by both charts."""

    SIZE = 72

    def __init__(self):
        self.tiles = {}

    def tile(self, color, ratio):
        key = (color, ratio)
        if key in self.tiles:
            return self.tiles[key]
        if len(self.tiles) >= 24:
            self.tiles.clear()
        tile = QPixmap(ceil(self.SIZE * ratio), ceil(self.SIZE * ratio))
        tile.setDevicePixelRatio(ratio)
        tile.fill(Qt.transparent)
        painter = QPainter(tile)
        painter.setRenderHint(QPainter.Antialiasing)
        random = Random(53)
        count = 12
        pitch = self.SIZE / count
        offsets = [[QPointF(random.uniform(-1.65, 1.65), random.uniform(-1.65, 1.65))
                    for _ in range(count)] for _ in range(count)]

        def corner(column, row):
            return QPointF(column * pitch, row * pitch) + offsets[row % count][column % count]

        hue, saturation, lightness, _ = QColor(color).getHslF()
        # Include the adjacent cells so gems that straddle an edge tile seamlessly.
        for row in range(-1, count + 1):
            for column in range(-1, count + 1):
                self.draw_grain(painter, [
                    corner(column, row), corner(column + 1, row),
                    corner(column + 1, row + 1), corner(column, row + 1),
                ], hue, saturation, lightness, row % count, column % count)
        painter.end()
        self.tiles[key] = tile
        return tile

    def draw_grain(self, painter, corners, hue, saturation, lightness, row, column):
        random = Random(row * 31 + column * 71)
        center = (corners[0] + corners[1] + corners[2] + corners[3]) / 4
        corners = [center + (point - center) * .94 for point in corners]
        gleam = sin((row + column * 2) * radians(30))
        tint = QColor.fromHslF((hue + .018 * gleam) % 1, saturation,
                               max(.0, min(1., lightness + .074 * gleam))).name()
        cut = center + QPointF(random.uniform(-.9, .9), random.uniform(-.78, .78))
        shadows = (
            ('#ffffff', random.uniform(.48, .84)),
            ('#19254f', random.uniform(.23, .47)),
            ('#9fc9f7', random.uniform(.11, .41)),
            ('#e0fcff', random.uniform(.25, .56)),
        )
        for index, start in enumerate(corners):
            end = corners[(index + 1) % len(corners)]
            tip = start + (end - start) * .14
            shoulder = end + (start - end) * .14
            color, weight = shadows[index]
            facet(painter, [tip, shoulder, cut], mix(tint, color, weight))
            previous = corners[index - 1]
            facet(painter, [start + (previous - start) * .14, tip, cut], tint)

    def paint(self, painter, bounds, color, offset):
        painter.drawTiledPixmap(bounds, self.tile(color, painter.device().devicePixelRatioF()), offset)


class Skin:
    def __init__(self, mode='light', sprite=None):
        if mode == 'dark':
            self.bg, self.card, self.line = '#101522', '#1b2334', '#303c52'
            self.ink, self.muted, self.accent = '#edf3ff', '#a7b5cf', '#98acff'
            self.colors = ('#8298ff', '#37cfb9', '#ffb460', '#cc92ff')
        else:
            self.bg, self.card, self.line = '#f4f6fb', '#ffffff', '#e0e6f0'
            self.ink, self.muted, self.accent = '#182239', '#5f7089', '#4558d9'
            self.colors = ('#5b71ed', '#19b5a2', '#f7aa47', '#a278ee')
            if mode == 'pet' and sprite is not None:
                hue = max(0, sprite.hslHueF())
                self.accent = QColor.fromHslF(hue, .68, .32).name()
                self.bg = mix(self.card, self.accent, .075)
                self.line = mix(self.card, self.accent, .17)
                def swatch(h, lightness):
                    color = QColor.fromHslF(h, .65, lightness)
                    while color.redF()*.21 + color.greenF()*.72 + color.blueF()*.07 > .68:
                        color = color.darker(108)
                    return color.name()
                self.colors = tuple(swatch((hue+d)%1, l)
                                    for d,l in [(0,.55),(.43,.45),(.13,.64),(.75,.62)])
        self.soft = mix(self.card, self.accent, .14)

    def css(self):
        header_end = mix(self.card, self.accent, .08)
        return f"""
        QDialog, QScrollArea, QWidget#page {{ background:{self.bg}; }}
        QDialog#dashboard {{background:transparent;}}
        QFrame#dashboardShell {{background:{self.bg}; border:1px solid {self.line}; border-radius:19px;}}
        QWidget {{color:{self.ink}; font:13px "Microsoft YaHei UI";}}
        QScrollArea {{border:0}}
        QScrollBar:vertical {{background:{self.bg}; width:10px;}}
        QScrollBar::handle:vertical {{background:{self.line}; border-radius:4px; min-height:28px; margin:1px;}}
        QScrollBar::handle:vertical:hover {{background:{self.muted};}}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{height:0;}}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{background:transparent;}}
        QFrame#card, QFrame#header {{ background:{self.card}; border:1px solid {self.line}; border-radius:14px; }}
        QFrame#header, QFrame#dashboardHeader {{border:0; border-bottom:1px solid {self.line};
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {header_end},stop:.6 {self.card},stop:1 {header_end});}}
        QFrame#dashboardHeader {{border-top-left-radius:16px; border-top-right-radius:16px;}}
        QLabel {{background:transparent; border:0;}}
        QLabel#brand {{font:bold 18px "Segoe UI";}}
        QLabel#logo {{background:{self.accent}; color:{self.card}; border-radius:9px; font:bold 18px Consolas;}}
        QLabel#title {{font-size:20px; font-weight:bold;}}
        QLabel#section {{font-size:15px; font-weight:bold;}}
        QLabel#muted {{color:{self.muted}; font-size:12px;}}
        QLabel#number {{font:bold 23px "Segoe UI";}}
        QLabel#chip {{color:{self.accent}; background:{self.soft}; padding:4px 10px; border-radius:10px;}}
        QPushButton, QComboBox, QDoubleSpinBox, QLineEdit {{
            background:{self.card}; border:1px solid {self.line}; border-radius:7px; padding:6px 11px; }}
        QComboBox::drop-down {{border:none; width:20px;}}
        QComboBox QLineEdit {{padding:0; border:0}}
        QComboBox QAbstractItemView, QCalendarWidget QWidget, QToolTip {{
            background:{self.card}; color:{self.ink}; selection-background-color:{self.soft}; selection-color:{self.ink}; }}
        QToolTip {{border:1px solid {self.line}; padding:6px;}}
        QPushButton:hover, QComboBox:hover {{background:{self.soft}; color:{self.accent};}}
        QCalendarWidget QAbstractItemView:enabled {{selection-background-color:{self.accent};
            selection-color:{self.card};}}
        QPushButton#windowClose {{padding:2px; min-width:28px; font:19px "Segoe UI";}}
        QPushButton#windowClose:hover {{background:#b33853; color:white;}}
        QFrame#segments {{background:{self.bg}; border:1px solid {self.line}; border-radius:9px;}}
        QPushButton#seg, QPushButton#nav {{border:0; color:{self.muted}; background:transparent; padding:5px 12px; border-radius:6px;}}
        QPushButton#nav {{padding:8px 16px; font-weight:bold;}}
        QPushButton#seg:hover, QPushButton#nav:hover {{color:{self.accent};}}
        QPushButton#seg:checked {{background:{self.card}; color:{self.accent}; font-weight:bold;}}
        QPushButton#nav:checked {{background:{self.soft}; color:{self.accent};}}
        QTableWidget {{background:{self.card}; alternate-background-color:{self.bg}; border:1px solid {self.line};
            selection-background-color:{self.soft}; selection-color:{self.ink};}}
        QHeaderView::section {{background:{self.soft}; color:{self.accent}; padding:8px; border:none;}}
        """


def label(text, role='muted'):
    w = QLabel(text)
    w.setObjectName(role)
    return w


def card(padding=18):
    frame = QFrame()
    frame.setObjectName('card')
    box = QVBoxLayout(frame)
    box.setContentsMargins(padding, padding, padding, padding)
    box.setSpacing(10)
    return frame, box


class Spark(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(32)
        self.series = []

    def paintEvent(self, event):
        if not self.series:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        scale = 26 / (max(self.series) or 1)
        points = self.series if len(self.series) > 1 else self.series * 2
        for i, v in enumerate(points):
            x, y = i*(self.width()-2)/(len(points)-1)+1, 29-v*scale
            if i:
                mid = (x+last_x)/2
                path.cubicTo(mid, last_y, mid, y, x, y)
            else:
                path.moveTo(x, y)
            last_x, last_y = x, y
        color = QColor(self.color)
        p.setPen(QPen(color, 2))
        p.drawPath(path)
        path.lineTo(x, 32)
        path.lineTo(1, 32)
        gradient = QLinearGradient(0, 0, 0, 32)
        color.setAlpha(85)
        gradient.setColorAt(0, color)
        color.setAlpha(4)
        gradient.setColorAt(1, color)
        p.fillPath(path, gradient)


class Ring(QWidget):
    def __init__(self, grains):
        super().__init__()
        self.grains = grains
        self.chart_style = 'grains'
        self.setMinimumHeight(112)
        self.values = []

    def paintEvent(self, event):
        if not self.values:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        size = min(164, self.height()-16, self.width()-16)
        r = QRectF((self.width()-size)/2, (self.height()-size)/2, size, size)
        total = sum(self.values)
        if total:
            start = -90.0
            for index, (value, color) in enumerate(zip(self.values, self.skin.colors)):
                arc = value / total * 360
                if arc:
                    if self.chart_style == 'grains':
                        self.draw_grain_segment(p, r, start, arc, color, index)
                    else:
                        self.draw_segment(p, r, start, arc, color)
                start += arc
            if self.chart_style == 'grains':
                self.draw_glass_rims(p, r)
        else:
            p.setPen(QPen(QColor(self.skin.line), 14))
            p.drawEllipse(r.adjusted(8, 8, -8, -8))
        p.setPen(QColor(self.skin.ink))
        f = p.font()
        f.setPixelSize(20)
        f.setBold(True)
        p.setFont(f)
        inputs = sum(self.values[:3])
        p.drawText(r.translated(0,-8), Qt.AlignCenter, f'{self.values[1]/inputs:.1%}' if inputs else '—')
        f.setPixelSize(11)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(self.skin.muted))
        p.drawText(r.translated(0,13), Qt.AlignCenter, self.caption)

    def draw_grain_segment(self, painter, outer, start, arc, color, index):
        depth = min(20, outer.width() * .165)
        inner = outer.adjusted(depth, depth, -depth, -depth)
        sector = QPainterPath()
        sector.arcMoveTo(outer, -start)
        sector.arcTo(outer, -start, -arc)
        sector.arcTo(inner, -start - arc, arc)
        sector.closeSubpath()
        painter.save()
        painter.setClipPath(sector)
        self.grains.paint(painter, outer, color, QPointF(index * 9, index * 11))
        painter.restore()

    def draw_glass_rims(self, painter, outer):
        depth = min(20, outer.width() * .165)
        inner = outer.adjusted(depth, depth, -depth, -depth)
        edge = QLinearGradient(outer.topLeft(), outer.bottomRight())
        edge.setColorAt(0, QColor(239, 252, 255, 220))
        edge.setColorAt(.55, QColor(166, 205, 239, 65))
        edge.setColorAt(1, QColor(197, 228, 255, 177))
        painter.setPen(QPen(edge, 1.05))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(outer.adjusted(.5, .5, -.5, -.5))
        painter.drawEllipse(inner)

    def draw_segment(self, painter, bounds, start, arc, color):
        center = bounds.center()
        outer = bounds.width()/2
        depth = min(20, outer * .33)
        inner = outer - depth
        count = max(1, ceil(arc / 15))

        def point(radius, angle):
            angle = radians(angle)
            return center + QPointF(radius * cos(angle), radius * sin(angle))

        for index in range(count):
            a = start + arc * index / count
            b = start + arc * (index + 1) / count
            mid = (a + b) / 2
            crown = point(outer - depth * .40, mid)
            left, right = point(outer, a), point(outer, b)
            inside_left, inside_right = point(inner, a), point(inner, b)
            light = (1 + cos(radians(mid + 130))) / 2
            facet(painter, [left, right, crown], mix(color, '#fcfaff', .3 + light * .46))
            facet(painter, [right, inside_right, crown], mix(color, '#141637', .33 + light * .15))
            facet(painter, [inside_right, inside_left, crown], mix(color, '#536acd', .19))
            facet(painter, [inside_left, left, crown], mix(color, '#e6fcff', .09 + light * .34))
            if arc > 65 and index == count // 4:
                glint(painter, point(outer - 1, mid), 3.7)
