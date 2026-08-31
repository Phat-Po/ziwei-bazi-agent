"""真太阳时校正：钟表时 -> 夏令时扣减 -> 经度差 -> 均时差 -> 真太阳时。

原理与数据来源：
- 校正方法与台湾城市经度、夏令时期间以操作者藏书（进阶书第二章第一节
  「正确生辰观念——经纬时」p50-54 附表）为交叉验证基准：
  东经 120° 为钟表时标准经线，每偏 1° 加减 4 分钟（东加西减）。
- 台湾夏令时期间（民国 34-68 年，book p53 与公开史料一致）；
  大陆夏令时 1986-1991（公开史料）。
- 均时差（equation of time）用标准天文近似公式，±16 分钟以内。

只在输入提供出生地（城市名或经度）时启用；不提供则保持原钟表时不校正。
"""

from datetime import date, datetime, timedelta
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

STANDARD_MERIDIAN = 120.0

# 城市 -> 东经（十进制度）。台湾条目按书 p52 表（度分转十进制），大陆/港澳为公开地理数据。
CITY_LONGITUDE = {
    # 台湾（书 p52）
    "台北": 121.52, "臺北": 121.52, "桃园": 121.30, "桃園": 121.30,
    "新竹": 120.97, "苗栗": 120.80, "台中": 120.68, "臺中": 120.68,
    "彰化": 120.53, "南投": 120.68, "云林": 120.53, "雲林": 120.53,
    "嘉义": 120.45, "嘉義": 120.45, "台南": 120.22, "臺南": 120.22,
    "高雄": 120.27, "恒春": 120.75, "恆春": 120.75, "宜兰": 121.75, "宜蘭": 121.75,
    "花莲": 121.62, "花蓮": 121.62, "台东": 121.15, "臺東": 121.15, "澎湖": 119.55,
    # 大陆 / 港澳（公开数据）
    "北京": 116.41, "上海": 121.47, "广州": 113.26, "深圳": 114.06,
    "杭州": 120.16, "南京": 118.78, "武汉": 114.31, "成都": 104.07,
    "重庆": 106.55, "西安": 108.94, "昆明": 102.72, "乌鲁木齐": 87.62,
    "兰州": 103.83, "郑州": 113.65, "长沙": 112.94, "福州": 119.30,
    "厦门": 118.09, "泉州": 118.58, "汕头": 116.68, "东莞": 113.75,
    "佛山": 113.12, "沈阳": 123.43, "哈尔滨": 126.63, "天津": 117.20,
    "青岛": 120.38, "济南": 117.12, "苏州": 120.58, "宁波": 121.55,
    "温州": 120.70, "合肥": 117.23, "南昌": 115.86, "南宁": 108.37,
    "贵阳": 106.63, "太原": 112.55, "石家庄": 114.51, "呼和浩特": 111.75,
    "西宁": 101.78, "银川": 106.23, "拉萨": 91.11, "海口": 110.20,
    "香港": 114.17, "澳门": 113.55, "澳門": 113.55,
}

TAIWAN_CITIES = {"台北", "臺北", "桃园", "桃園", "新竹", "苗栗", "台中", "臺中",
                 "彰化", "南投", "云林", "雲林", "嘉义", "嘉義", "台南", "臺南",
                 "高雄", "恒春", "恆春", "宜兰", "宜蘭", "花莲", "花蓮",
                 "台东", "臺東", "澎湖"}

# 夏令时期间（含起讫日，按地区）：期间内钟表时拨快 1 小时，命理须减回。
# 台湾：民国 34-68 年（1945-1979，51-62/65-67 未实施，书 p53 表交叉验证）。
# 大陆：1986-1991。港澳有自己的夏令时史，本表未收录（校正时注明）。
DST_PERIODS = {
    "TW": [
        *[(date(y, 5, 1), date(y, 9, 30)) for y in range(1945, 1952)],
        (date(1952, 3, 1), date(1952, 10, 31)),
        *[(date(y, 4, 1), date(y, 10, 31)) for y in (1953, 1954)],
        *[(date(y, 4, 1), date(y, 9, 30)) for y in range(1955, 1960)],
        *[(date(y, 6, 1), date(y, 9, 30)) for y in (1960, 1961)],
        *[(date(y, 4, 1), date(y, 9, 30)) for y in (1974, 1975)],
        (date(1979, 7, 1), date(1979, 9, 30)),
    ],
    "CN": [
        (date(1986, 5, 4), date(1986, 9, 14)),
        (date(1987, 4, 12), date(1987, 9, 13)),
        (date(1988, 4, 17), date(1988, 9, 11)),
        (date(1989, 4, 16), date(1989, 9, 17)),
        (date(1990, 4, 15), date(1990, 9, 16)),
        (date(1991, 4, 14), date(1991, 9, 15)),
    ],
}


