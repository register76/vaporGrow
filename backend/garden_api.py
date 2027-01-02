"""GJ-003B. Scoped, authenticated garden reads and manual submissions."""
import os
import sqlite3

from fastapi import APIRouter, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from backend import devices, garden_calendar, garden_photos as photos, photo_album
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool

from backend.garden_journal import Activity, Conflict, Entry, Source, history, save, Edit, revise, revisions


def identify(request):
    path = os.environ.get("VAPORGROW_GARDEN_ACCESS")
    if not path:
        raise HTTPException(503, "Garden access unavailable")
    from backend.garden_access import authenticate, load_access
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
                    mime = types[0].split(";")[0].strip().lower() if len(types) == 1 else ""
                    upload = self.path.endswith("/photos")
                    if mime not in (photos.TYPES if upload else {"application/json"}):
                        raise HTTPException(415, "Unsupported content type")
                    limit = photos.MAX_BYTES if upload else 65536
                    length = headers.get("content-length", "")
                    if not length.isdecimal() or int(length) > limit:
                        raise HTTPException(413, "Request too large")
                    if upload:
                        data = bytearray()
                        async for chunk in request.stream():
                            if len(data) + len(chunk) > limit:
                                raise HTTPException(413, "Photo too large")
                            data.extend(chunk)
                        request.state.photo = (data, mime)
                    elif len(await request.body()) > limit:
                        raise HTTPException(413, "Entry too large")
                response = await handle(request)
            except Conflict:
                response = JSONResponse({"detail": "Request ID already used"}, 409)
            except (RequestValidationError, ValueError, OverflowError):
                response = JSONResponse({"detail": "Invalid garden request"}, 422)
            except (sqlite3.Error, KeyError, OSError):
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

    devices.install(router, database)
    photo_album.install(router, database)
    garden_calendar.install(router, database)

    @router.get("/me")
    def me(request: Request):
        user = request.state.gardener
        return {"photos": photos.enabled(), "email": user.email, "role": user.role, "can_write": user.can_write,
                "site_id": user.access.site_id, "bed_id": user.access.bed_id}

    @router.get("/entries")
    def entries(request: Request, season_id: int | None = None, plant_id: int | None = None,
                activity: Activity | None = None, source: Source | None = None,
                limit: int = 50, before_date: str | None = None, before_id: int | None = None,
                revisions_for: int | None = None):
        user = request.state.gardener
        if revisions_for is not None:
            changes = revisions(database, revisions_for, user.access.site_id, user.access.bed_id)
            return [{"previous": present(row, user), "edited_utc": instant,
                     "editor": editor if user.role == "administrator" else
                     ("You" if editor == user.email else "Another gardener")}
                    for row, editor, instant in changes]
        page = history(database, site_id=user.access.site_id, bed_id=user.access.bed_id,
                       season_id=season_id, plant_id=plant_id, activity=activity, source=source,
                       limit=limit, before_date=before_date, before_id=before_id)
        photos.add_counts(page["items"])
        return {"items": [present(row, user) for row in page["items"]], "next": page["next"]}

    @router.get("/album/entries/{entry}")
    def album_entry(request: Request, entry: int):
        from backend.garden_journal import get_entry
        user = request.state.gardener
        row = get_entry(database, entry, user.access.site_id, user.access.bed_id)
        if row is None:
            raise HTTPException(404, "Entry unavailable")
        photos.add_counts([row])
        return present(row, user)

    @router.post("/entries")
    def submit(request: Request, entry: Entry | Edit):
        user = request.state.gardener
        if (entry.site_id, entry.bed_id) != (user.access.site_id, user.access.bed_id):
            raise HTTPException(403, "Garden write denied")
        if isinstance(entry, Edit):
            try:
                return present(revise(database, entry, actor=user.email,
                                      administrator=user.role == "administrator"), user)
            except PermissionError:
                raise HTTPException(403, "Garden edit denied")
            except Conflict:
                raise HTTPException(409, "Entry changed. Refresh before editing again.")
        return present(save(database, entry.model_dump(), actor=user.email), user)

    def key(request, entry):
        return photos.entry_key(database, entry, request.state.gardener.access)

    @router.get("/entries/{entry}/photos")
    def list_photos(request: Request, entry: int):
        return photos.photos(key(request, entry))

    @router.post("/entries/{entry}/photos")
    def add_photo(request: Request, entry: int):
        return photos.store(key(request, entry), *request.state.photo)

    @router.get("/entries/{entry}/photos/{digest}/{size}")
    def get_photo(request: Request, entry: int, digest: str, size: str):
        data = photos.read(key(request, entry), digest, size)
        return Response(data, media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff"})

    return router
