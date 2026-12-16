"""黄历数据封装：基于 lunar-python，提供结构化当日黄历与内存缓存。

纯本地计算，无网络依赖；按日期懒加载并缓存，单次计算约 0.4ms，
翻月时 42 个格子合计不足 20ms，不阻塞界面。
"""
from __future__ import annotations

import datetime as dt
import threading
from typing import Any

try:
    from lunar_python import Solar
except ImportError:  # 依赖缺失时优雅降级，不影响日历主体功能
    Solar = None  # type: ignore[assignment]


_CACHE: dict[str, dict[str, Any]] = {}
_MONTH_JIEQI_CACHE: dict[tuple[int, int], tuple[tuple[int, str], ...]] = {}
_LOCK = threading.Lock()


def _fields(date: dt.date) -> dict[str, Any] | None:
    """从 lunar-python 提取单日黄历字段。"""
    if Solar is None:
        return None
    try:
        lunar = Solar.fromYmd(date.year, date.month, date.day).getLunar()
        yi = [str(x) for x in lunar.getDayYi()]
        ji = [str(x) for x in lunar.getDayJi()]
        return {
            "date": date.isoformat(),
            "ganzhi_year": str(lunar.getYearInGanZhi()),
            "ganzhi_month": str(lunar.getMonthInGanZhi()),
            "ganzhi_day": str(lunar.getDayInGanZhi()),
            "zodiac": str(lunar.getYearShengXiao()),
            "yi": yi,
            "ji": ji,
            "chong": str(lunar.getDayChongDesc()),
            "sha": str(lunar.getDaySha()),
            "nayin": str(lunar.getDayNaYin()),
            "zhixing": str(lunar.getZhiXing()),
            "tianshen": str(lunar.getDayTianShen()),
            "jieqi": str(lunar.getJieQi() or ""),
            "festivals": [str(x) for x in lunar.getFestivals()],
        }
    except Exception:  # noqa: BLE001 - 单日计算异常不应影响界面
        return None


def get(date: dt.date) -> dict[str, Any] | None:
    """取指定日期黄历；懒加载并缓存。"""
    if Solar is None:
        return None
    key = date.isoformat()
    with _LOCK:
        if key in _CACHE:
            return _CACHE[key]
    fields = _fields(date)
    with _LOCK:
        _CACHE[key] = fields  # type: ignore[assignment]
    return fields


def clear_cache() -> None:
    with _LOCK:
        _CACHE.clear()
        _MONTH_JIEQI_CACHE.clear()


def month_jieqi(year: int, month: int) -> tuple[tuple[int, str], ...]:
    """返回指定年月的节气 ((公历日, 名称), ...)，按日升序。

    取自 lunar-python 当年节气表（以当年 1 月 1 日为锚点即可覆盖全年），
    仅保留中文名并按日过滤到目标月份。结果按 (year, month) 缓存。
    """
    if Solar is None:
        return ()
    key = (year, month)
    with _LOCK:
        if key in _MONTH_JIEQI_CACHE:
            return _MONTH_JIEQI_CACHE[key]
    found: dict[int, str] = {}
    # 双锚点：lunar-python 同一节气在不同锚点下表键可能为中文名或英文别名，
    # 两张表仅保留中文名后合并即可互补，覆盖全年 24 节气。
    for anchor in ((year, 1, 1), (year + 1, 1, 1)):
        try:
            table = Solar.fromYmd(*anchor).getLunar().getJieQiTable()
        except Exception:  # noqa: BLE001
            continue
        for name, solar in (table or {}).items():
            if not any("\u4e00" <= ch <= "\u9fff" for ch in str(name)):
                continue
            try:
                if int(solar.getYear()) == year and int(solar.getMonth()) == month:
                    found[int(solar.getDay())] = str(name)
            except Exception:  # noqa: BLE001
                continue
    rows = tuple(sorted(found.items()))
    with _LOCK:
        _MONTH_JIEQI_CACHE[key] = rows
    return rows


def jieqi_of(date: dt.date) -> str:
    """取指定日期的节气名；非节气日返回空串。"""
    info = get(date)
    return str(info.get("jieqi", "")) if info else ""


def cell_text(date: dt.date) -> str:
    """格子内精简文本：干支纪日两字（如「丁巳」）。"""
    info = get(date)
    if not info:
        return ""
    return str(info.get("ganzhi_day", "")) or ""


def tooltip_text(date: dt.date) -> str:
    """悬停提示：完整黄历多行文本。"""
    info = get(date)
    if not info:
        return ""
    lines = [
        f"{info['ganzhi_year']}年 {info['ganzhi_month']}月 {info['ganzhi_day']}日　[{info['zodiac']}年]"
    ]
    if info.get("jieqi"):
        lines.append(f"节气：{info['jieqi']}")
    if info.get("festivals"):
        lines.append("节日：" + "、".join(info["festivals"]))
    lines.append("宜：" + ("、".join(info["yi"]) if info["yi"] else "—"))
    lines.append("忌：" + ("、".join(info["ji"]) if info["ji"] else "—"))
    lines.append(f"冲煞：冲{info['chong']} 煞{info['sha']}")
    lines.append(f"五行：{info['nayin']}　值星：{info['zhixing']}　吉神：{info['tianshen']}")
    return "\n".join(lines)
