from hmac import compare_digest
from secrets import token_urlsafe

from authlib.common.errors import AuthlibBaseError
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from httpx2 import HTTPError
from joserfc.errors import JoseError

from src.auth.services.google import (
    GOOGLE_ISSUER,
    GOOGLE_TOKEN_ISSUERS,
    InvalidGoogleResponse,
    get_google_client,
    transaction_value,
)
from src.core.settings import get_settings

router = APIRouter(prefix="/auth", tags=["auth"])
AUTH_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
LOGIN_TRANSACTION_KEY = "oauth_session"


@router.get("/login", response_class=RedirectResponse, status_code=302)
async def login(request: Request) -> RedirectResponse:
    settings = get_settings()
    secret = token_urlsafe(32)
    try:
        google = get_google_client(settings)
        authorization = await google.create_authorization_url(
            redirect_uri=str(settings.google_redirect_uri),
            state=transaction_value(secret, b"state"),
            nonce=transaction_value(secret, b"nonce"),
            code_verifier=transaction_value(secret, b"pkce"),
        )
    except (InvalidGoogleResponse, HTTPError, AuthlibBaseError, ValueError):
        raise HTTPException(
            502, "Google sign-in is unavailable", headers=AUTH_HEADERS
        ) from None

    request.session[LOGIN_TRANSACTION_KEY] = secret
    return RedirectResponse(authorization["url"], status_code=302, headers=AUTH_HEADERS)


@router.get("/callback", response_class=JSONResponse)
async def callback(
    request: Request,
    state: str = "",
    code: str | None = None,
    error: str | None = None,
) -> JSONResponse:
    settings = get_settings()
    secret = request.session.get(LOGIN_TRANSACTION_KEY)
    if not isinstance(secret, str) or not compare_digest(
        state.encode(), transaction_value(secret, b"state").encode()
    ):
        raise HTTPException(400, "Invalid login state", headers=AUTH_HEADERS)

    request.session.pop(LOGIN_TRANSACTION_KEY)
    if error or not code:
        response = JSONResponse({"detail": "Authorization was not completed"}, status_code=400)
    else:
        try:
            google = get_google_client(settings)
            token = await google.fetch_access_token(
                redirect_uri=str(settings.google_redirect_uri),
                code=code,
                code_verifier=transaction_value(secret, b"pkce"),
            )
            identity = await google.parse_id_token(
                token,
                nonce=transaction_value(secret, b"nonce"),
                claims_options={
                    "iss": {"values": GOOGLE_TOKEN_ISSUERS},
                    "aud": {"values": [settings.google_client_id]},
                },
            )
            subject = identity.get("sub") if identity else None
            if not isinstance(subject, str) or not subject:
                raise InvalidGoogleResponse("Missing Google subject")
            response = JSONResponse({"issuer": GOOGLE_ISSUER, "subject": subject})
        except (AuthlibBaseError, JoseError):
            response = JSONResponse({"detail": "Google sign-in failed"}, status_code=401)
        except (InvalidGoogleResponse, HTTPError, ValueError):
            response = JSONResponse(
                {"detail": "Invalid Google sign-in response"}, status_code=502
            )

    response.headers.update(AUTH_HEADERS)
    return response
