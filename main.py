import os
import requests
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv

# Load .env file
load_dotenv()

app = FastAPI()

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

@app.get("/get_weather/{city}")
def get_weather(city: str):
    if not OPENWEATHER_API_KEY:
        raise HTTPException(status_code=500, detail="Missing OpenWeather API key")

    # Step 1: Get city coordinates
    geo_url = f"http://api.openweathermap.org/geo/1.0/direct?q={city}&limit=1&appid={OPENWEATHER_API_KEY}"
    geo_resp = requests.get(geo_url, timeout=10)
    if geo_resp.status_code != 200:
        raise HTTPException(status_code=geo_resp.status_code, detail="Geocoding API error")

    geo_data = geo_resp.json()
    if not geo_data:
        raise HTTPException(status_code=404, detail=f"City '{city}' not found")

    lat = geo_data[0]["lat"]
    lon = geo_data[0]["lon"]

    # Step 2: Get weather info
    weather_url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&units=metric&appid={OPENWEATHER_API_KEY}"
    weather_resp = requests.get(weather_url, timeout=10)
    if weather_resp.status_code != 200:
        raise HTTPException(status_code=weather_resp.status_code, detail="Weather API error")

    weather_data = weather_resp.json()

    return {
        "city": city,
        "temperature_celsius": weather_data["main"]["temp"],
        "weather": weather_data["weather"][0]["description"]
    }
