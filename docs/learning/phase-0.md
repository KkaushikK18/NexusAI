# Reading the health path

Start at apps/web/app/page.tsx and follow the server-side request to apps/api/nexus/main.py. Compare /health, which runs entirely inside the process, with /ready, which calls nexus/probes.py. Restarting a healthy API during a database outage would waste capacity. A readiness failure lets a router withdraw traffic while the process stays alive.

asyncio.gather schedules two independent I/O operations together. With separate two-second deadlines, waiting time is bounded by the slower probe. Each request opens short-lived connections. This keeps lifecycle management simple but frequent probes can consume database slots. At higher traffic, measure probe frequency and consider pooling or briefly sharing recent results.

The tests inject dependency results at the FastAPI boundary, then exercise the HTTP status and body. The live demonstration in the README checks actual network connections. A useful interview exercise is to predict both endpoints and the UI after stopping Redis, then explain how the request ID helps locate that observation without logging credentials.
