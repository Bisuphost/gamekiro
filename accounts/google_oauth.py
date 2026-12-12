import secrets
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.urls import reverse

AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
REQUEST_TIMEOUT_SECONDS = 10

STATE_SESSION_KEY = "google_oauth_state"
REDIRECT_URI_SESSION_KEY = "google_oauth_redirect_uri"
NEXT_SESSION_KEY = "google_oauth_next"


class GoogleOAuthError(Exception):
    """Raised for any failure in the sign-in-with-Google exchange, with a message safe to show the user."""


def is_enabled():
    return bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET)


def build_redirect_uri(request):
    return request.build_absolute_uri(reverse("accounts:google-callback"))


def start(request, next_url=""):
    """Stash CSRF state + the post-login redirect, return the URL to send the browser to."""
    state = secrets.token_urlsafe(24)
    redirect_uri = build_redirect_uri(request)
    request.session[STATE_SESSION_KEY] = state
    request.session[REDIRECT_URI_SESSION_KEY] = redirect_uri
    request.session[NEXT_SESSION_KEY] = next_url
    params = {
        "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return f"{AUTHORIZATION_URL}?{urlencode(params)}"


def finish(request):
    """Validate the callback and exchange the auth code for a verified Google profile.

    Returns (profile_dict, next_url). Raises GoogleOAuthError on any failure —
    callers should show exc's message to the user and send them back to login.
    Session state is always cleared, whether this succeeds or raises.
    """
    expected_state = request.session.pop(STATE_SESSION_KEY, None)
    redirect_uri = request.session.pop(REDIRECT_URI_SESSION_KEY, None)
    next_url = request.session.pop(NEXT_SESSION_KEY, "")

    if request.GET.get("error"):
        raise GoogleOAuthError("Google sign-in was cancelled.")

    state = request.GET.get("state")
    if not expected_state or not state or not secrets.compare_digest(state, expected_state):
        raise GoogleOAuthError("Your Google sign-in session expired — please try again.")

    code = request.GET.get("code")
    if not code or not redirect_uri:
        raise GoogleOAuthError("Google sign-in didn't complete — please try again.")

    try:
        token_response = requests.post(
            TOKEN_URL,
            data={
                "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
                "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        token_response.raise_for_status()
        access_token = token_response.json()["access_token"]

        userinfo_response = requests.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        userinfo_response.raise_for_status()
        profile = userinfo_response.json()
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise GoogleOAuthError("Couldn't reach Google — please try again.") from exc

    if not profile.get("sub") or not profile.get("email"):
        raise GoogleOAuthError("Google didn't return an account — please try again.")

    return profile, next_url
