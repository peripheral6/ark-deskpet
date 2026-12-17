"""Local Codex usage charts."""
from datetime import date, timedelta
from math import ceil, log10, floor
from random import Random

from PySide6.QtCore import QDate, QLocale, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPolygonF,
    QTextCharFormat,
)
from PySide6.QtWidgets import (
    QCalendarWidget, QFrame, QHBoxLayout, QLabel, QPushButton,
    QToolTip, QVBoxLayout, QWidget,
)

from usage_metrics import add, summarize


from usage_skin import CrystalGrains, Spark, Ring, card, facet, glint, label, mix


HEATMAP_WEEKS = 53


class Heatmap(QWidget):
    def __init__(self, translate, select_day):
        super().__init__()
        self.t = translate
        self.select_day = select_day
        self.totals = {}
        self.today = date.today()
        self.selected = None
        self.cells = {}
        self.setFixedHeight(143)
        self.setMouseTracking(True)
        self.setAccessibleName(translate('用量热力图', 'Usage heatmap'))

    def set_data(self, totals, today, selected):
        if (totals, today, selected) != (self.totals, self.today, self.selected):
            self.totals, self.today, self.selected = totals, today, selected
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        font = painter.font()
        font.setPixelSize(11)
        painter.setFont(font)
        start = self.today - timedelta(days=self.today.weekday() + 7 * (HEATMAP_WEEKS - 1))
        step = (self.width() - 32) / HEATMAP_WEEKS
        size = min(12, step - 2)
        if size <= 0:
            return
        colors = [QColor(self.skin.line)] + [
            QColor(mix(self.skin.card, self.skin.colors[0], opacity))
            for opacity in (.28, .48, .72, 1)
        ]
        peak = max(self.totals.values(), default=0)
        locale = QLocale(self.t('zh_CN', 'en_US'))
        self.cells.clear()
        painter.setPen(QColor(self.skin.muted))
        for row, caption in [(0, self.t('一', 'Mon')), (2, self.t('三', 'Wed')),
                             (4, self.t('五', 'Fri')), (6, self.t('日', 'Sun'))]:
            painter.drawText(QRectF(0, 21 + row * 14, 30, 12), Qt.AlignVCenter, caption)
        last_month_x = -60
        for week in range(HEATMAP_WEEKS):
            x = 32 + week * step
            monday = start + timedelta(weeks=week)
            if (week == 0 or monday.day <= 7) and x - last_month_x >= 38 and x < self.width() - 28:
                painter.setPen(QColor(self.skin.muted))
                painter.drawText(QPointF(x, 13), locale.monthName(monday.month, QLocale.ShortFormat))
                last_month_x = x
            for row in range(7):
                day = monday + timedelta(days=row)
                if day > self.today:
                    break
                cell = QRectF(x, 21 + row * 14, size, 12)
                self.cells[day] = cell
                count = self.totals.get(day.isoformat(), 0)
                level = min(4, ceil(4 * (count / peak) ** .5)) if count and peak else 0
                painter.setPen(QPen(QColor(self.skin.ink), 1.4) if day == self.selected else Qt.NoPen)
                painter.setBrush(colors[level])
                painter.drawRoundedRect(cell, 2, 2)
        legend_x = self.width() - 160
        for index, color in enumerate(colors):
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(legend_x + 36 + index * 15, 125, 11, 11), 2, 2)
        painter.setPen(QColor(self.skin.muted))
        painter.drawText(QPointF(legend_x, 135), self.t('较少', 'Less'))
        painter.drawText(QPointF(legend_x + 116, 135), self.t('较多', 'More'))

    def mouseMoveEvent(self, event):
        for day, rect in self.cells.items():
            if rect.contains(event.position()):
                count = self.totals.get(day.isoformat())
                detail = f'{count:,} Tokens' if count is not None else self.t('暂无记录', 'No records')
                self.setCursor(Qt.PointingHandCursor)
                QToolTip.showText(event.globalPosition().toPoint(), f'{day.isoformat()}\n{detail}', self)
                return
        self.leaveEvent(event)

    def leaveEvent(self, event):
        self.unsetCursor()
        QToolTip.hideText()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            for day, rect in self.cells.items():
                if rect.contains(event.position()):
                    QToolTip.hideText()
                    self.select_day(day)
                    return


