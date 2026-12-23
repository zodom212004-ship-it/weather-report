"""check.py: checks your code the way a reviewer would.

    python check.py

Each line says PASS or FAIL, and a FAIL line says what came back instead. It loads your files fresh every
time, so run it after each TODO. Checks that write files work in a temporary copy of the practice data,
so your own files stay as they are. You do not need to change this file.
"""
from __future__ import annotations

import builtins
import contextlib
import getpass
import importlib
import io
import os
import re
import shutil
import sys
import tempfile
import threading
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True          # no __pycache__ folders from the checks
OUT = sys.stdout                         # the terminal: your code's own prints are hidden during a check
LIMIT = 30                               # seconds one check may take
CHECKS: list[tuple[str, object]] = []
results: list[bool] = []


def no_typing(*args, **kwargs):
    raise EOFError('check.py cannot type into input() or getpass(): call them only inside main()')


builtins.input = no_typing
getpass.getpass = no_typing


class Skip(Exception):
    pass


class TooSlow(Exception):
    """A check ran past LIMIT (not Python's TimeoutError, which your own code may raise)."""


def check(name: str):
    """Register a check. Checks run in the order they are written."""
    def register(fn):
        CHECKS.append((name, fn))
        return fn
    return register


def expect(condition, message: str):
    if not condition:
        raise AssertionError(message)


def needs(value, what: str):
    if value is None:
        raise Skip(f'skipped: {what} did not work, so this cannot be tested yet')
    return value


def load(name: str):
    """Import one of your files fresh, so every check sees your latest code."""
    for loaded in [m for m in sys.modules if m == name or m.startswith(name + '.')]:
        del sys.modules[loaded]
    importlib.invalidate_caches()
    return importlib.import_module(name)


def workdir() -> Path:
    """A fresh temporary folder with a copy of data/, for checks that write files."""
    folder = Path(tempfile.mkdtemp(prefix='check-'))
    if (HERE / 'data').is_dir():
        shutil.copytree(HERE / 'data', folder / 'data')
    return folder


def short(value, size: int = 70) -> str:
    text = repr(value)
    return text if len(text) <= size else text[:size - 3] + '...'


def not_installed(err: BaseException) -> bool:
    """True when err is a missing package that requirements.txt lists (so pip install is the fix)."""
    path = HERE / 'requirements.txt'
    if not isinstance(err, ModuleNotFoundError) or not err.name or not path.exists():
        return False
    listed = {re.split(r'[<>=!~;\[\s]', line.strip(), maxsplit=1)[0].lower().replace('-', '_')
              for line in path.read_text(encoding='utf-8').splitlines() if line.strip() and line[0] != '#'}
    return err.name.split('.')[0].lower() in listed


def explain(err: BaseException) -> str:
    if isinstance(err, NotImplementedError):
        return f'not written yet: {err}' if str(err) else 'not written yet'
    if isinstance(err, (AssertionError, Skip, TooSlow)):
        return str(err)
    if not_installed(err):
        return f'{err}: turn on .venv, then run pip install -r requirements.txt'
    if isinstance(err, SyntaxError) and err.filename:
        return f'SyntaxError: {err.msg} ({Path(err.filename).name}, line {err.lineno})'
    frames = [f for f in traceback.extract_tb(err.__traceback__)
              if Path(f.filename).resolve().parent == HERE and Path(f.filename).name != 'check.py']
    where = f' ({Path(frames[-1].filename).name}, line {frames[-1].lineno})' if frames else ''
    return f'{type(err).__name__}: {err}{where}'


def run_one(fn) -> BaseException | None:
    """Run one check with a time limit."""
    outcome: list[BaseException | None] = []

    def target():
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                fn()
            outcome.append(None)
        except BaseException as err:  # noqa: BLE001  (a check reports every kind of error)
            outcome.append(err)

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(LIMIT)
    if worker.is_alive():
        return TooSlow(f'still running after {LIMIT} seconds: look for a loop that never ends')
    return outcome[0]


def say(text: str = ''):
    OUT.write(text + '\n')


# ---------------------------------------------------------------- the checks for this task
# The checks for Task 4: the weather report. They never use the internet: each check passes your functions
# a stand-in for requests.get that answers from the saved files in data/saved, or fails on purpose.
import json
import re

import requests

SAVED = HERE / 'data' / 'saved'


def w():
    return load('weather')


class Answer:
    """A stand-in for the Response that requests.get() returns."""

    def __init__(self, data=None, status_code=200):
        self.status_code, self._data = status_code, data

    def json(self):
        if self._data is None:
            raise requests.exceptions.JSONDecodeError('Expecting value', '<html>', 0)
        return self._data


