#!/usr/bin/env python3
"""Previsão para o painel de calendário e clima do Panacea.

    weather.sh [KEY] [CITY] [UNITS] [LANG]

A saída segue o formato lido por CalendarPopup.qml, trazido do GAAB-sRICE:
current_temp, current_icon e forecast[] com horário, vento, umidade,
probabilidade de chuva e sensação térmica.

Os dados vêm do Open-Meteo, o mesmo serviço usado por
scripts/weather_forecast.sh. Quando CITY está vazia, são usadas as
coordenadas padrão do weather.sh do GAAB-sRICE: -27.2489, -53.0350,
que correspondem a Alpestre, Rio Grande do Sul.
"""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime

DEFAULT_LAT = -27.2489
DEFAULT_LON = -53.0350
DEFAULT_NAME = "Alpestre, Rio Grande do Sul"
CACHE = os.path.expanduser("~/.cache/panacea/weather/calendar.json")

KEY = sys.argv[1] if len(sys.argv) > 1 else ""
CITY = sys.argv[2].strip() if len(sys.argv) > 2 else ""
UNITS = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else "metric"
LANG = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else "en"

ICONS = {
    "01": "",
    "02": "",
    "03": "",
    "04": "",
    "09": "󰖗",
    "10": "󰖗",
    "11": "",
    "13": "",
    "50": "󰖑",
}


