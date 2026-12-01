from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import math

app = FastAPI(title="AI Dispatch Pro - Starter Engine")

# --- Data Models ---
class Location(BaseModel):
    lat: float
    lon: float

class Technician(BaseModel):
    id: str
    name: str
    skills: List[str]
    location: Location
    available: bool
    avg_ticket_value: float  # Historical revenue performance
    current_jobs_count: int

class Job(BaseModel):
    id: str
    title: str
    required_skill: str
    location: Location
    priority: int = 1  # 1 (Normal) to 3 (Emergency)

class DispatchRecommendation(BaseModel):
    job_id: str
    recommended_tech_id: str
    recommended_tech_name: str
    score: float
    distance_km: float
    reason: str

# --- Helper: Haversine Distance ---
def calculate_distance_km(loc1: Location, loc2: Location) -> float:
    R = 6371.0
    lat1, lon1, lat2, lon2 = map(math.radians, [loc1.lat, loc1.lon, loc2.lat, loc2.lon])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
    return R * (2 * math.asin(math.sqrt(a)))

# --- Sample In-Memory Data ---
technicians_db = [
    Technician(
        id="tech_1", name="Ali Khan", skills=["hvac", "electrical"],
        location=Location(lat=31.5204, lon=74.3587), available=True,
        avg_ticket_value=450.0, current_jobs_count=1
    ),
    Technician(
        id="tech_2", name="Sara Ahmed", skills=["plumbing", "hvac"],
        location=Location(lat=31.5497, lon=74.3436), available=True,
        avg_ticket_value=620.0, current_jobs_count=2
    ),
    Technician(
        id="tech_3", name="Usman Tariq", skills=["electrical"],
        location=Location(lat=31.4826, lon=74.3033), available=False,
        avg_ticket_value=500.0, current_jobs_count=4
    ),
]

# --- Core AI/Optimization Dispatch Logic ---
@app.post("/dispatch/recommend", response_model=DispatchRecommendation)
def recommend_technician(job: Job, optimize_for: str = "balanced"):
    """
    optimize_for options: 'distance', 'revenue', or 'balanced'
    """
    eligible_techs = [
        t for t in technicians_db
        if t.available and job.required_skill.lower() in [s.lower() for s in t.skills]
    ]

    if not eligible_techs:
        raise HTTPException(status_code=404, detail="No eligible available technicians found.")

    best_tech = None
    best_score = -float("inf")
    best_dist = 0.0

    for tech in eligible_techs:
        dist_km = calculate_distance_km(job.location, tech.location)

        # Normalize metrics into scores
        proximity_score = max(0, 100 - (dist_km * 3))      # Closer = higher score
        revenue_score = min(100, tech.avg_ticket_value / 10)
        workload_penalty = tech.current_jobs_count * 10

        if optimize_for == "distance":
            score = proximity_score - workload_penalty
        elif optimize_for == "revenue":
            score = revenue_score - (dist_km * 0.5)
        else:  # balanced
            score = (0.5 * proximity_score) + (0.4 * revenue_score) - workload_penalty

        if score > best_score:
            best_score = score
            best_tech = tech
            best_dist = dist_km

    return DispatchRecommendation(
        job_id=job.id,
        recommended_tech_id=best_tech.id,
        recommended_tech_name=best_tech.name,
        score=round(best_score, 2),
        distance_km=round(best_dist, 2),
        reason=(
            f"Matched skill '{job.required_skill}', {round(best_dist, 2)} km away, "
            f"avg ticket ${best_tech.avg_ticket_value}, mode='{optimize_for}'."
        )
    )