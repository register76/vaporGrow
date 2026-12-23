# Solar Intelligence

The overview refreshes GET /api/solar every minute independently of sensor data.
Default site is central Tampa (27.95, -82.46). To override it, set both
VAPORGROW_LATITUDE and VAPORGROW_LONGITUDE in the web service environment.
Use decimal degrees, west negative. This installation uses America/New_York
and accepts 24–50° N and 90–66° W for Eastern-time gardens. Invalid or partial
settings return HTTP 503. The endpoint omits coordinates but event times can
still suggest the approximate location.

## Deployment

Restart vaporgrow after updating code or settings. Verify locally with
`curl -fsS http://127.0.0.1:8000/api/solar`. In the existing read-only
grow.vaporwarelabs.org Nginx server add this exact route alongside /api/weather.
Keep existing access controls and method restrictions.

```nginx
location = /api/solar {
    proxy_pass http://127.0.0.1:8000;
    proxy_cache off;
}
```

Run `sudo nginx -t && sudo systemctl reload nginx` after backing up the site
configuration. Check the dashboard through the authenticated site. For rollback
restore the previous site config, validate and reload, then restore the prior
application release and restart it.

## Interpretation

Times ending in _ms are UTC epoch milliseconds. Daylight runs from sunrise
inclusive to sunset exclusive. change_seconds compares today with yesterday.
Elevation is geometric in degrees. Dawn and dusk cover civil twilight down
to −6°. Night includes darker twilight. Calculations use the
[USNO solar approximation](https://aa.usno.navy.mil/faq/sun_approx) and a
[standard horizon](https://www.gml.noaa.gov/grad/solcalc/calcdetails.html)
of −0.833°. Events are estimates for an unobstructed horizon. Clouds, local
shade, atmospheric variability and panel orientation affect actual light.
No external requests, sensor writes or control actions are involved.
