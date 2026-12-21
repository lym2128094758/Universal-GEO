"""数据库就绪检查。"""

from collections.abc import Callable


def database_health(probe: Callable[[], bool]) -> dict[str, str]:
    return {"database": "up" if probe() else "down"}
