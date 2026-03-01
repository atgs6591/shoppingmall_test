from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI, Query, UploadFile, File
from fastapi.responses import FileResponse

from app.schemas import SearchRequest, MoreRequest
from app.services.search_service import SearchService
from app.services.image_style_service import infer_style_from_image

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


@app.post("/more")
async def more(req: MoreRequest):
    return await service.more(req)


@app.post("/image-search")
async def image_search(image: UploadFile = File(...)):
    data = await image.read()
    if not data:
        return {"ok": False, "error": "empty file"}
    inferred = infer_style_from_image(data, image.filename)
    return {"ok": True, **inferred}
