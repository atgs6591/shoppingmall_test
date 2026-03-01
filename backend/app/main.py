from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone
import json
from fastapi import FastAPI, Query, UploadFile, File, Form
from fastapi.responses import FileResponse

from app.schemas import SearchRequest, MoreRequest
from app.services.search_service import SearchService
from app.services.image_llm_service import infer_style_with_gpt
from app.services.image_similarity_service import rerank_by_image_similarity

app = FastAPI(title="fashion-finder", version="0.1.0")
service = SearchService()
FRONTEND_INDEX = Path(__file__).resolve().parents[2] / "frontend" / "index.html"
IMAGE_SEARCH_HISTORY = Path(__file__).resolve().parents[2] / "logs" / "image-search-history.jsonl"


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
async def image_search(
    image: UploadFile = File(...),
    gender: str = Form("auto"),
    category: str = Form("auto"),
):
    data = await image.read()
    if not data:
        return {"ok": False, "error": "empty file"}

    inferred = infer_style_with_gpt(data, gender_hint=gender)
    if not inferred.get("ok"):
        return {"ok": False, "error": f"gpt_inference_failed: {inferred.get('error', 'unknown')}"}

    tags = inferred.get("tags", {})
    if category and category != "auto":
        tags["item"] = category
        inferred["tags"] = tags
        inferred["query"] = f"{tags.get('gender','여자')} {tags.get('color','그레이')} {tags.get('pattern','무지')} {category}".strip()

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

    # 로컬 히스토리 저장(사용자에게는 미노출)
    IMAGE_SEARCH_HISTORY.parent.mkdir(parents=True, exist_ok=True)
    with IMAGE_SEARCH_HISTORY.open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "filename": image.filename,
                    "gender": gender,
                    "category": category,
                    "query": inferred.get("query"),
                    "tags": inferred.get("tags", {}),
                    "result_count": len(reranked),
                },
                ensure_ascii=False,
            )
            + "\n"
        )

    return {
        "ok": True,
        "query": inferred["query"],
        "tags": inferred.get("tags", {}),
        "note": f"{inferred.get('note', '')} · 이미지 유사도 재정렬 적용",
        "items": reranked,
    }