class Segments(QFrame):
    def __init__(self, options, initial, callback):
        super().__init__()
        self.setObjectName('segments')
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(2)
        self.options = options
        self.index = initial
        self.callback = callback
        for i, (title, _) in enumerate(options):
            button = QPushButton(title)
            button.setObjectName('seg')
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setChecked(i == initial)
            button.clicked.connect(lambda _, n=i: self.setCurrentIndex(n))
            row.addWidget(button)

    def setCurrentIndex(self, index):
        self.index = index
        self.layout().itemAt(index).widget().setChecked(True)
        self.callback()

    def currentData(self):
        return self.options[self.index][1]


class Bars(QWidget):
    def __init__(self, select_day, grains):
        super().__init__()
        self.select_day = select_day
        self.points = []
        self.paths = []
        self.hovered = None
        self.grains = grains
        self.chart_style = 'grains'
        self.setMinimumHeight(196)
        self.setMouseTracking(True)

    def set_series(self, points, dollars):
        if (points, dollars) == (self.points, getattr(self, 'dollars', None)):
            return
        self.points, self.dollars = points, dollars
        self.hovered = None
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        font = p.font()
        font.setPixelSize(11)
        p.setFont(font)
        if not self.points:
            self.paths = []
            return
        if not any(sum(point[2]) for point in self.points):
            self.paths = []
            p.setPen(QColor(self.skin.muted))
            p.drawText(self.rect(), Qt.AlignCenter, self.empty)
            return
        x, top, bottom = 58, 15, self.height() - 27
        right = self.width() - 18
        peak = max(sum(point[2]) for point in self.points)
        ceiling = max(1e-6 if self.dollars else 1, peak)
        unit = 10**floor(log10(ceiling/4))
        ceiling = max(0 if self.dollars else 4, 4*unit*ceil(ceiling/(4*unit)))
        for step in range(5):
            y = bottom - (bottom - top) * step / 4
            grid = QPen(QColor(self.skin.line))
            grid.setStyle(Qt.DotLine if step else Qt.SolidLine)
            p.setPen(grid)
            p.drawLine(QPointF(x, y), QPointF(right, y))
            p.setPen(QColor(self.skin.muted))
            value = ceiling * step / 4
            label = f'${value:.3g}' if self.dollars else f'{value / 1e6:.1f}M' if value >= 1e6 else f'{value / 1000:.1f}K' if value >= 1000 else f'{value:.0f}'
            p.drawText(QRectF(3, y - 8, 55, 16), Qt.AlignRight | Qt.AlignVCenter, label)
        width = (right - x) / len(self.points)
        self.paths = []
        for i, (_, label, values, _) in enumerate(self.points):
            slot = QRectF(x + i * width, top, width, bottom - top)
            self.paths.append(slot)
            if i == self.hovered:
                p.fillRect(slot, QColor(self.skin.soft))
            layers = [(value, self.skin.colors[2 if self.dollars else j])
                      for j, value in enumerate(values) if value > 0]
            if layers:
                height = (bottom - top) * sum(values) / ceiling
                body_width = min(44, width * .68)
                body = QRectF(slot.center().x() - body_width / 2, bottom - height, body_width, height)
                self.draw_bar(p, body, layers, i)
            if i % ceil(len(self.points) / max(1, int((right-x)/48))) == 0:
                p.setPen(QColor(self.skin.muted))
                p.drawText(QRectF(slot.center().x() - 25, bottom + 5, 50, 16), Qt.AlignCenter, label)

    def draw_bar(self, painter, body, layers, index):
        use_grains = self.chart_style == 'grains'
        radius = min(5, body.width() / 4, body.height() / 2)
        if use_grains:
            outline = QPainterPath()
            outline.addRoundedRect(body, radius, radius)
            painter.save()
            painter.setClipPath(outline)

        total = sum(value for value, _ in layers)
        y = body.bottom()
        for layer, (value, color) in enumerate(layers):
            height = body.height() * value / total
            section = QRectF(body.left(), y - height, body.width(), height)
            if use_grains:
                offset = QPointF((index * 17) % self.grains.SIZE, (index * 11) % self.grains.SIZE)
                self.grains.paint(painter, section, color, offset)
            else:
                self.draw_prism(painter, section, color, index, layer)
            y -= height

        if use_grains:
            self.draw_glass(painter, body, radius)
            painter.restore()

    def draw_glass(self, painter, body, radius):
        if body.height() >= 6:
            glass = QLinearGradient(body.topLeft(), body.topRight())
            for stop, tint in [
                (0, QColor(208, 235, 255, 48)), (.08, QColor(247, 253, 255, 138)),
                (.16, QColor(226, 242, 255, 47)), (.30, QColor(231, 247, 255, 0)),
                (.69, QColor(10, 27, 56, 0)), (.85, QColor(10, 27, 56, 40)),
                (.96, QColor(204, 225, 255, 83)), (1, QColor(208, 236, 255, 29)),
            ]:
                glass.setColorAt(stop, tint)
            painter.fillRect(body, glass)
            painter.setPen(QPen(QColor(239, 250, 255, 189), .9))
            rim = body.adjusted(.7, .55, -.7, -.55)
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(rim, radius, radius)
            if body.width() >= 12 and body.height() >= 12:
                painter.setPen(QPen(QColor(234, 247, 255, 142), .8))
                inset = body.width() * .17
                lip = QRectF(body.left() + inset, body.top() + 1.2, body.width() - 2 * inset, 2.7)
                painter.drawArc(lip, 0, -180 * 16)

    def draw_prism(self, painter, rect, color, index, layer):
        random = Random(index * 131 + layer * 29)
        left, right, top, bottom = rect.left(), rect.right(), rect.top(), rect.bottom()
        width, height = rect.width(), rect.height()
        bevel = min(width * random.uniform(.19, .31), height * .29, 9)
        vertices = [
            QPointF(left + bevel, top), QPointF(right - bevel, top),
            QPointF(right, top + bevel), QPointF(right, bottom - bevel),
            QPointF(right - bevel, bottom), QPointF(left + bevel, bottom),
            QPointF(left, bottom - bevel), QPointF(left, top + bevel),
        ]
        outline = QPainterPath()
        outline.addPolygon(QPolygonF(vertices))
        outline.closeSubpath()
        light_on_left = index % 2 == 0
        tint = QLinearGradient(rect.topLeft() if light_on_left else rect.topRight(),
                               rect.bottomRight() if light_on_left else rect.bottomLeft())
        tint.setColorAt(0, QColor(mix(color, '#f9fcff', .64)))
        tint.setColorAt(random.uniform(.29, .56), QColor(color))
        tint.setColorAt(1, QColor(mix(color, '#222452', .51)))
        painter.fillPath(outline, tint)
        if height < 7:
            return

        crown = QPointF(left + width * random.uniform(.26, .74), top + height * random.uniform(.12, .35))
        keel = QPointF(left + width * random.uniform(.28, .73), top + height * random.uniform(.56, .83))
        painter.save()
        painter.setClipPath(outline)
        facet(painter, [vertices[7], vertices[0], vertices[1], vertices[2], crown],
              QColor(245, 252, 255, 150))
        facet(painter, [vertices[7], crown, keel, vertices[6]],
              QColor(225, 250, 255, 85) if light_on_left else QColor(22, 22, 72, 75))
        facet(painter, [vertices[2], crown, keel, vertices[3]],
              QColor(22, 22, 72, 75) if light_on_left else QColor(224, 247, 255, 90))
        facet(painter, [keel, vertices[3], vertices[4], vertices[5], vertices[6]],
              QColor(171, 204, 255, 78))
        if height > 21:
            fracture = QPointF(left + width * random.uniform(.18, .82), top + height * random.uniform(.34, .67))
            tip = vertices[2] if light_on_left else vertices[7]
            facet(painter, [crown, fracture, tip], QColor(236, 252, 255, 68))
            facet(painter, [keel, fracture, tip], QColor(49, 54, 141, 43))
        painter.setPen(QPen(QColor(249, 254, 255, 167), .7))
        painter.drawLine(crown, keel)
        painter.restore()
        if self.hovered == index and width > 12 and height > 20:
            glint(painter, vertices[0] if light_on_left else vertices[1], 4)


    def mouseMoveEvent(self, event):
        for i, slot in enumerate(self.paths):
            if slot.contains(event.position()):
                if self.hovered != i:
                    self.hovered = i
                    self.update()
                    QToolTip.showText(event.globalPosition().toPoint(), self.points[i][3], self)
                return
        self.leaveEvent(event)

    def leaveEvent(self, event):
        self.hovered = None
        QToolTip.hideText()
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            for slot, (day, *_rest) in zip(self.paths, self.points):
                if day and slot.contains(event.position()):
                    self.select_day(day)
                    break


