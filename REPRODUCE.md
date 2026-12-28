# 独立复核

## 第四代联合验收

在 Python 3.12 下运行 `python -I -S scripts/v4_portable.py` 可用标准库核对首要终点。安装锁定依赖后运行 `python -m scripts.v4_recount research/review/engine-v4` 和 `python -m pytest -q tests/unit/test_v4_scope.py`。工作台在 Windows 运行 `./Start-GEO.ps1`。参照[实验输入与边界](research/review/engine-v4/07.md)和[浏览器验收](research/review/engine-v4/09.md)。公开包不含模型、原文和原始回执。

仓库根目录用 Python 3.12 运行 `python scripts/geo_review.py check`，只需标准库。安装锁定依赖后用 `python scripts/geo_review.py stats` 比较 288 项原统计。详见[方法与口径](research/review/mvp001/16_reproduction_guide.md)和[程序](scripts/geo_review.py)。全模型重跑依赖授权输入、校验过的本机模型、PostgreSQL 和 pgvector。

## 工作台演练

在已准备好本机依赖的 Windows 隔离环境执行 [Start-GEO.ps1](Start-GEO.ps1)，结束用 [Stop-GEO.ps1](Stop-GEO.ps1)。参照[工作台说明](docs/mvp.md)，用 [W01](research/review/article-cases/W01.md) 原文与两问进入文章诊断、查询与证据图、生成候选与逐题对照。比较事实、策略和阻断项，确认仅分段后恢复版本。[浏览器步骤](tests/integration/studio_mvp_browser.py) · [截图](research/review/article-cases/README.md)。

[页面与样式](src/geo/studio/web) · [接口调用和差异](src/geo/studio/web/deep3.js) · [审核](src/geo/studio/web/review2.js) · [实验](src/geo/studio/web/lab2.js) · [后端](src/geo/studio/mvp_api.py)。核对 12 个 Web 文件，只有 deep3.js 需补版本。导出报告含正文，保留本机。
