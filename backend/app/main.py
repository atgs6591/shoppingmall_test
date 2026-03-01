from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI, Query, UploadFile, File, Form
from fastapi.responses import FileResponse

from app.schemas import SearchRequest, MoreRequest
from app.services.search_service import SearchService
from app.services.image_style_service import infer_style_from_image
from app.services.image_llm_service import infer_style_with_gpt
from app.services.image_similarity_service import rerank_by_image_similarity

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
async def image_search(image: UploadFile = File(...), gender: str = Form("auto")):
    data = await image.read()
    if not data:
        return {"ok": False, "error": "empty file"}

    inferred = infer_style_with_gpt(data, gender_hint=gender)
    if not inferred.get("ok"):
        inferred = infer_style_from_image(data, image.filename, gender_hint=gender)
        inferred["note"] = f"{inferred.get('note','')} (GPT 미사용: {inferred.get('error','fallback')})"

    req = SearchRequest(
        query=inferred["query"],
        sites=["musinsa", "29cm", "zigzag"],
        sort="popular",
        limit_per_site=30,
        include_reviews=True,
    )
    searched = await service.search(req)
    raw_items = []
    for r in searched.results:
        for it in r.items:
            obj = it.model_dump()
            obj["site"] = r.site
            raw_items.append(obj)

    reranked = rerank_by_image_similarity(data, raw_items, top_k=60)

    return {
        "ok": True,
        "query": inferred["query"],
        "tags": inferred.get("tags", {}),
        "note": f"{inferred.get('note', '')} · 이미지 유사도 재정렬 적용",
        "items": reranked,
    }
