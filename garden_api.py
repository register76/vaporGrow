"""GJ-003B. Scoped, authenticated garden reads and manual submissions."""
import os
import sqlite3

from fastapi import APIRouter, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool

from garden_journal import Activity, Conflict, Entry, Source, history, save


def identify(request):
    path = os.environ.get("VAPORGROW_GARDEN_ACCESS")
    if not path:
        raise HTTPException(503, "Garden access unavailable")
    from garden_access import authenticate, load_access
    return authenticate(load_access(path), request.headers.getlist("cf-access-jwt-assertion"))


class GardenRoute(APIRoute):
    """Authenticate before FastAPI parses any journal input."""
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def guarded(request: Request):
            try:
                user = await run_in_threadpool(identify, request)
                request.state.gardener = user
                if request.method == "POST":
                    headers = request.headers
                    if (not user.can_write or headers.getlist("origin") != [user.access.origin]
                            or headers.getlist("x-vaporgrow-journal") != ["1"]):
                        raise HTTPException(403, "Garden write denied")
                    types = headers.getlist("content-type")
                    if len(types) != 1 or types[0].split(";")[0].strip().lower() != "application/json":
                        raise HTTPException(415, "JSON required")
                    if (not headers.get("content-length", "").isdecimal()
                            or int(headers["content-length"]) > 65536
                            or len(await request.body()) > 65536):
                        raise HTTPException(413, "Entry too large")
                response = await handle(request)
            except Conflict:
                response = JSONResponse({"detail": "Request ID already used"}, 409)
            except (RequestValidationError, ValueError, OverflowError):
                response = JSONResponse({"detail": "Invalid garden request"}, 422)
            except (sqlite3.Error, KeyError):
                response = JSONResponse({"detail": "Garden unavailable"}, 503)
            except HTTPException as exc:
                response = JSONResponse({"detail": exc.detail}, exc.status_code)
            response.headers["Cache-Control"] = "private, no-store"
            return response
        return guarded


def present(row, user):
    item = {k: v for k, v in row.items() if k not in ("actor", "request_id")}
    item["mine"] = row["actor"] == user.email
    if user.role == "administrator":
        item["actor"] = row["actor"]
    return item


def garden_router(database):
    router = APIRouter(prefix="/api/garden", route_class=GardenRoute)

    @router.get("/me")
    def me(request: Request):
        user = request.state.gardener
        return {"email": user.email, "role": user.role, "can_write": user.can_write,
                "site_id": user.access.site_id, "bed_id": user.access.bed_id}

    @router.get("/entries")
    def entries(request: Request, season_id: int | None = None, plant_id: int | None = None,
                activity: Activity | None = None, source: Source | None = None,
                limit: int = 50, before_date: str | None = None, before_id: int | None = None):
        user = request.state.gardener
        page = history(database, site_id=user.access.site_id, bed_id=user.access.bed_id,
                       season_id=season_id, plant_id=plant_id, activity=activity, source=source,
                       limit=limit, before_date=before_date, before_id=before_id)
        return {"items": [present(row, user) for row in page["items"]], "next": page["next"]}

    @router.post("/entries")
    def submit(request: Request, entry: Entry):
        user = request.state.gardener
        if (entry.site_id, entry.bed_id) != (user.access.site_id, user.access.bed_id):
            raise HTTPException(403, "Garden write denied")
        return present(save(database, entry.model_dump(), actor=user.email), user)

    return router
