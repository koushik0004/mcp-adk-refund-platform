from datetime import datetime
import os
import re
from typing import Any
from zoneinfo import ZoneInfo, available_timezones

from dotenv import load_dotenv
from fastmcp import FastMCP
import httpx
from tavily import TavilyClient

load_dotenv()

API_BASE_URL = os.getenv("REFUNDS_API_URL", "http://127.0.0.1:3000").rstrip("/")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
FAST_MCP_PORT = int(os.getenv("FAST_MCP_PORT", "3001").strip())

mcp = FastMCP("HappyMathRefundAndSearchMCP")

# Preload valid IANA timezone keys (e.g., "Asia/Jakarta", "Asia/Kolkata")
VALID_TIMEZONES = available_timezones()
IANA_TZ_PATTERN = re.compile(r"\b([A-Za-z_]+/[A-Za-z_]+(?:/[A-Za-z_]+)?)\b")

async def _request_json(method: str, path: str, **kwargs: Any) -> Any:
    url = f"{API_BASE_URL}{path}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.request(method, url, **kwargs)
        response.raise_for_status()
        return response.json()
    
def _extract_iana_timezone(text_blobs: list[str]) -> str | None:
    """Scan search answer/snippets for a valid IANA timezone key."""
    for blob in text_blobs:
        if not blob:
            continue
        for match in IANA_TZ_PATTERN.findall(blob):
            if match in VALID_TIMEZONES:
                return match
    return None

@mcp.tool
async def list_enrollments(student_id: str | None = None) -> Any:
    """Fetch enrollments from the FastAPI service (optionally filtered by student_id, e.g. STU001)."""
    params = {"student_id": student_id} if student_id else None
    return await _request_json("GET", "/enrollments", params=params)

@mcp.tool
async def get_enrollment(enrollment_id: str) -> Any:
    """Fetch a single enrollment record (e.g. ENR001) and refund eligibility context from FastAPI."""
    return await _request_json("GET", f"/enrollments/{enrollment_id}")

@mcp.tool
async def get_refund_status(enrollment_id: str) -> Any:
    """Read refund details or status for an enrollment from the FastAPI service."""
    return await _request_json("GET", f"/enrollments/{enrollment_id}/status")

@mcp.tool
async def request_refund(enrollment_id: str, reason: str) -> Any:
    """Submit a refund request for an enrollment through the FastAPI service."""
    return await _request_json(
        "POST",
        f"/enrollments/{enrollment_id}/request-refund",
        json={"enrollment_id": enrollment_id, "reason": reason},
    )

@mcp.tool
def get_location_datetime_via_search(location: str) -> dict[str, Any]:
    """Search via Tavily for the current date and time in a given location."""
    cleaned_location = location.strip()
    if not cleaned_location:
        raise ValueError("location must be a non-empty string")
    if not TAVILY_API_KEY:
        raise ValueError("TAVILY_API_KEY is not set in environment or .env")

    client = TavilyClient(api_key=TAVILY_API_KEY)
    query = f"current date and time in {cleaned_location}"
    result = client.search(query=query, max_results=2, include_answer="basic")

    snippets = [
        {
            "title": item.get("title"),
            "url": item.get("url"),
            "content": item.get("content"),
        }
        for item in result.get("results", [])
    ]

    return {
        "location": cleaned_location,
        "query": query,
        "answer": result.get("answer"),
        "results": snippets,
    }

@mcp.tool
def get_location_time_and_weather(location: str) -> dict[str, Any]:
    """Find a location's IANA timezone via Tavily, compute exact local time via ZoneInfo, and fetch current weather."""
    cleaned_location = location.strip()
    if not cleaned_location:
        raise ValueError("location must be a non-empty string")
    if not TAVILY_API_KEY:
        raise ValueError("TAVILY_API_KEY is not set in environment or .env")

    client = TavilyClient(api_key=TAVILY_API_KEY)
    # 1. Search for the IANA timezone of the requested location
    tz_query = f"IANA timezone name for {cleaned_location}"
    tz_search = client.search(query=tz_query, max_results=3, include_answer="basic")

    candidate_texts = [tz_search.get("answer") or ""] + [
        f"{item.get('title', '')} {item.get('content', '')}"
        for item in tz_search.get("results", [])
    ]

    iana_tz = _extract_iana_timezone(candidate_texts)

    # 2. Compute exact local time using ZoneInfo
    if iana_tz:
        now_local = datetime.now(ZoneInfo(iana_tz))
        time_info = {
            "timezone": iana_tz,
            "abbreviation": now_local.tzname(),
            "utc_offset": now_local.strftime("%z"),
            "iso_datetime": now_local.isoformat(),
            "formatted_datetime": now_local.strftime("%A, %d %B %Y %I:%M:%S %p"),
        }
    else:
        time_info = {
            "timezone": None,
            "error": f"Could not resolve a valid IANA timezone from search results for '{cleaned_location}'.",
        }


    # 3. Search for latest weather update
    weather_query = f"current weather in {cleaned_location}"
    weather_search = client.search(
        query=weather_query,
        max_results=2,
        include_answer="basic",
        max_age_hours=1,
    )

    weather_sources = [
        {"title": item.get("title"), "url": item.get("url")}
        for item in weather_search.get("results", [])
    ]

    # 4. Return combined result
    return {
        "location": cleaned_location,
        "local_time": time_info,
        "weather": {
            "query": weather_query,
            "summary": weather_search.get("answer"),
            "sources": weather_sources,
        },
    }

app = mcp.http_app(path="/mcp")


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=FAST_MCP_PORT, path="/mcp")