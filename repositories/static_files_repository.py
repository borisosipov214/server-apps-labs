from pathlib import Path
from aiofile import async_open


class StaticFilesRepository:
    def __init__(self, base_dir: Path):
        self._base_dir = base_dir

    async def read_text(self, filename: str) -> str:
        path = self._base_dir / filename
        async with async_open(path, mode="r", encoding="utf-8") as f:
            return await f.read()