def region_of(place: str | None) -> str | None:
    if not place:
        return None
    key = place.strip().replace("市", "").replace("省", "")
    if key in TAIWAN_CITIES:
        return "TW"
    if key in ("香港", "澳门", "澳門"):
        return "HKMO"
    if key in CITY_LONGITUDE:
        return "CN"
    return None


def in_dst(d: date, region: str | None) -> bool:
    return any(lo <= d <= hi for lo, hi in DST_PERIODS.get(region or "", []))


def equation_of_time_minutes(d: date) -> float:
    """均时差（分钟），NOAA 近似式，真太阳时 = 平太阳时 + EoT。"""
    n = d.timetuple().tm_yday
    b = 2 * math.pi * (n - 81) / 364
    return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def resolve_longitude(place: str | None = None, longitude: float | None = None) -> float | None:
    if longitude is not None:
        return float(longitude)
    if place:
        key = place.strip().replace("市", "").replace("省", "")
        return CITY_LONGITUDE.get(key)
    return None


def correct_birth_time(date_str: str, hhmm: str, place: str | None = None,
                       longitude: float | None = None, timezone: str | None = None) -> dict:
    """返回 {corrected_time, dst_minutes, longitude_minutes, eot_minutes, notes, changed}。

    date_str 'YYYY-M-D'，hhmm 'HH:MM'。找不到城市时 corrected_time=None 并给出提示。
    """
    lon = resolve_longitude(place, longitude)
    notes = []
    if lon is None:
        return {"corrected_time": None, "changed": False,
                "notes": [f"未识别出生地「{place}」，无法做真太阳时校正；可直接提供经度。"]}

    y, m, d = (int(x) for x in date_str.replace("/", "-").split("-"))
    h, mi = (int(x) for x in hhmm.split(":"))
    dt = datetime(y, m, d, h, mi)

    region = region_of(place)
    standard_meridian = STANDARD_MERIDIAN
    dst_min = -60 if in_dst(dt.date(), region) else 0
    if timezone:
        try:
            aware = dt.replace(tzinfo=ZoneInfo(timezone))
        except ZoneInfoNotFoundError:
            notes.append(f"未识别时区「{timezone}」，按旧的地区规则校正")
        else:
            dst = aware.dst() or timedelta()
            offset = (aware.utcoffset() or timedelta()) - dst
            standard_meridian = offset.total_seconds() / 3600 * 15
            dst_min = -dst.total_seconds() / 60
            notes.append(f"时区 {timezone}（标准经线 {standard_meridian:.0f}°）")
    if dst_min:
        notes.append(f"出生日在当地夏令时实施期间，钟表时回拨 {abs(dst_min):.0f} 分钟")
    if region == "HKMO" and not timezone:
        notes.append("港澳夏令时史未收录，若出生于 1979 年前港澳夏令时期间请自行核对")
    if region is None and place is None and not timezone:
        notes.append("仅提供经度，无法判断夏令时地区，未做夏令时校正")
    lon_min = (lon - standard_meridian) * 4.0
    eot_min = equation_of_time_minutes(dt.date())
    total = dst_min + lon_min + eot_min
    corrected = dt + timedelta(minutes=total)
    notes.append(
        f"经度 {lon:.2f}°E（差 {lon_min:+.1f} 分）＋均时差 {eot_min:+.1f} 分"
        f"{'＋夏令时 -60 分' if dst_min else ''}＝共 {total:+.1f} 分"
    )
    if corrected.date() != dt.date():
        notes.append("校正后跨日，日柱随之改变")
    return {
        "corrected_time": corrected.strftime("%Y-%-m-%-d %H:%M") if hasattr(corrected, "strftime") else str(corrected),
        "corrected_date": f"{corrected.year}-{corrected.month}-{corrected.day}",
        "corrected_hhmm": f"{corrected.hour}:{corrected.minute:02d}",
        "dst_minutes": dst_min, "longitude_minutes": round(lon_min, 1),
        "eot_minutes": round(eot_min, 1), "total_minutes": round(total, 1),
        "changed": (corrected.hour != h) or (corrected.date() != dt.date()),
        "notes": notes,
    }
