# API

Run from repository root after installing `backend/requirements.txt`:

```bash
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8001
```

- `GET /health`: backend/model status.
- `GET /categories`: five initial DarkGuard target categories.
- `GET /model-info`: model availability and limitations.
- `POST /analyze`: accepts `page_url`, `page_title`, and `elements[]` with `element_id`, `tag`, `text`, `context`, `visible`, and optional `selector`/metadata.

The analysis endpoint currently returns findings from the contextual rule engine. The trained binary classifier is loaded and reported as available but is not used to map binary predictions to target categories.
