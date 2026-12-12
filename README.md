# Mera Cloud Agent — demo

Mobile-friendly beginner demo. Python standard library only. Uses Gemini API with arithmetic, UTC time, optional Tavily web search and public-page extraction, uploads of TXT/MD/CSV/text PDF/XLSX, and generation of TXT/PDF/basic XLSX files. Each question is independent. No GitHub integration, long-term memory, shell access or tool installation is implemented. Do not expose it to untrusted users as a production service.

## Free deployment on Render
1. Create a new **public** GitHub repository and upload these files. Never commit keys, passwords, chat logs or user documents.
2. Sign up to Render, select **New > Web Service**, connect the GitHub repository and pick the **Free** instance. Build command: `pip install -r requirements.txt`; start command: `python server.py`.
3. In Render's **Environment** settings add `GEMINI_API_KEY` (your Google AI Studio key), `AGENT_PASSWORD` (a long random password, 16+ characters), and optionally `GEMINI_MODEL` (an API model your project can use with tool calling; default `gemini-3.5-flash-lite`). Save as secret environment values, never in GitHub. Do not paste secrets in chat.
4. Deploy and open the HTTPS URL. Enter your access password and try `1250 * 34`. Confirm the Tool label says `calculate`.

Render Free spins down after inactivity, and its local filesystem is ephemeral. There is no durable chat storage. Google free quota/model availability can change or be unavailable. Free-tier model providers may use content under their terms: do not enter sensitive data. Review provider terms and billing before enabling paid plans.

## Security and scope
This demo has a shared access password, but no full account system, brute-force protection or per-user quotas. It is **not** a production security boundary. Use a strong unique random access password and avoid sensitive data. For real deployment, add managed authentication, request rate limiting, safe session management and security review. Avoid public signup or exposing API keys in the browser.

Dynamic installation and arbitrary command execution are intentionally not implemented. They need a separate disposable, isolated sandbox, network/permission restrictions, approval workflow and quotas; they must never run in the web server process. This starter is not a general-purpose autonomous agent.

## Local tests
`python -m unittest discover -s tests -v`

## Optional web tools
Create a Tavily account, review free-plan limits and terms, and set `TAVILY_API_KEY` in Render Environment, never in GitHub. Search and public page extraction require checking Web in the UI; searches/URLs are sent to Tavily and resulting content to Gemini. Do not send private URLs or secrets. External pages and uploads may contain prompt injection; this demo is not an adequate isolation boundary for sensitive information. Uploaded text is sent to Gemini and upload is mutually exclusive with web access on a given request.

File limits: 2 MB uploads, PDF up to 30 pages (text only, no OCR), XLSX first three sheets / 200 rows / 20 columns, extracted text truncated at 30,000 characters. Download links and uploaded files do not persist after the session or restart. Report PDF uses standard fonts and may not support all scripts. XLSX creation accepts simple tab-separated text, not a full formatting engine.

## Staged Google login, history and read-only GitHub (configuration required)
This version supports explicit `AUTH_MODE=password` (default), `hybrid` for transition, and `google`. Only enable `google` after testing the correct Google account in hybrid. `hybrid` keeps the legacy password as an additional way in until migration is finished. To use Google mode set `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `OWNER_GOOGLE_EMAIL` and `AUTH_MODE`; the server verifies the token against Supabase Auth and matches the confirmed Google identity to the configured owner. Never put Google client secrets or Supabase service-role/secret keys in the browser or repository.

Create the table using `storage-schema.sql` after reviewing it. RLS uses the user's JWT so users can read/insert/delete their own messages. The app stores message text and answers but not uploaded files. Stored history is displayed, but it is not yet passed to the model as conversation context. Clearing history requires confirmation. Free-provider availability and retention are not guaranteed; backups are the owner's responsibility. Google sessions and automatically generated searches are subject to provider terms.

Optional `GITHUB_READ_TOKEN`: a fine-grained, expiring read-only token scoped ONLY to the private `agent-read-practice` repository. Never paste tokens in chat or the public repo. The server has only a GET helper restricted to that fixed repo, and blocks web tools on requests that access the private repo. This is not GitHub write access. Do not enable GitHub read for an unprotected public app. User confirmation, robust audit/rate limits, production-grade authentication, isolation, backups, and a security review are still needed before any sensitive use.
