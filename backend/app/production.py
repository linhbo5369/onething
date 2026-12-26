from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.main import app


DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"

if not (DIST_DIR / "index.html").is_file():
    raise RuntimeError("Frontend build not found.")


app.mount(
    "/assets",
    StaticFiles(directory=DIST_DIR / "assets"),
    name="frontend-assets",
)


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend(full_path: str):
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")

    requested_file = (DIST_DIR / full_path).resolve()

    if not requested_file.is_relative_to(DIST_DIR.resolve()):
        raise HTTPException(status_code=404, detail="File not found")

    if requested_file.is_file():
        return FileResponse(requested_file)

    return FileResponse(DIST_DIR / "index.html")