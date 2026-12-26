from fastapi import FastAPI

app = FastAPI(
    title="Smart Solar Microgrid API",
    description="A student project API for simulated solar microgrid monitoring.",
    version="0.1.0",
)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
