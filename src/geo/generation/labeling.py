"""Store review-only provenance and an explicit preview label."""

AI_STATUS = "PENDING_EXPORT_LABEL"


def metadata(is_mock: bool, *, external: bool = False) -> dict:
    return {
        "database_status": AI_STATUS,
        "visible_preview_label": "隔离预览 · 包含模拟生成内容"
        if is_mock
        else "隔离预览 · 外部模型候选稿"
        if external
        else "隔离预览 · 程序编辑候选稿",
        "content_explicit_label_applied": False,
        "file_metadata_label_applied": False,
        "publication_blocked": True,
    }
