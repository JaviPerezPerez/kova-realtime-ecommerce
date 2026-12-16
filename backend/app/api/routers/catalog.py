from typing import Annotated

from fastapi import APIRouter, Query, status
from postgrest.exceptions import APIError
from postgrest.types import ReturnMethod

from app.api.deps import CurrentUser, PublicClient, UserClient
from app.core.errors import Forbidden
from app.repositories.catalog import CatalogRepository
from app.schemas import catalog as s

router = APIRouter(tags=["catálogo"])


@router.get("/categories", response_model=list[s.Category])
async def list_categories(client: PublicClient):
    return await CatalogRepository(client).categories()


@router.get("/products", response_model=s.CatalogPage)
async def list_products(client: PublicClient, filters: Annotated[s.CatalogFilters, Query()]):
    items, total = await CatalogRepository(client).list_products(filters)
    return {"items": items, "total": total, "page": filters.page, "page_size": filters.page_size}


@router.get("/search/suggestions", response_model=list[s.Suggestion])
async def suggestions(
    client: PublicClient,
    q: Annotated[str, Query(min_length=2, max_length=100)],
    limit: Annotated[int, Query(ge=1, le=10)] = 6,
):
    return await CatalogRepository(client).suggest(q, limit)


@router.get("/products/{slug}", response_model=s.ProductDetail)
async def product_detail(slug: str, client: PublicClient):
    return await CatalogRepository(client).product_by_slug(slug)


@router.get("/products/{slug}/reviews", response_model=list[s.Review])
async def product_reviews(
    slug: str,
    client: PublicClient,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
):
    repo = CatalogRepository(client)
    return await repo.reviews(await repo.product_id_by_slug(slug), limit, offset)


@router.post("/products/{slug}/reviews", status_code=status.HTTP_204_NO_CONTENT)
async def create_review(slug: str, review: s.ReviewCreate, user: CurrentUser, client: UserClient):
    product_id = await CatalogRepository(client).product_id_by_slug(slug)
    payload = {**review.model_dump(), "product_id": str(product_id), "user_id": str(user.id)}
    try:
        # returning=minimal: user_id no es legible, un RETURNING * sería denegado.
        await client.from_("reviews").insert(payload, returning=ReturnMethod.minimal).execute()
    except APIError as exc:
        if exc.code == "42501":
            raise Forbidden("Solo puedes opinar sobre productos que ya has recibido") from exc
        raise