class UsageTrends(QWidget):
    day_selected = Signal()

    def __init__(self, owner, words):
        super().__init__()
        self.setObjectName('page')
        self.owner = owner
        t = self.t = lambda cn, en: words(owner, cn, en)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 15)
        layout.setSpacing(14)
        tools = QHBoxLayout()
        tools.addWidget(label(t('用量概览', 'Usage overview'), 'title'))
        tools.addSpacing(6)
        self.activity = label('', 'chip')
        tools.addWidget(self.activity)
        tools.addStretch()
        self.period = Segments([(t('按小时', 'Hourly'), 0), (t('近 7 天', '7 days'), 7),
                                (t('近 30 天', '30 days'), 30)], 1, self.refresh)
        self.selected_day = None
        self.date_button = QPushButton()
        self.date_button.setAccessibleName(t('选择日期', 'Choose date'))
        self.date_button.setCheckable(True)
        tools.addWidget(self.date_button)
        tools.addWidget(self.period)
        layout.addLayout(tools)

        self.calendar_panel, calendar_box = card(10)
        self.calendar_panel.setMaximumWidth(365)
        self.calendar = QCalendarWidget()
        self.calendar.setLocale(QLocale(t('zh_CN', 'en_US')))
        self.calendar.setFirstDayOfWeek(Qt.Monday)
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.calendar.setNavigationBarVisible(False)
        months = QHBoxLayout()
        self.prev_month = QPushButton('‹')
        self.prev_month.setAccessibleName(t('上个月', 'Previous month'))
        self.prev_month.clicked.connect(self.calendar.showPreviousMonth)
        months.addWidget(self.prev_month)
        self.calendar_heading = label('', 'section')
        self.calendar_heading.setAlignment(Qt.AlignCenter)
        months.addWidget(self.calendar_heading, 1)
        self.next_month = QPushButton('›')
        self.next_month.setAccessibleName(t('下个月', 'Next month'))
        self.next_month.clicked.connect(self.calendar.showNextMonth)
        months.addWidget(self.next_month)
        calendar_box.addLayout(months)
        self.calendar.currentPageChanged.connect(self.update_calendar_heading)
        self.calendar.clicked.connect(lambda day: self.show_day(day.toPython()))
        self.calendar.activated.connect(lambda day: self.show_day(day.toPython()))
        calendar_box.addWidget(self.calendar)
        self.calendar_panel.hide()
        layout.addWidget(self.calendar_panel, 0, Qt.AlignRight)
        self.date_button.toggled.connect(self.toggle_calendar)
        self.update_date_button()
        self.update_calendar_heading(self.calendar.yearShown(), self.calendar.monthShown())

        grid = QHBoxLayout()
        grid.setSpacing(12)
        self.stats = []
        for title in [t('总用量','Total tokens'), t('输入 Tokens','Input tokens'),
                      t('输出 Tokens','Output tokens'), t('API 估算费用','API estimate')]:
            frame, box = card(14)
            box.setSpacing(2)
            name, value, spark = label(title), label('—','number'), Spark()
            box.addWidget(name)
            box.addWidget(value)
            box.addWidget(spark)
            grid.addWidget(frame,1)
            self.stats.append((name,value,spark))
        layout.addLayout(grid)
        panel, box = card(14)
        row = QHBoxLayout()
        row.addWidget(label(t('用量热力图', 'Usage heatmap'), 'section'))
        row.addStretch()
        row.addWidget(label(t('近 53 周 · 点击日期查看详情', '53 weeks · Click a day to drill down')))
        box.addLayout(row)
        self.heatmap = Heatmap(t, self.show_day)
        box.addWidget(self.heatmap)
        layout.addWidget(panel)
        style_row = QHBoxLayout()
        style_row.addStretch()
        style_row.addWidget(label(t('图表样式', 'Chart style')))
        styles = [(t('碎钻', 'Diamond grains'), 'grains'), (t('大切面', 'Faceted crystals'), 'facets')]
        initial_style = owner.settings.get('usage_chart_style', 'grains')
        self.style_choice = Segments(styles, int(initial_style == 'facets'), self.change_chart_style)
        style_row.addWidget(self.style_choice)
        layout.addLayout(style_row)

        grains = CrystalGrains()
        split = QHBoxLayout()
        split.setSpacing(14)
        panel, box = card()
        row = QHBoxLayout()
        row.addWidget(label(t('用量趋势', 'Usage trends'), 'section'))
        self.chart_date = label('', 'chip')
        self.chart_date.hide()
        row.addWidget(self.chart_date)
        row.addStretch()
        self.metric_choice = Segments([('Tokens', False), (t('费用', 'Cost'), True)], 0, self.refresh)
        row.addWidget(self.metric_choice)
        box.addLayout(row)
        self.legend = label('')
        box.addWidget(self.legend)
        self.chart = Bars(self.show_day, grains)
        self.chart.chart_style = self.style_choice.currentData()
        box.addWidget(self.chart,1)
        self.chart_note = label('')
        self.chart_note.setWordWrap(True)
        box.addWidget(self.chart_note)
        split.addWidget(panel,1)
        panel, box = card()
        panel.setMinimumWidth(252)
        box.addWidget(label(t('Token 构成', 'Token breakdown'), 'section'))
        self.ring = Ring(grains)
        self.ring.chart_style = self.style_choice.currentData()
        self.ring.caption = t('缓存命中率', 'Cache hit rate')
        box.addWidget(self.ring,1)
        self.details = []
        for i in range(4):
            row = QHBoxLayout()
            key, value = label(''), QLabel()
            row.addWidget(key)
            row.addStretch()
            row.addWidget(value)
            box.addLayout(row)
            self.details.append((key,value))
        split.addWidget(panel)
        layout.addLayout(split,1)
        self.notice = label('')
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)

    def toggle_calendar(self, opened):
        if opened:
            self.calendar.setSelectedDate(QDate(self.selected_day or date.today()))
            self.calendar.showSelectedDate()
        self.calendar_panel.setVisible(opened)
        self.update_date_button()

    def update_calendar_heading(self, year, month):
        shown = QDate(year, month, 1)
        heading = self.calendar.locale().toString(shown, self.t('yyyy年M月', 'MMMM yyyy'))
        self.calendar_heading.setText(heading)
        self.prev_month.setEnabled(shown > self.calendar.minimumDate())
        self.next_month.setEnabled(shown.addMonths(1) <= self.calendar.maximumDate())

    def style_calendar(self, skin):
        palette = self.calendar.palette()
        palette.setColor(QPalette.Base, QColor(skin.card))
        palette.setColor(QPalette.AlternateBase, QColor(skin.bg))
        palette.setColor(QPalette.Text, QColor(skin.ink))
        palette.setColor(QPalette.Disabled, QPalette.Text, QColor(mix(skin.card, skin.muted, .57)))
        self.calendar.setPalette(palette)
        header = QTextCharFormat()
        header.setBackground(QColor(skin.soft))
        header.setForeground(QColor(skin.accent))
        self.calendar.setHeaderTextFormat(header)
        weekend = QTextCharFormat()
        self.calendar.setWeekdayTextFormat(Qt.Saturday, weekend)
        self.calendar.setWeekdayTextFormat(Qt.Sunday, weekend)

    def update_date_button(self):
        arrow = '−' if self.date_button.isChecked() else '+'
        caption = self.t('选日期', 'Choose date')
        if self.period.currentData() == 0:
            caption = (self.selected_day or date.today()).isoformat()
        self.date_button.setText(f'{caption}  {arrow}')

    def change_chart_style(self):
        style = self.style_choice.currentData()
        if style == self.chart.chart_style:
            return
        self.owner.settings['usage_chart_style'] = style
        self.owner.save_position()
        for chart in (self.chart, self.ring):
            chart.chart_style = style
            chart.update()

    def show_day(self, day):
        self.selected_day = day
        self.date_button.setChecked(False)
        self.period.setCurrentIndex(0)
        self.day_selected.emit()

    def refresh(self, *_):
        today = date.today()
        start = today - timedelta(days=today.weekday() + 7 * (HEATMAP_WEEKS - 1))
        if self.calendar.minimumDate() != QDate(start) or self.calendar.maximumDate() != QDate(today):
            self.calendar.setDateRange(QDate(start), QDate(today))
            self.update_calendar_heading(self.calendar.yearShown(), self.calendar.monthShown())
        if self.selected_day is not None:
            self.selected_day = max(start, min(today, self.selected_day))
        self.update_date_button()
        days = self.period.currentData()
        dollars = self.metric_choice.currentData()
        selected = self.selected_day or today
        selected_key = selected.isoformat()
        self.chart_date.setText(selected_key)
        self.chart_date.setVisible(not days)
        records = [task.get('usage', {}) for task in self.owner.latest_status.get('tasks', [])]
        recent = [(today - timedelta(days=i)).isoformat() for i in reversed(range(days))]
        daily = dict.fromkeys(recent or [selected_key])
        start_key, today_key = start.isoformat(), today.isoformat()
        totals = {}
        hours = {f'{selected_key}T{i:02d}': {} for i in range(24)}
        for record in records:
            for key, amounts in record.get('days', {}).items():
                if start_key <= key <= today_key:
                    count = sum(v['input_tokens'] + v['output_tokens'] for v in amounts.values())
                    totals[key] = totals.get(key, 0) + count
                if key in daily:
                    if daily[key] is None:
                        daily[key] = {}
                    for model, count in amounts.items():
                        add(daily[key], model, count)
            if not days:
                for hour, bucket in hours.items():
                    for model, count in record.get('hours', {}).get(hour, {}).items():
                        add(bucket, model, count)
        self.heatmap.set_data(totals, today, None if days else selected)
        historical = selected < today - timedelta(days=29)
        daily_only = not days and (historical or (daily[selected_key] and not any(hours.values())))
        buckets = daily if days or daily_only else hours
        self.chart_note.setText(self.t('该日期仅显示日汇总', 'Daily total only for this date') if daily_only else '')
        self.chart_note.setVisible(bool(daily_only))
        prices = self.owner.settings.get('usage_prices', {})
        total_cost, missing, points = 0.0, set(), []
        series = [[], [], [], []]
        parts = [0]*4
        priced = False
        for key, bucket in buckets.items():
            data = summarize(bucket or {}, prices)
            cost = data['cost_usd']
            if cost is not None:
                total_cost += cost
                priced = True
            missing.update(data['unpriced'])
            output = data['output_tokens']
            reads, writes = data['cached_input_tokens'], data['cache_write_input_tokens']
            axis_label = key[5:] if days or daily_only else key[-2:]
            cost_text = f'${cost:,.4f}' if cost is not None else '—'
            timestamp = key.replace('T', ' ') + (':00' if not days and not daily_only else '')
            fresh = data['input_tokens'] - reads - writes
            for i, v in enumerate((fresh, reads, writes, output)):
                parts[i] += v
            for seq, v in zip(series, (data['total_tokens'], data['input_tokens'], output, cost or 0)):
                seq.append(v)
            breakdown = self.t(f'未缓存 {fresh:,} · 缓存读取 {reads:,}\n缓存写入 {writes:,} · 输出 {output:,}',
                               f'Fresh {fresh:,} · Cache read {reads:,}\nCache write {writes:,} · Output {output:,}')
            detail = f'{timestamp}\n{data["total_tokens"]:,} Tokens\n{breakdown}\n{self.t("API 参考估算", "API estimate")}: {cost_text}'
            if data['unpriced']:
                detail += '\n' + self.t('有模型缺价', 'Some model rates missing')
            values = (cost or 0,) if dollars else (fresh, reads, writes, output)
            points.append((date.fromisoformat(key) if days else None, axis_label, values, detail))
        self.chart.empty = (self.t('暂无可估算费用', 'No cost to display') if dollars else
                            self.t('所选时段暂无用量', 'No usage in this period'))
        self.chart.set_series(points, dollars)
        self.chart.setCursor(Qt.PointingHandCursor if days else Qt.ArrowCursor)
        count = sum(bool(task.get('active')) for task in self.owner.latest_status.get('tasks', []))
        self.activity.setText(self.t(f'{count} 项运行中', f'{count} running'))
        amounts = [f'{sum(seq):,}' for seq in series[:3]] + [f'${total_cost:,.4f}' if priced else '—']
        self.stats[-1][0].setText(self.t('已定价小计', 'Priced subtotal') if missing else self.t('API 估算费用', 'API estimate'))
        for (name, value, spark), seq, text, idx in zip(self.stats, series, amounts, (0,1,3,2)):
            value.setText(text)
            value.setStyleSheet('font-size:17px;' if len(text)>12 else '')
            spark.color = self.skin.colors[idx]
            spark.series = seq if idx != 2 or priced else []
            spark.update()
        self.ring.values = parts
        self.ring.update()
        names = [self.t('未缓存输入', 'Fresh input'), self.t('缓存读取', 'Cache read'),
                 self.t('缓存写入', 'Cache write'), self.t('输出', 'Output')]
        keys = [f'<span style="color:{c}">●</span> &nbsp;{n}' for c,n in zip(self.skin.colors,names)]
        for (key, value), title, amount in zip(self.details, keys, parts):
            key.setText(title)
            value.setText(f'{amount:,}')
        self.legend.setText(f'<span style="color:{self.skin.colors[2]}">●</span> USD' if dollars else '&nbsp; &nbsp; '.join(keys))
        notes = [self.t('本机时区 · 仅本地 Codex 日志 · API 费用估算', 'Local time · Local Codex logs · API cost estimate')]
        if days:
            notes.append(self.t('点击日柱查看小时分布', 'Click a day to see hourly usage'))
        if self.owner.latest_status.get('loading'):
            notes.append(self.t('正在补建历史索引，当前数字不完整', 'Indexing history; figures are incomplete'))
        elif any(not record.get('complete', True) for record in records):
            notes.append(self.t('部分日志用量无法归属', 'Some log usage could not be attributed'))
        if missing:
            notes.append(self.t('有模型缺价', 'Some model rates missing'))
        self.notice.setText('  ·  '.join(notes))
