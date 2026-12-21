"""黄历面板：侧栏第一个页签，展示选中日期的完整黄历详情与月度台历底图。"""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import almanac, monthly_image, theme
from .lunar import lunar_full, weekday_cn


def _current_jieqi(date: dt.date) -> str:
    """当前所处节气：当天节气优先，其次当月最近已过节气，再次上月末节气。"""
    today = almanac.jieqi_of(date)
    if today:
        return today
    rows = almanac.month_jieqi(date.year, date.month)
    current = ""
    for day, name in rows:
        if day <= date.day:
            current = name
        else:
            break
    if current:
        return current
    prev = date.replace(day=1) - dt.timedelta(days=1)
    prev_rows = almanac.month_jieqi(prev.year, prev.month)
    return prev_rows[-1][1] if prev_rows else ""


def _cn_year(year: int) -> str:
    """公元年份转汉字：2026 -> 二〇二六。"""
    digits = "〇一二三四五六七八九"
    return "".join(digits[int(ch)] for ch in str(year))


def _jieqi_span(date: dt.date) -> tuple[str, str]:
    """当前节气所在区间的起止日期文本，如 ('12月7日', '12月22日')。

    以当月及前后各一个月的节气表定位「不晚于当天的最近节气」，
    终点取下一个节气当天（与目标图例一致）。
    """
    points: list[tuple[dt.date, str]] = []
    for offset in (-1, 0, 1):
        year, month = date.year, date.month + offset
        if month < 1:
            year, month = year - 1, 12
        elif month > 12:
            year, month = year + 1, 1
        try:
            for day, name in almanac.month_jieqi(year, month):
                points.append((dt.date(year, month, day), name))
        except Exception:  # noqa: BLE001 - 节气异常不应影响排版
            continue
    points.sort(key=lambda item: item[0])
    idx = -1
    for i, (day, _name) in enumerate(points):
        if day <= date:
            idx = i
        else:
            break
    if idx < 0:
        return "", ""
    start = points[idx][0]
    end = points[idx + 1][0] if idx + 1 < len(points) else None
    return (f"{start.month}月{start.day}日",
            f"{end.month}月{end.day}日" if end else "")


