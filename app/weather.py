"""天气数据：Open-Meteo 异步请求、城市搜索与天气码映射。

仅使用 PySide6 自带的 QtNetwork，无额外依赖；网络异常通过信号上报，
由主窗口决定如何降级显示，保证界面线程不被阻塞。
"""
from __future__ import annotations

import json
from urllib.parse import urlencode

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

# 默认城市与常用城市表（名称 / 纬度 / 经度）
DEFAULT_CITY = {"name": "北京", "lat": 39.9042, "lon": 116.4074}
CITIES = [
    ("北京", 39.9042, 116.4074),
    ("上海", 31.2304, 121.4737),
    ("广州", 23.1291, 113.2644),
    ("深圳", 22.5431, 114.0579),
    ("杭州", 30.2741, 120.1551),
    ("成都", 30.5728, 104.0668),
    ("武汉", 30.5928, 114.3055),
    ("西安", 34.3416, 108.9398),
    ("南京", 32.0603, 118.7969),
    ("重庆", 29.5630, 106.5516),
    ("苏州", 31.2989, 120.5853),
    ("天津", 39.3434, 117.3616),
    ("长沙", 28.2282, 112.9388),
    ("青岛", 36.0671, 120.3826),
    ("大连", 38.9140, 121.6147),
    ("厦门", 24.4798, 118.0894),
    ("昆明", 25.0389, 102.7183),
    ("合肥", 31.8206, 117.2272),
    ("郑州", 34.7466, 113.6254),
    ("济南", 36.6512, 117.1201),
    ("福州", 26.0745, 119.2965),
    ("沈阳", 41.8057, 123.4315),
    ("哈尔滨", 45.8038, 126.5350),
    ("石家庄", 38.0428, 114.5149),
    ("南昌", 28.6820, 115.8580),
    ("贵阳", 26.6470, 106.6302),
    ("南宁", 22.8170, 108.3665),
    ("兰州", 36.0611, 103.8343),
    ("太原", 37.8706, 112.5489),
    ("呼和浩特", 40.8426, 111.7492),
    ("乌鲁木齐", 43.8256, 87.6168),
    ("拉萨", 29.6520, 91.1721),
    ("海口", 20.0440, 110.1999),
    ("三亚", 18.2528, 109.5119),
]

# WMO 天气码 -> (图标 key, 中文)。图标由 WeatherChip 用 QPainter 绘制。
WMO_TEXT = {
    0: ("sun", "晴"), 1: ("sun", "少云"), 2: ("partly", "多云"), 3: ("cloud", "阴"),
    45: ("fog", "雾"), 48: ("fog", "雾凇"),
    51: ("rain", "毛毛雨"), 53: ("rain", "毛毛雨"), 55: ("rain", "毛毛雨"),
    56: ("rain", "冻毛毛雨"), 57: ("rain", "冻毛毛雨"),
    61: ("rain", "小雨"), 63: ("rain", "中雨"), 65: ("rain", "大雨"),
    66: ("rain", "冻雨"), 67: ("rain", "冻雨"),
    71: ("snow", "小雪"), 73: ("snow", "中雪"), 75: ("snow", "大雪"), 77: ("snow", "雪粒"),
    80: ("rain", "阵雨"), 81: ("rain", "阵雨"), 82: ("rain", "强阵雨"),
    85: ("snow", "阵雪"), 86: ("snow", "强阵雪"),
    95: ("storm", "雷阵雨"), 96: ("storm", "雷雨冰雹"), 99: ("storm", "雷雨冰雹"),
}


def describe(code: int | None) -> tuple[str, str]:
    """返回天气码对应的 (图标 key, 中文描述)。"""
    return WMO_TEXT.get(int(code or 0), ("unknown", "未知"))


def city_by_name(name: str) -> dict | None:
    """在常用城市表中按名称查找，返回 {'name', 'lat', 'lon'}。"""
    for item in CITIES:
        if item[0] == name:
            return {"name": item[0], "lat": item[1], "lon": item[2]}
    return None


class WeatherService(QObject):
    """Open-Meteo 天气与城市搜索客户端，全部异步。"""

    updated = Signal(dict)
    failed = Signal(str)
    searched = Signal(list)
    searchFailed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.manager = QNetworkAccessManager(self)
        self.manager.finished.connect(self._on_finished)
        self._reply: QNetworkReply | None = None
        self._kind = "weather"
        self._timeout = QTimer(self)
        self._timeout.setSingleShot(True)
        self._timeout.timeout.connect(self._abort)

    def fetch(self, city: str, lat: float, lon: float) -> None:
        """请求当前天气与当日最高/最低温。"""
        query = urlencode({
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min",
            "timezone": "Asia/Shanghai",
            "forecast_days": 1,
        })
        self._request(
            "https://api.open-meteo.com/v1/forecast?" + query,
            "weather",
            {"city": city, "lat": lat, "lon": lon},
        )

    def search(self, keyword: str) -> None:
        """通过 Open-Meteo Geocoding 搜索城市。"""
        keyword = keyword.strip()
        if not keyword:
            self.searched.emit([])
            return
        query = urlencode({
            "name": keyword, "count": 8, "language": "zh", "format": "json",
        })
        self._request(
            "https://geocoding-api.open-meteo.com/v1/search?" + query, "search", {}
        )

    def cancel(self) -> None:
        self._abort()

    def _request(self, url: str, kind: str, meta: dict) -> None:
        self._abort()
        self._kind = kind
        self._meta = meta
        req = QNetworkRequest(QUrl(url))
        req.setRawHeader(b"User-Agent", b"DesktopCalendar/1.5")
        self._reply = self.manager.get(req)
        self._timeout.start(10_000)

    def _abort(self) -> None:
        self._timeout.stop()
        reply, self._reply = self._reply, None
        if reply is not None:
            reply.abort()
            reply.deleteLater()

    def _on_finished(self, reply: QNetworkReply) -> None:
        if reply is not self._reply:
            reply.deleteLater()
            return
        self._timeout.stop()
        self._reply = None
        try:
            if reply.error() != QNetworkReply.NoError:
                raise ValueError(f"网络错误：{reply.errorString()}")
            payload = json.loads(bytes(reply.readAll()).decode("utf-8", "replace"))
            if self._kind == "weather":
                self._emit_weather(payload)
            else:
                self._emit_cities(payload)
        except Exception as exc:  # noqa: BLE001 - 网络/解析异常统一降级
            if self._kind == "weather":
                self.failed.emit(str(exc))
            else:
                self.searchFailed.emit(str(exc))
        finally:
            reply.deleteLater()

    def _emit_weather(self, payload: dict) -> None:
        current = payload.get("current") or {}
        daily = payload.get("daily") or {}
        highs = daily.get("temperature_2m_max") or [None]
        lows = daily.get("temperature_2m_min") or [None]
        code = current.get("weather_code")
        result = dict(self._meta)
        # _meta 中存的是 city，界面统一按 name 读取，此处对齐字段名
        result["name"] = result.pop("city", "")
        result.update({
            "temp": current.get("temperature_2m"),
            "humidity": current.get("relative_humidity_2m"),
            "code": code,
            "text": describe(code)[1],
            "high": highs[0],
            "low": lows[0],
            "fetched": payload.get("current", {}).get("time") or "",
        })
        self.updated.emit(result)

    def _emit_cities(self, payload: dict) -> None:
        results = []
        for row in payload.get("results") or []:
            results.append({
                "name": row.get("name", ""),
                "region": row.get("admin1", "") or row.get("country", ""),
                "lat": row.get("latitude"),
                "lon": row.get("longitude"),
            })
        self.searched.emit(results)
