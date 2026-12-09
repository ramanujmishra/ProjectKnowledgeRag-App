# Project Knowledge Q&A (RAG)

Upload documents, then ask questions. Answers come only from your documents.

## Run locally (PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:OPENAI_API_KEY = "<your key>"   # set in your own shell, never in code
streamlit run app.py
```

Optional local settings (same terminal, before starting):
- `$env:APP_PASSWORD = "<password>"` turns on the password screen.
- `$env:S3_BUCKET = "<bucket>"` turns on S3 backup (needs AWS credentials locally).
- `$env:DATA_DIR = "<folder>"` changes where the search data is stored.

## How it works
1. Upload: text is extracted and cut into ~1000-character chunks.
2. Chunks are turned into numbers (embeddings) and saved in a local ChromaDB folder.
3. Question: the 5 most similar chunks are found and sent to OpenAI with your question.
4. The model answers using only those chunks; sources are shown.

## Files
- `rag.py` - the logic (swap the model call in `ask()` to change provider)
- `storage.py` - optional S3 backup of the original files
- `app.py` - the web page and password screen
- `Dockerfile`, `docker-compose.yml`, `Caddyfile` - run on a server with HTTPS
- `.env.example` - the settings the server needs

## Where data lives
| What | Where |
|---|---|
| Search data | `DATA_DIR` (server: `/data/chroma_db` on the permanent disk) |
| Original files | S3 bucket `S3_BUCKET`, under `uploads/` |
| Rebuild | If the search data is empty at startup, it is rebuilt from S3 |

## Deploy on one EC2 server (outline)
1. Create a private S3 bucket, and an IAM role for the server that can read/write only that bucket.
2. Launch EC2 (`t3.small` or larger, ~20 GB disk, role attached). Open ports 80 and 443; SSH only from your IP.
3. Install Docker, copy this folder to the server, `sudo mkdir /data`.
4. Copy `.env.example` to `.env`, fill it in, `chmod 600 .env`.
5. `docker compose up -d --build`
6. Point your domain (e.g. DuckDNS) at the server's Elastic IP. Caddy gets the HTTPS certificate automatically.

Limits: one server, one shared password, everyone sees the same documents.