class Stand:
    """A stand-in for requests.get: answers from the saved files (or does what it is told) and keeps a list
    of every call, so a check can see what your code asked for."""

    def __init__(self, fail=None, answer=None):
        self.calls, self.fail, self.answer = [], fail, answer
        self.saved = load('offline').saved_answers(str(SAVED))

    def __call__(self, url, params=None, timeout=None, **kwargs):
        self.calls.append({'url': url, 'params': dict(params or {}), 'timeout': timeout, **kwargs})
        if self.fail:
            raise self.fail
        if self.answer:
            return self.answer
        return self.saved(url, params=params, timeout=timeout)


def weather_error(m, fn, *words):
    try:
        got = fn()
    except m.WeatherError as err:
        for word in words:
            expect(word.lower() in str(err).lower(), f'the WeatherError message should mention {word!r}, got '
                   f'{str(err)!r}')
        return str(err)
    except Exception as err:      # noqa: BLE001
        raise AssertionError(f'expected a WeatherError with a plain message, got {type(err).__name__}: {err}')
    raise AssertionError(f'expected a WeatherError, but it returned {short(got)}')


def saved_forecast(key):
    return json.loads((SAVED / 'forecast.json').read_text(encoding='utf-8'))[key]


@check('describe() names weather codes, and copes with codes it does not know (done for you)')
def _():
    m = w()
    for code, want in [(0, 'clear sky'), (61, 'slight rain'), (95, 'thunderstorm'), (42, 'weather code 42')]:
        expect(m.describe(code) == want, f'describe({code}) should be {want!r}, got {short(m.describe(code))}')


@check('The saved answers in data/saved are there, in the service\'s own format')
def _():
    places = json.loads((SAVED / 'geocoding.json').read_text(encoding='utf-8'))
    expect({'pune', 'leh', 'leh, india'} <= set(places), 'data/saved/geocoding.json should have pune, leh and '
           'leh, india')
    expect('daily' in saved_forecast('18.52,73.86'), 'data/saved/forecast.json should have the Pune forecast')


@check('No API key or token is written in the code (keep it that way)')
def _():
    pattern = re.compile(r'(?i)(api[_-]?key|appid|token|secret)\s*[=:]\s*[\'"][A-Za-z0-9_\-]{12,}[\'"]')
    for path in sorted(HERE.glob('*.py')) + sorted(HERE.glob('*.md')):
        if path.name == 'check.py':
            continue
        hit = pattern.search(path.read_text(encoding='utf-8'))
        if hit:
            raise AssertionError(f'{path.name} seems to contain a key: {hit.group(0)[:20]}... Read it from an '
                                 'environment variable instead')


@check('TODO 1: get_json() returns the JSON, and passes the params and timeout=TIMEOUT')
def _():
    m = w()
    stand = Stand(answer=Answer({'results': [], 'ok': True}))
    got = m.get_json('https://example.com/api', {'name': 'Pune'}, stand)
    expect(got == {'results': [], 'ok': True}, f'expected the JSON answer as a dict, got {short(got)}')
    expect(len(stand.calls) == 1, f'expected one call to get(), saw {len(stand.calls)}')
    call = stand.calls[0]
    expect(call['params'] == {'name': 'Pune'}, f'get() should receive params={{"name": "Pune"}}, got {call["params"]}')
    expect(call['timeout'] == m.TIMEOUT, f'get() should receive timeout=TIMEOUT ({m.TIMEOUT}), got {call["timeout"]}: '
           'without a timeout, a slow service can make the program wait for ever')


@check('TODO 1: a slow service gives a WeatherError that says it did not answer in time')
def _():
    m = w()
    for fail in (requests.exceptions.ReadTimeout('read timed out'),
                 requests.exceptions.ConnectTimeout('connect timed out')):
        weather_error(m, lambda: m.get_json(m.FORECAST_URL, {}, Stand(fail=fail)), 'did not answer')


@check('TODO 1: no internet gives a WeatherError that says to check the connection')
def _():
    m = w()
    weather_error(m, lambda: m.get_json(m.FORECAST_URL, {}, Stand(fail=requests.exceptions.ConnectionError('down'))),
                  'internet')


@check('TODO 1: a refused request shows the service\'s reason; other failures name the status')
def _():
    m = w()
    reason = 'Latitude must be in range of -90 to 90. Given: 123.0.'
    weather_error(m, lambda: m.get_json(m.FORECAST_URL, {}, Stand(answer=Answer({'error': True, 'reason': reason}, 400))),
                  reason)
    weather_error(m, lambda: m.get_json(m.FORECAST_URL, {}, Stand(answer=Answer(None, 503))), '503')
    weather_error(m, lambda: m.get_json(m.FORECAST_URL, {}, Stand(answer=Answer(None, 200))), 'not JSON')