class _MonthlyCard(QLabel):
    """台历卡片：宣纸底 + 整幅山水 + 双层线性遮罩 + 深墨衬线排版。

    图层自下而上：宣纸底 → 整幅山水（70% 透明）→ 线性淡入遮罩（左 215→右 0）
    → 中间薄纱遮罩（左 130→右 90，突出文字）→ 深墨宋体文字。
    两段遮罩均为纯线性、无分段转折，背景既有图案又不大幅遮挡文字。
    字号与颜色为固定设计，不随深浅主题变化，以保证宣纸质感一致；
    叠加层为运行时绘制，日期与天气变化可同步更新。
    """

    # 宣纸与墨色，固定不随主题变化
    PAPER = QColor(239, 232, 217)
    INK = QColor(44, 40, 36)
    INK_SOFT = QColor(112, 104, 94)
    VERMILION = QColor(166, 64, 48)
    RULE = QColor(158, 150, 136)
    # 复古雕版宋体优先（华文中宋最接近康熙字典体观感），逐层回退保证跨平台可用
    SERIF = ["华文中宋", "STZhongsong", "SimSun", "STSong",
             "Source Han Serif SC", "Noto Serif CJK SC", "Songti SC", "serif"]

    def __init__(self) -> None:
        super().__init__()
        self._source: QPixmap | None = None
        self._date: dt.date | None = None
        self._lunar = ""
        self._ganzhi = ""
        self._jieqi = ""
        self._weather: dict | None = None
        self._lunar_month = ""
        self._lunar_day = ""
        self._year_line = ""
        self.setMinimumHeight(300)

    def set_source(self, pix: QPixmap | None) -> None:
        self._source = pix
        self.update()

    def set_info(self, date: dt.date, lunar: str, ganzhi: str,
                 jieqi: str, weather: dict | None) -> None:
        self._date = date
        self._lunar = lunar
        self._ganzhi = ganzhi
        self._jieqi = jieqi
        self._weather = weather

        # 拆出农历月 / 日，便于「农历　冬月 初八」的留白排版
        compact = lunar.replace("农历", "").replace(" ", "")
        self._lunar_month = compact[:-2] if len(compact) > 2 else compact
        self._lunar_day = compact[-2:] if len(compact) > 2 else ""

        parts = ganzhi.split()
        gz_year = parts[0].replace("年", "") if parts else ""
        # 日柱（如「甲子日」）并入首行「马年」之后，不再单列页脚
        gz_day = parts[2] if len(parts) > 2 else ""
        info = almanac.get(date) or {}
        zodiac = str(info.get("zodiac", ""))
        head = f"{gz_year}{zodiac}年"
        if gz_day:
            head += f"　{gz_day}"
        self._year_line = f"公元{_cn_year(date.year)}年　{head}"
        self.update()

    @classmethod
    def _font(cls, px: int, bold: bool = False) -> QFont:
        font = QFont()
        font.setFamilies(cls.SERIF)
        font.setPixelSize(max(8, int(px)))
        font.setBold(bold)
        return font

    @staticmethod
    def _cover(source: QPixmap, tw: int, th: int) -> QPixmap:
        """裁剪缩放：等比铺满目标区域并居中裁切，避免画面拉伸变形。"""
        ratio = max(tw / max(source.width(), 1), th / max(source.height(), 1))
        tmp = source.scaled(max(1, int(source.width() * ratio)),
                            max(1, int(source.height() * ratio)),
                            Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        rx = max(0, (tmp.width() - tw) // 2)
        ry = max(0, (tmp.height() - th) // 2)
        return tmp.copy(rx, ry, min(tw, tmp.width() - rx), min(th, tmp.height() - ry))

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()

        # 宣纸底
        p.fillRect(self.rect(), self.PAPER)

        has_source = self._source is not None and not self._source.isNull()
        if has_source:
            # 图层自下而上：宣纸底 → 整幅山水（70% 透明）→ 线性淡入遮罩
            # → 中间薄纱遮罩（突出文字）→ 深墨文字。两段遮罩均为纯线性、无分段转折。
            p.setOpacity(0.70)
            p.drawPixmap(0, 0, self._cover(self._source, w, h))
            p.setOpacity(1.0)

            # 第一层：从左到右线性淡入，左浓 215 → 右 0，背景自然渗入右侧画面
            fade = QLinearGradient(0, 0, w, 0)
            dense = QColor(self.PAPER)
            dense.setAlpha(215)
            clear = QColor(self.PAPER)
            clear.setAlpha(0)
            fade.setColorAt(0.0, dense)
            fade.setColorAt(1.0, clear)
            p.fillRect(QRect(0, 0, w, h), fade)

            # 第二层（中间层）：全幅线性薄纱，左浓 130 → 右 90，
            # 使最上层文字从图案中浮出，同时保留右侧山水可辨
            veil = QLinearGradient(0, 0, w, 0)
            v_left = QColor(self.PAPER)
            v_left.setAlpha(130)
            v_right = QColor(self.PAPER)
            v_right.setAlpha(90)
            veil.setColorAt(0.0, v_left)
            veil.setColorAt(1.0, v_right)
            p.fillRect(QRect(0, 0, w, h), veil)
        else:
            p.setPen(self.INK_SOFT)
            p.setFont(self._font(max(11, int(w * 0.055))))
            p.drawText(self.rect(), Qt.AlignCenter, "未找到当月台历底图")
            return

        date = self._date or dt.date.today()
        pad = max(10, int(w * 0.055))
        text_w = int(w * 0.84)

        # 字号按宽度设定基准，再按可用高度整体收缩，确保所有行在面板内完整显示
        def sizes(k: float) -> dict[str, int]:
            return {
                "head": max(9, int(w * 0.046 * k)),   # 首行含「甲子日」，略小
                "big": max(18, int(w * 0.245 * k)),
                "unit": max(10, int(w * 0.072 * k)),
                "week": max(10, int(w * 0.076 * k)),
                "row": max(9, int(w * 0.066 * k)),
            }

        def required_height(k: float) -> int:
            s = sizes(k)
            fh_head = QFontMetrics(self._font(s["head"])).height()
            fh_big = QFontMetrics(self._font(s["big"], bold=True)).height()
            fh_week = QFontMetrics(self._font(s["week"])).height()
            fh_row = QFontMetrics(self._font(s["row"])).height()
            total = pad + fh_head + 4          # 首行
            total += 3 + max(6, int(10 * k))   # 分隔线一
            total += 2 * (fh_big + 2)          # 月 / 日两行
            total += fh_week + 4               # 星期
            total += 3 + max(6, int(10 * k))   # 分隔线二
            total += fh_row + 4                # 农历
            if self._jieqi:
                total += fh_row + 1            # 节气
            if self._weather:
                total += fh_row + 1            # 天气
            return total + pad                 # 底部留白

        k = 1.0
        need = required_height(k)
        if need > h:
            k = max(0.55, (h - 2) / max(need, 1))
        s = sizes(k)
        rule_gap = max(6, int(10 * k))

        y = pad

        def draw(text: str, font: QFont, color: QColor,
                 gap: int = 3, align: int = Qt.AlignLeft | Qt.AlignVCenter,
                 width: int | None = None) -> None:
            nonlocal y
            if not text:
                return
            avail = text_w if width is None else width
            p.setFont(font)
            p.setPen(color)
            height = QFontMetrics(font).height() + gap
            elided = QFontMetrics(font).elidedText(text, Qt.ElideRight, avail)
            p.drawText(QRect(pad, y, avail, height), align, elided)
            y += height

        rule_w = int(w * 0.60)

        def rule(height: int | None = None) -> None:
            nonlocal y
            height = rule_gap if height is None else height
            y += 3
            p.setPen(QPen(self.RULE, 1))
            p.drawLine(pad, y, pad + rule_w, y)
            y += height

        # 公元纪年 + 干支生肖（含日柱），用整幅宽度完整显示
        draw(self._year_line, self._font(s["head"]), self.INK,
             gap=4, width=w - 2 * pad)
        rule()

        # 大号月 / 日：数字与单位同排，单位略小
        for number, unit in ((str(date.month), "月"), (str(date.day), "日")):
            f_big = self._font(s["big"], bold=True)
            num_w = QFontMetrics(f_big).horizontalAdvance(number) + 4
            row_h = QFontMetrics(f_big).height() + 2
            p.setFont(f_big)
            p.setPen(self.INK)
            p.drawText(QRect(pad, y, num_w, row_h), Qt.AlignLeft | Qt.AlignVCenter, number)
            p.setFont(self._font(s["unit"]))
            p.setPen(self.INK)
            p.drawText(QRect(pad + num_w, y, text_w - num_w, row_h),
                       Qt.AlignLeft | Qt.AlignVCenter, unit)
            y += row_h

        draw(weekday_cn(date), self._font(s["week"]), self.INK, gap=4)
        rule()

        # 农历
        lunar_line = "农历"
        if self._lunar_month:
            lunar_line += "　" + self._lunar_month
        if self._lunar_day:
            lunar_line += " " + self._lunar_day
        draw(lunar_line, self._font(s["row"]), self.INK, gap=4)

        # 节气（朱砂）；区间、天气详情、干支页脚按需求不再单独叠加
        if self._jieqi:
            draw("节气　" + self._jieqi, self._font(s["row"]), self.VERMILION, gap=1)

        # 天气：仅城市 / 现象 / 当前温度一行
        if self._weather:
            name = str(self._weather.get("name", ""))
            text = str(self._weather.get("text", ""))
            temp = self._weather.get("temp")
            main = "　".join(s for s in (name, text) if s)
            if temp is not None:
                main += f"　{temp:.1f}℃"
            draw(main, self._font(s["row"]), self.INK, gap=1)


class AlmanacPanel(QScrollArea):
    """只读黄历详情；由主窗口在选中日期变化时调用 set_date()。"""

    def __init__(self, parent: QWidget | None = None,
                 cell_toggle=None, initial: bool = False,
                 monthly_store: monthly_image.MonthlyImageStore | None = None) -> None:
        super().__init__(parent)
        self._cell_toggle = cell_toggle
        self._monthly = monthly_store
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._date: dt.date | None = None
        self._month_shown: int | None = None
        self._weather: dict | None = None
        inner = QWidget()
        inner.setObjectName("AlmanacInner")
        self.setWidget(inner)
        v = QVBoxLayout(inner)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        if cell_toggle is not None:
            self.chk_cell = QCheckBox("在日历格子中显示干支")
            self.chk_cell.setObjectName("AlmanacToggle")
            self.chk_cell.setChecked(bool(initial))
            self.chk_cell.toggled.connect(self._on_cell_toggle)
            v.addWidget(self.chk_cell)

        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("AlmanacTitle")
        v.addWidget(self.lbl_title)

        self.lbl_sub = QLabel()
        self.lbl_sub.setObjectName("AlmanacSub")
        v.addWidget(self.lbl_sub)

        box_yi = QFrame()
        box_yi.setObjectName("AlmanacYi")
        hyi = QHBoxLayout(box_yi)
        hyi.setContentsMargins(10, 7, 10, 7)
        hyi.setSpacing(8)
        h_yi = QLabel("宜")
        h_yi.setObjectName("AlmanacBoxHead")
        self.body_yi = QLabel()
        self.body_yi.setObjectName("AlmanacBoxBody")
        self.body_yi.setWordWrap(True)
        self.body_yi.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        hyi.addWidget(h_yi)
        hyi.addWidget(self.body_yi, 1)
        v.addWidget(box_yi)

        box_ji = QFrame()
        box_ji.setObjectName("AlmanacJi")
        hji = QHBoxLayout(box_ji)
        hji.setContentsMargins(10, 7, 10, 7)
        hji.setSpacing(8)
        h_ji = QLabel("忌")
        h_ji.setObjectName("AlmanacBoxHead")
        self.body_ji = QLabel()
        self.body_ji.setObjectName("AlmanacBoxBody")
        self.body_ji.setWordWrap(True)
        self.body_ji.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        hji.addWidget(h_ji)
        hji.addWidget(self.body_ji, 1)
        v.addWidget(box_ji)

        self.lbl_detail = QLabel()
        self.lbl_detail.setObjectName("AlmanacDetail")
        self.lbl_detail.setWordWrap(True)
        v.addWidget(self.lbl_detail)

        # 月度台历底图：显示当月模板；无图 / 未启用时整块隐藏
        self.monthly_frame = QFrame()
        self.monthly_frame.setObjectName("MonthlyFrame")
        mf = QVBoxLayout(self.monthly_frame)
        mf.setContentsMargins(0, 0, 0, 0)
        mf.setSpacing(0)
        self.lbl_monthly = _MonthlyCard()
        self.lbl_monthly.setObjectName("MonthlyImage")
        self.lbl_monthly.setAlignment(Qt.AlignCenter)
        self.lbl_monthly.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        mf.addWidget(self.lbl_monthly, 1)
        self.monthly_frame.hide()
        v.addWidget(self.monthly_frame, 1)

        v.addStretch(1)

    # ------------------------------------------------------------------ 交互
    def _on_cell_toggle(self, checked: bool) -> None:
        if self._cell_toggle is not None:
            self._cell_toggle(checked)

    def set_date(self, date: dt.date) -> None:
        self._date = date
        self._update_monthly(date)
        info = almanac.get(date)
        self.lbl_title.setText(
            f"{date.year}年{date.month}月{date.day}日　{weekday_cn(date)}"
        )
        lunar = lunar_full(date)
        if info and info.get("jieqi"):
            lunar += f"　·　{info['jieqi']}"
        self.lbl_sub.setText(lunar)

        ganzhi = ""
        if info:
            self.body_yi.setText("、".join(info["yi"]) if info["yi"] else "—")
            self.body_ji.setText("、".join(info["ji"]) if info["ji"] else "—")
            ganzhi = f"{info['ganzhi_year']}年 {info['ganzhi_month']}月 {info['ganzhi_day']}日"
            self.lbl_detail.setText(
                f"干支：{ganzhi}\n"
                f"生肖：{info['zodiac']}年　冲煞：冲{info['chong']} 煞{info['sha']}\n"
                f"五行：{info['nayin']}\n"
                f"值星：{info['zhixing']}\n"
                f"吉神：{info['tianshen']}"
            )
        else:
            self.body_yi.setText("—")
            self.body_ji.setText("—")
            self.lbl_detail.setText("（黄历数据不可用，请确认已安装 lunar-python）")

        # 底图叠加信息：随选中日期同步更新；当月节气取当前所处节气
        self.lbl_monthly.set_info(
            date, lunar, ganzhi, _current_jieqi(date), self._weather
        )

    def set_monthly_store(self, store: monthly_image.MonthlyImageStore | None) -> None:
        """设置/更换底图仓库后立即刷新；传 None 隐藏底图区域。"""
        self._monthly = store
        self._month_shown = None
        if self._date is not None:
            self._update_monthly(self._date)

    def _update_monthly(self, date: dt.date) -> None:
        """按月切换底图；同月内翻日期不重复加载/缩放，避免不必要的开销。"""
        if self._monthly is None or self._month_shown == date.month:
            return
        self._month_shown = date.month
        pix: QPixmap | None = self._monthly.pixmap_for(date.month)
        if pix is None or pix.isNull():
            self.monthly_frame.hide()
            return
        self.lbl_monthly.set_source(pix)
        self.monthly_frame.show()

    def set_weather(self, data: dict | None) -> None:
        """注入/清除天气摘要；由主窗口在天气更新或失败时调用。"""
        self._weather = data
        if self._date is not None:
            info = almanac.get(self._date)
            ganzhi = ""
            if info:
                ganzhi = (f"{info['ganzhi_year']}年 {info['ganzhi_month']}月 "
                          f"{info['ganzhi_day']}日")
            self.lbl_monthly.set_info(
                self._date, lunar_full(self._date), ganzhi,
                _current_jieqi(self._date), data,
            )

    def refresh_monthly(self) -> None:
        """模板目录内容变化后强制重取当前月份底图。"""
        self._month_shown = None
        if self._date is not None:
            self._update_monthly(self._date)

    def refresh(self) -> None:
        if self._date is not None:
            self.set_date(self._date)

    def apply_theme(self) -> None:
        for w in (self.lbl_title, self.lbl_sub, self.lbl_detail,
                  self.body_yi, self.body_ji):
            w.update()
