# Mera Cloud Agent — demo

Mobile-friendly beginner demo. Python standard library only. Uses Gemini API with two narrowly scoped tools: basic arithmetic and current UTC time. Each question is independent. **No web search, file upload, GitHub integration, long-term memory, shell access or tool installation is implemented.** Do not expose it to untrusted users as a production service.

## Free deployment on Render
1. Create a new **public** GitHub repository and upload these files. Never commit keys, passwords, chat logs or user documents.
2. Sign up to Render, select **New > Web Service**, connect the GitHub repository and pick the **Free** instance. Build command: `python -m compileall -q server.py`; start command: `python server.py`.
3. In Render's **Environment** settings add `GEMINI_API_KEY` (your Google AI Studio key), `AGENT_PASSWORD` (a long random password, 16+ characters), and optionally `GEMINI_MODEL` (an API model your project can use with tool calling; default `gemini-3.5-flash-lite`). Save as secret environment values, never in GitHub. Do not paste secrets in chat.
4. Deploy and open the HTTPS URL. Enter your access password and try `1250 * 34`. Confirm the Tool label says `calculate`.

Render Free spins down after inactivity, and its local filesystem is ephemeral. There is no durable chat storage. Google free quota/model availability can change or be unavailable. Free-tier model providers may use content under their terms: do not enter sensitive data. Review provider terms and billing before enabling paid plans.

## Security and scope
This demo has a shared access password, but no full account system, brute-force protection or per-user quotas. It is **not** a production security boundary. Use a strong unique random access password and avoid sensitive data. For real deployment, add managed authentication, request rate limiting, safe session management and security review. Avoid public signup or exposing API keys in the browser.

Dynamic installation and arbitrary command execution are intentionally not implemented. They need a separate disposable, isolated sandbox, network/permission restrictions, approval workflow and quotas; they must never run in the web server process. This starter is not a general-purpose autonomous agent.

## Local tests
`python -m unittest discover -s tests -v`
