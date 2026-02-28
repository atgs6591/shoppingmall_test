from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from app.schemas import SearchRequest
from app.services.search_service import SearchService

app = FastAPI(title="fashion-finder", version="0.1.0")
service = SearchService()
FRONTEND_INDEX = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


@app.get("/")
async def index():
    return FileResponse(FRONTEND_INDEX)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/search")
async def search(req: SearchRequest):
    return await service.search(req)


@app.get("/product")
async def product(url: str = Query(..., description="product url")):
    return {
        "note": "MVP scaffold: site adapter detail fetch will be wired here.",
        "product_url": url,
    }


@app.get("/more")
async def more(site: str, cursor: str):
    return {
        "note": "MVP scaffold: cursor pagination endpoint.",
        "site": site,
        "cursor": cursor,
    }
