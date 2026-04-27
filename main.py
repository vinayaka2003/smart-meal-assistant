import os
import json
import httpx
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")

meal_history = []

SYSTEM_PROMPT = """You are a behavioral nutrition therapist.
Analyze user's meals and return JSON:
{pattern, explanation, intervention, suggestion, health_reason, score, streak_message}
"""

async def call_claude(meals):
    text = "\n".join([
        f"{m['meal']} | {m['mood']} | {m['time_of_day']}"
        for m in meals
    ])

    async with httpx.AsyncClient() as client:
        res = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-3-haiku-20240307",
                "max_tokens": 300,
                "system": SYSTEM_PROMPT,
                "messages": [{"role": "user", "content": text}],
            },
        )

    if res.status_code != 200:
        raise Exception("AI failed")

    raw = res.json()["content"][0]["text"]

    try:
        return json.loads(raw)
    except:
        raise Exception("Bad JSON")


@app.get("/")
def home():
    return {"status": "running"}


@app.post("/log")
async def log_meal(data: dict):
    global meal_history

    meal_history.append(data)
    meal_history = meal_history[-4:]

    # ✅ TRY REAL AI
    try:
        insight = await call_claude(meal_history)

    # 🔥 FALLBACK AI (IMPORTANT)
    except:
        moods = [m["mood"] for m in meal_history]
        times = [m["time_of_day"] for m in meal_history]

        if "stressed" in moods and "night" in times:
            insight = {
                "pattern": "Stress night eating",
                "explanation": "You eat at night when stressed, seeking comfort.",
                "intervention": "Drink water or walk before eating.",
                "suggestion": "Soup + fruits",
                "health_reason": "Light and calming",
                "score": 6,
                "streak_message": "You're learning your habits 🌱"
            }

        elif "bored" in moods:
            insight = {
                "pattern": "Bored eating",
                "explanation": "You eat when bored, not hungry.",
                "intervention": "Replace with short activity.",
                "suggestion": "Nuts + fruits",
                "health_reason": "Healthy snack",
                "score": 7,
                "streak_message": "Nice awareness 👍"
            }

        elif "tired" in moods:
            insight = {
                "pattern": "Low energy eating",
                "explanation": "You choose quick comfort foods when tired.",
                "intervention": "Prepare snacks in advance.",
                "suggestion": "Banana + peanut butter",
                "health_reason": "Better energy",
                "score": 6,
                "streak_message": "Small progress 💪"
            }

        else:
            insight = {
                "pattern": "Balanced eating",
                "explanation": "Your eating is stable.",
                "intervention": "Keep consistency.",
                "suggestion": "Chapati + sabzi",
                "health_reason": "Balanced nutrition",
                "score": 8,
                "streak_message": "Great job 🌟"
            }

    insight["history_count"] = len(meal_history)
    return insight


@app.get("/history")
def history():
    return {"meals": meal_history}


@app.delete("/history")
def clear():
    global meal_history
    meal_history = []
    return {"msg": "cleared"}


@app.get("/maps-key")
def maps_key():
    if not GOOGLE_MAPS_API_KEY:
        raise HTTPException(404)
    return {"key": GOOGLE_MAPS_API_KEY}


@app.get("/nearby")
async def nearby(lat: float, lng: float):
    url = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"

    async with httpx.AsyncClient() as client:
        res = await client.get(url, params={
            "location": f"{lat},{lng}",
            "radius": 2000,
            "keyword": "healthy food",
            "key": GOOGLE_MAPS_API_KEY
        })

    data = res.json()

    places = [{
        "name": p["name"],
        "rating": p.get("rating"),
        "place_id": p["place_id"]
    } for p in data.get("results", [])[:5]]

    return {"places": places}