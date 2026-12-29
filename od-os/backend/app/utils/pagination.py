from typing import TypeVar, Generic, Sequence, List
from pydantic import BaseModel

T = TypeVar("T")

class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    size: int
    pages: int

def paginate(items: Sequence[T], total: int, page: int = 1, size: int = 20) -> PaginatedResponse[T]:
    pages = (total + size - 1) // size if size > 0 else 1
    return PaginatedResponse(
        items=list(items),
        total=total,
        page=page,
        size=size,
        pages=pages
    )


# Plain-list endpoints send one page; the total goes in a header.
PAGE_SIZE = 100
MAX_PAGE_SIZE = 5000


def page_of(query, response, skip: int, limit: int):
    if response is not None:
        response.headers["X-Total-Count"] = str(query.order_by(None).count())
    return query.offset(max(skip, 0)).limit(min(max(limit, 0), MAX_PAGE_SIZE)).all()