def fetch(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": "panacea-weather"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wmo_icon(code):
    code = int(code or 0)
    if code == 0:
        return "01d"
    if code == 1:
        return "02d"
    if code == 2:
        return "03d"
    if code == 3:
        return "04d"
    if code in (45, 48):
        return "50d"
    if code in (51, 53, 55, 80, 81, 82):
        return "09d"
    if code in (61, 63, 65):
        return "10d"
    if code in (71, 73, 75, 77, 85, 86):
        return "13d"
    if code in (95, 96, 99):
        return "11d"
    return "03d"


def wmo_desc(code):
    code = int(code or 0)
    en = LANG != "ru"
    table = {
        0: ("Clear sky", "Ясно"),
        1: ("Mainly clear", "В основном ясно"),
        2: ("Partly cloudy", "Переменная облачность"),
        3: ("Overcast", "Пасмурно"),
    }
    if code in table:
        return table[code][0 if en else 1]
    if code in (45, 48):
        return "Fog" if en else "Туман"
    if code in (51, 53, 55):
        return "Drizzle" if en else "Морось"
    if code in (61, 63, 65):
        return "Rain" if en else "Дождь"
    if code in (71, 73, 75, 77):
        return "Snow" if en else "Снег"
    if code in (80, 81, 82):
        return "Rain showers" if en else "Ливень"
    if code in (85, 86):
        return "Snow showers" if en else "Снегопад"
    if code in (95, 96, 99):
        return "Thunderstorm" if en else "Гроза"
    return "Cloudy" if en else "Облачно"


def glyph(icon):
    return ICONS.get(str(icon)[:2], "")


def locate():
    if not CITY:
        return DEFAULT_LAT, DEFAULT_LON, DEFAULT_NAME

    if KEY:
        field = "zip=" + CITY if CITY[0].isdigit() else "q=" + CITY
        try:
            data = fetch(
                "https://api.openweathermap.org/data/2.5/weather?"
                + field + "&appid=" + urllib.parse.quote(KEY)
            )
            if str(data.get("cod")) == "200":
                coord = data.get("coord") or {}
                if "lat" in coord and "lon" in coord:
                    return coord["lat"], coord["lon"], data.get("name") or CITY
        except Exception:
            pass

    name = CITY.split(",")[0].strip()
    data = fetch(
        "https://geocoding-api.open-meteo.com/v1/search?"
        + urllib.parse.urlencode({"name": name, "count": 1, "language": "en", "format": "json"})
    )
    results = data.get("results") or []
    if not results:
        raise RuntimeError("no-such-city")
    hit = results[0]
    label = hit.get("name") or name
    admin = hit.get("admin1") or ""
    if admin and admin != label:
        label = label + ", " + admin
    return hit["latitude"], hit["longitude"], label


def num(value, digits=0):
    if value is None:
        return 0
    if digits == 0:
        return int(round(float(value)))
    return round(float(value), digits)


def build():
    lat, lon, place = locate()
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
        "hourly": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,precipitation_probability,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,apparent_temperature_max,precipitation_probability_max,wind_speed_10m_max,uv_index_max,sunrise,sunset",
        "timezone": "auto",
        "forecast_days": 7,
        "wind_speed_unit": "mph" if UNITS == "imperial" else "ms",
    }
    if UNITS == "imperial":
        params["temperature_unit"] = "fahrenheit"
    raw = fetch("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params))

    hourly = raw.get("hourly") or {}
    daily = raw.get("daily") or {}
    times = hourly.get("time") or []
    current = raw.get("current") or {}
    days = daily.get("time") or []

    forecast = []
    for i, day in enumerate(days[:7]):
        indexes = [k for k, t in enumerate(times) if str(t).startswith(day)]
        hums = [hourly["relative_humidity_2m"][k] for k in indexes
                if hourly.get("relative_humidity_2m") and hourly["relative_humidity_2m"][k] is not None]
        humidity = int(round(sum(hums) / len(hums))) if hums else num(current.get("relative_humidity_2m"))

        # Oito pontos distribuídos pelo dia, de 3 em 3 horas, para o arco.
        chosen = [k for k in indexes if int(str(times[k])[11:13]) % 3 == 0][:8]
        if not chosen:
            chosen = indexes[:8]
        hours = []
        for k in chosen:
            icon = wmo_icon(hourly["weather_code"][k])
            hours.append({
                "time": str(times[k])[11:16],
                "temp": str(num(hourly["temperature_2m"][k], 1)),
                "icon": glyph(icon),
                "hex": "#ffffff",
                "humidity": num(hourly["relative_humidity_2m"][k]),
                "wind": str(num((hourly.get("wind_speed_10m") or [0] * len(times))[k], 1)),
                "pop": num((hourly.get("precipitation_probability") or [0] * len(times))[k]),
            })

        icon = wmo_icon(daily["weather_code"][i])
        dt = datetime.strptime(day, "%Y-%m-%d")
        forecast.append({
            "id": str(i),
            "iso": day,
            "day": dt.strftime("%a"),
            "day_full": dt.strftime("%A"),
            "date": dt.strftime("%d %b"),
            "max": str(num(daily["temperature_2m_max"][i])),
            "min": str(num(daily["temperature_2m_min"][i])),
            "feels_like": str(num(daily["apparent_temperature_max"][i])),
            "wind": str(num(daily["wind_speed_10m_max"][i], 1)),
            "humidity": str(humidity),
            "pop": str(num((daily.get("precipitation_probability_max") or [0] * len(days))[i])),
            "uv": str(num((daily.get("uv_index_max") or [0] * len(days))[i], 1)),
            "sunrise": str((daily.get("sunrise") or [""] * len(days))[i]).split("T")[-1][:5],
            "sunset": str((daily.get("sunset") or [""] * len(days))[i]).split("T")[-1][:5],
            "icon": glyph(icon),
            "hex": "#ffffff",
            "desc": wmo_desc(daily["weather_code"][i]),
            "hourly": hours,
        })

    current_icon = wmo_icon(current.get("weather_code"))
    return {
        "city": place,
        "units": UNITS,
        "wind_unit": "mph" if UNITS == "imperial" else "m/s",
        "current_temp": str(num(current.get("temperature_2m"))),
        "current_feels": str(num(current.get("apparent_temperature"))),
        "current_humidity": str(num(current.get("relative_humidity_2m"))),
        "current_wind": str(num(current.get("wind_speed_10m"), 1)),
        "current_icon": glyph(current_icon),
        "current_hex": "#ffffff",
        "current_desc": wmo_desc(current.get("weather_code")),
        "forecast": forecast,
    }


def main():
    try:
        data = build()
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception as exc:
        data = None
        if os.path.exists(CACHE):
            try:
                with open(CACHE, encoding="utf-8") as f:
                    data = json.load(f)
                data["stale"] = True
            except Exception:
                data = None
        if data is None:
            data = {"err": str(exc), "forecast": []}
    print(json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    main()
