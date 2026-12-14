# Server

Create a Google OAuth client with application type **Web application**. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in the repo-root `.env` using `.env.example` as a reference. Add `GOOGLE_REDIRECT_URI` to the client's **Authorized redirect URIs**. The default is `http://localhost:8000/auth/callback`.

Set `SESSION_SECRET_KEY` to a random signing key of at least 32 characters. Generate one with `openssl rand -hex 32` and use the same key across server processes.

From `server/`, run `uv run --env-file ../.env server` and open `http://localhost:8000/auth/login` in a browser. The callback returns the verified Google issuer and subject as JSON. Starlette's session middleware signs the temporary login cookie. It expires after ten minutes or when the callback processes the authorization result.
