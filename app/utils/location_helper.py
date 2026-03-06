"""
Reverse geocoding using OpenStreetMap Nominatim (free, no API key needed).
Converts lat/lon → country + city.
"""
import aiohttp
import logging

logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"


async def reverse_geocode(lat: float, lon: float) -> tuple[str | None, str | None]:
    """Returns (country, city) from coordinates. Falls back to None on failure."""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                NOMINATIM_URL,
                params={
                    "lat": lat,
                    "lon": lon,
                    "format": "json",
                    "addressdetails": 1,
                },
                headers={"User-Agent": "AnonymChatBot/1.0"},
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                if resp.status != 200:
                    return None, None
                data = await resp.json()
                address = data.get("address", {})
                country = address.get("country")
                city = (
                    address.get("city")
                    or address.get("town")
                    or address.get("village")
                    or address.get("county")
                )
                return country, city
    except Exception as e:
        logger.warning(f"Reverse geocode failed: {e}")
        return None, None
