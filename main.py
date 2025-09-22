import os
import requests
from fastapi import FastAPI, HTTPException, Query, Path


from dotenv import load_dotenv

# Load .env file
load_dotenv()

app = FastAPI()

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

app = FastAPI(title="External API Proxy", version="1.0")

TIMEOUT = 10  # seconds for all outbound requests
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")  # optional: set to increase GitHub rate limit


# ----------------------
# Helper: GitHub user
# ----------------------
def fetch_github_user(username: str):
    url = f"https://api.github.com/users/{username}"
    headers = {}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"

    try:
        r = requests.get(url, headers=headers, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"GitHub request failed: {e}")

    if r.status_code == 404:
        raise HTTPException(status_code=404, detail="GitHub user not found")
    if r.status_code == 403:
        # Could be rate limit; check header if available
        if r.headers.get("X-RateLimit-Remaining") == "0":
            raise HTTPException(status_code=429, detail="GitHub API rate limit exceeded")
        else:
            raise HTTPException(status_code=429, detail="GitHub API access forbidden")

    try:
        data = r.json()
    except ValueError:
        raise HTTPException(status_code=500, detail="Invalid JSON from GitHub API")

    return {
        "login": data.get("login"),
        "name": data.get("name"),
        "public_repos": data.get("public_repos"),
        "followers": data.get("followers"),
        "following": data.get("following"),
    }


@app.get("/get_github_user")
def get_github_user(username: str = Query(..., description="GitHub username")):
    """
    Query parameter: ?username=:username
    Returns: login, name, public_repos, followers, following
    """
    return fetch_github_user(username)


# ----------------------
# Helper: OpenWeather geocode + weather
# ----------------------
def geocode_city(city: str):
    if not OPENWEATHER_API_KEY:
        raise HTTPException(status_code=500, detail="OPENWEATHER_API_KEY not set")

    url = "http://api.openweathermap.org/geo/1.0/direct"
    params = {"q": city, "limit": 1, "appid": OPENWEATHER_API_KEY}
    try:
        r = requests.get(url, params=params, timeout=TIMEOUT)
        r.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Geocoding request failed: {e}")

    try:
        data = r.json()
    except ValueError:
        raise HTTPException(status_code=500, detail="Invalid JSON from geocoding API")

    if not data:
        raise HTTPException(status_code=404, detail="City not found (geocoding returned empty)")

    # pick the first result
    first = data[0]
    return first.get("lat"), first.get("lon"), first.get("name", city)


def get_weather_by_coords(lat: float, lon: float):
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"lat": lat, "lon": lon, "appid": OPENWEATHER_API_KEY, "units": "metric"}
    try:
        r = requests.get(url, params=params, timeout=TIMEOUT)
        r.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Weather request failed: {e}")

    try:
        data = r.json()
    except ValueError:
        raise HTTPException(status_code=500, detail="Invalid JSON from weather API")

    main = data.get("main")
    weather_list = data.get("weather") or []
    temp = None if main is None else main.get("temp")
    desc = weather_list[0].get("description") if weather_list else None

    if temp is None:
        raise HTTPException(status_code=500, detail="Weather API returned malformed data")

    return temp, desc


@app.get("/get_weather/{city}")
def get_weather(city: str = Path(..., description="City name")):
    """
    Path parameter: /get_weather/{city}
    Returns: city, temperature (Celsius), weather description
    """
    lat, lon, resolved_name = geocode_city(city)
    temp_c, description = get_weather_by_coords(lat, lon)
    return {
        "city": resolved_name,
        "temperature": temp_c,
        "weather_description": description,
    }