@check('TODO 2: find_place() asks with name, count 1, language en and format json, and returns a Place')
def _():
    m = w()
    stand = Stand()
    place = m.find_place('Pune', stand)
    expect(stand.calls and stand.calls[0]['url'] == m.GEOCODING_URL, 'find_place() should call GEOCODING_URL')
    expect(stand.calls[0]['params'] == {'name': 'Pune', 'count': 1, 'language': 'en', 'format': 'json'},
           f'unexpected params: {stand.calls[0]["params"]}')
    expect(isinstance(place, m.Place) and place.label() == 'Pune, Maharashtra, India',
           f'expected the Place for Pune, Maharashtra, India, got {short(place, 120)}')
    expect(abs(place.latitude - 18.51957) < 1e-6 and abs(place.longitude - 73.85535) < 1e-6,
           'the Place should keep the latitude and longitude from the answer')


@check('TODO 2: an unknown city or an empty name gives a clear WeatherError')
def _():
    m = w()
    weather_error(m, lambda: m.find_place('Pnue', Stand()), 'Pnue')
    stand = Stand()
    weather_error(m, lambda: m.find_place('   ', stand), 'city')
    expect(not stand.calls, 'with an empty name there is nothing to look up: do not call the service at all')


@check('TODO 3: get_forecast() asks for the current and daily values, timezone auto, for one day')
def _():
    m = w()
    stand = Stand()
    place = m.Place('Pune', 'Maharashtra', 'India', 18.51957, 73.85535)
    data = m.get_forecast(place, stand)
    expect(stand.calls and stand.calls[-1]['url'] == m.FORECAST_URL, 'get_forecast() should call FORECAST_URL')
    p = stand.calls[-1]['params']
    for key, want in [('latitude', 18.51957), ('longitude', 73.85535), ('current', ','.join(m.CURRENT)),
                      ('daily', ','.join(m.DAILY)), ('timezone', 'auto'), ('forecast_days', 1)]:
        expect(p.get(key) == want, f'params[{key!r}] should be {want!r}, got {short(p.get(key))}')
    expect(data['daily']['temperature_2m_max'] == [30.9], 'get_forecast() should return the JSON answer')


@check('TODO 3: an answer without a forecast in it gives a WeatherError')
def _():
    m = w()
    place = m.Place('Pune', 'Maharashtra', 'India', 18.51957, 73.85535)
    weather_error(m, lambda: m.get_forecast(place, Stand(answer=Answer({'latitude': 18.5, 'current': {}}))))


@check('TODO 4: make_report() shows the place, the temperatures, the chance of rain and the wind')
def _():
    m = w()
    place = m.Place('Pune', 'Maharashtra', 'India', 18.51957, 73.85535)
    report = m.make_report(place, saved_forecast('18.52,73.86'))
    expect(isinstance(report, str), f'make_report() should return text, got {short(report)}')
    for piece in ('Pune, Maharashtra, India', '24.6', 'mainly clear', '17.8', '30.9', '5%', '11.2 km/h'):
        expect(piece in report, f'the report should contain {piece!r}:\n{report}')


@check('TODO 4: units come from the answer, below-zero temperatures work, and a missing value says so')
def _():
    m = w()
    data = saved_forecast('34.17,77.58')
    data['current_units']['temperature_2m'] = '°F'
    report = m.make_report(m.Place('Leh', 'Ladakh', 'India', 34.16504, 77.58402), data)
    for piece in ('-6.4 °F', '-11.3', 'slight snowfall', 'not available'):
        expect(piece in report, f'the report should contain {piece!r}:\n{report}')


@check('TODO 5: weather_for() finds, fetches and reports; a country after a comma finds the right Leh')
def _():
    m = w()
    expect('Le Havre, Normandy, France' in m.weather_for('Leh', Stand()), 'weather_for("Leh") should report the '
           'place the service found first: Le Havre, France')
    report = m.weather_for('Leh, India', Stand())
    expect('Leh, Ladakh, India' in report and '-6.4' in report, f'weather_for("Leh, India") should report Leh, '
           f'Ladakh:\n{report}')


@check('TODO 5: an unknown city stops before the forecast, with the WeatherError passed on')
def _():
    m = w()
    stand = Stand()
    weather_error(m, lambda: m.weather_for('Pnue', stand), 'Pnue')
    expect(len(stand.calls) == 1, f'only the geocoding call should be made, saw {len(stand.calls)} calls')

# ---------------------------------------------------------------- run them
if __name__ == '__main__':
    say('Checking your code\n')
    for name, fn in CHECKS:
        err = run_one(fn)
        results.append(err is None)
        say(f'  {"PASS" if err is None else "FAIL"}  {name}')
        if err is not None:
            say(f'        {explain(err)}')
    passed = sum(results)
    say(f'\n{passed} of {len(results)} checks passed.')
    if passed == len(results):
        say('Your code does everything the checker tests. Now work through the test plan in the guide.')
    OUT.flush()
    os._exit(0 if passed == len(results) else 1)
