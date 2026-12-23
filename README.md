# Weather Report

A command-line program that looks up any city with the free Open-Meteo API and prints the temperature, the chance of rain and the wind, with a plain message for every error.

**Built for:** Workora Python Development, Task 4 (Weather Report from a Public API)

![The tool running in a terminal](screenshot.png)

## What it does

- Finds the city with the geocoding API, and narrows it with a country: "Leh, India"
- Fetches the weather now and today's forecast for that place, in its own time zone
- Prints temperature, chance of rain and wind speed in a readable report
- A plain message for an unknown city, no internet, a slow answer or a refused request
- Works offline with saved answers (--saved data/saved), which is also how it is tested
- Needs no API key, so there is no secret to leak

## Run it

1. Install Python 3.10 or newer.
2. Make a virtual environment and install requests: `pip install -r requirements.txt`.
3. Get the weather: `python weather.py Pune` (or `python weather.py "Leh, India"`).
4. Without the internet: `python weather.py Pune --saved data/saved`.
5. Run the checks: `python check.py`.

## How I checked it

- `python check.py` runs the checks that came with the task.
- By hand: ran it live for my city, tried a misspelt city (Pnue), and compared "Leh" with "Leh, India".

## Sample output

```
Pune, Maharashtra, India
  Now, 12:00      29.6 °C, clear sky
  Humidity        25%
  Wind now        8.9 km/h
  Today, 23 Dec   17.3 °C to 31.6 °C, partly cloudy
  Chance of rain  0%
  Wind up to      11.2 km/h
Weather data by Open-Meteo.com
```

## Errors it handles

- Unknown city: says no place with that name was found, and suggests adding the country.
- No internet: asks you to check your internet connection.
- Slow answer: stops after 10 seconds and says the service did not answer in time.

## Data

Weather data by [Open-Meteo.com](https://open-meteo.com/), under the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) licence. The API is free for non-commercial use and needs no key.

## What this project taught me

I learned how to call a web API with requests and read its JSON answer. Handling failures such as timeouts, no internet and unknown cities took more thought than the request itself. Next, I would like to add a three-day forecast.
