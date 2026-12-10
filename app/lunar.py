"""农历换算（依赖 lunardate，纯 Python，支持 1900-2099）。"""
from __future__ import annotations

import datetime as dt

from lunardate import LunarDate

CN_DAY = [
    "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
    "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
]

CN_MONTH = ["正", "二", "三", "四", "五", "六", "七", "八", "九", "十", "冬", "腊"]

WEEKDAYS = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def _lunar(d: dt.date):
    try:
        # lunardate 0.3 起为 from_solar_date，旧版为 fromSolarDate
        fn = getattr(LunarDate, "from_solar_date", None) or LunarDate.fromSolarDate
        return fn(d.year, d.month, d.day)
    except Exception:
        return None


def lunar_label(d: dt.date) -> str:
    """日历格子里的短标签：初一显示月名（如「九月」），其余显示日名（如「初九」）。"""
    ld = _lunar(d)
    if ld is None:
        return ""
    if ld.day == 1:
        return ("闰" if ld.isLeapMonth else "") + CN_MONTH[ld.month - 1] + "月"
    return CN_DAY[ld.day - 1]


def lunar_full(d: dt.date) -> str:
    """完整农历：农历九月初九 / 农历闰六月初一。"""
    ld = _lunar(d)
    if ld is None:
        return ""
    month = ("闰" if ld.isLeapMonth else "") + CN_MONTH[ld.month - 1] + "月"
    return f"农历{month}{CN_DAY[ld.day - 1]}"


SOLAR_FESTIVALS = {
    (1, 1): "元旦",
    (5, 1): "劳动节",
    (6, 1): "儿童节",
    (10, 1): "国庆节",
}

LUNAR_FESTIVALS = {
    (1, 1): "春节",
    (1, 15): "元宵节",
    (5, 5): "端午节",
    (7, 7): "七夕",
    (8, 15): "中秋节",
    (9, 9): "重阳节",
    (12, 8): "腊八节",
}


def festival_label(d: dt.date) -> str:
    """节日名（公历 + 农历节日，含除夕），无节日返回空字符串。"""
    if (d.month, d.day) in SOLAR_FESTIVALS:
        return SOLAR_FESTIVALS[(d.month, d.day)]
    ld = _lunar(d)
    if ld is None:
        return ""
    if not ld.isLeapMonth and (ld.month, ld.day) in LUNAR_FESTIVALS:
        return LUNAR_FESTIVALS[(ld.month, ld.day)]
    nxt = _lunar(d + dt.timedelta(days=1))
    if nxt is not None and not nxt.isLeapMonth and (nxt.month, nxt.day) == (1, 1):
        return "除夕"
    return ""


def weekday_cn(d: dt.date) -> str:
    return WEEKDAYS[d.weekday()]
