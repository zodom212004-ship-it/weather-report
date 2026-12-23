"""offline.py: saved answers from the weather service, for practising without the internet. Done for you.

    python weather.py Pune --saved data/saved

saved_answers(folder) gives a stand-in for requests.get that answers from two files instead of the
internet. They have exactly the format Open-Meteo uses, with made-up weather:
    geocoding.json   what the geocoding service said, for each name searched (in lowercase)
    forecast.json    what the forecast service said, for each place, by "latitude,longitude"
A name that is not in geocoding.json gets the answer the real service gives for an unknown place: no
results at all.
"""
from __future__ import annotations

import json
from pathlib import Path

NO_RESULTS = {'generationtime_ms': 0.1}


class SavedResponse:
    """The parts of a requests Response that weather.py uses."""

    def __init__(self, data: dict, status_code: int = 200):
        self.status_code = status_code
        self._data = data

    def json(self):
        return self._data


def saved_answers(folder: str):
    places = json.loads((Path(folder) / 'geocoding.json').read_text(encoding='utf-8'))
    forecasts = json.loads((Path(folder) / 'forecast.json').read_text(encoding='utf-8'))

    def get(url: str, params: dict | None = None, timeout: float | None = None) -> SavedResponse:
        params = params or {}
        if 'geocoding' in url:
            return SavedResponse(places.get(str(params.get('name', '')).strip().lower(), NO_RESULTS))
        key = f'{float(params["latitude"]):.2f},{float(params["longitude"]):.2f}'
        if key in forecasts:
            return SavedResponse(forecasts[key])
        return SavedResponse({'error': True, 'reason': f'No saved forecast for {key}.'}, 400)
    return get
