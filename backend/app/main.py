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

    primary_query = inferred["query"]
    req = SearchRequest(
        query=primary_query,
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

    # 결과가 너무 적으면 쿼리를 완화해서 재시도
    if len(raw_items) < 8:
        tags = inferred.get("tags", {})
        relaxed_item = tags.get("item")
        if relaxed_item in {None, "", "기타"}:
            relaxed_item = "니트"
        relaxed_query = f"{tags.get('gender','여자')} {tags.get('color','그레이')} {relaxed_item}".strip()

        req2 = SearchRequest(
            query=relaxed_query,
            sites=["musinsa", "29cm", "zigzag"],
            sort="popular",
            limit_per_site=30,
            include_reviews=True,
        )
        searched2 = await service.search(req2)
        raw_items = []
        for r in searched2.results:
            for it in r.items:
                obj = it.model_dump()
                obj["site"] = r.site
                raw_items.append(obj)
        inferred["query"] = relaxed_query
        inferred["note"] = f"{inferred.get('note', '')} (검색결과 부족으로 완화 쿼리 적용)"

    reranked = rerank_by_image_similarity(data, raw_items, top_k=60)

    return {
        "ok": True,
        "query": inferred["query"],
        "tags": inferred.get("tags", {}),
        "note": f"{inferred.get('note', '')} · 이미지 유사도 재정렬 적용",
        "items": reranked,
    }
