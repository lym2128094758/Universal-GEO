"""Bounded, ephemeral workbench requests. No inference payloads are persisted."""

from threading import Event, Lock
from uuid import UUID

from fastapi import HTTPException


def install(app, store):
    from geo.studio.models8 import inventory, service

    guard = Lock()
    active = {}

    @app.get("/api/models8")
    def capabilities():
        return inventory()

    @app.post("/api/models8")
    def inference(p: dict):
        space = p["space"]
        if not isinstance(space, str) or not store.read("_", "project", space):
            raise PermissionError()
        action = p.get("action")
        if action == "unload":
            with guard:
                if active:
                    raise HTTPException(409, "仍有本机任务，请先取消或等待完成")
                return service.unload()
        key = (space, str(UUID(str(p["request"]))))
        with guard:
            if action == "cancel":
                flag = active.get(key)
                if not flag:
                    raise HTTPException(404, "该项目没有对应的运行中任务")
                flag.set()
                return {"status": "CANCELLING"}
            if action != "infer":
                raise ValueError("操作无效")
            if key in active or len(active) >= 3:
                raise HTTPException(409, "本机任务队列已满或请求重复")
            cancel = active[key] = Event()
        try:
            pdf = p.get("pdf")
            if pdf is not None:
                from geo.studio.scan62 import infer_page

                if (
                    p.get("task") != "ocr"
                    or not isinstance(pdf, dict)
                    or set(pdf) != {"data", "page"}
                ):
                    raise ValueError("请选择 PDF 页面识别")
                return infer_page(
                    service,
                    **pdf,
                    space=space,
                    language=p.get("query", ""),
                    cancel=cancel,
                )
            return service.infer(
                p["task"],
                p["texts"],
                space=space,
                query=p.get("query", ""),
                cancel=cancel,
                timeout=150,
                backend=p.get("backend", "default"),
            )
        except InterruptedError:
            return {"status": "CANCELLED", "production": False}
        except TimeoutError:
            raise HTTPException(408, "本机推理超时，未写入文章") from None
        except (OSError, RuntimeError, ImportError):
            raise HTTPException(
                503, "本机后端未就绪或模型未通过校验，请检查能力清单"
            ) from None
        finally:
            with guard:
                active.pop(key, None)
