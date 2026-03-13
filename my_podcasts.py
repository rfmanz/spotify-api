"""List your saved/liked podcasts (shows) on Spotify."""

import json
import sys
from urllib.parse import parse_qs, urlencode, urlparse

import requests

CLIENT_ID = "7fb1be85577a44a99036ae5afeded772"
CLIENT_SECRET = "fc05d3027d754b149c8d8d82aca9daee"
REDIRECT_URI = "http://127.0.0.1:8888/callback"
SCOPE = "user-library-read"
TOKEN_CACHE = ".spotify_token.json"


def raise_for_spotify_error(resp: requests.Response):
    try:
        detail = resp.json()
    except ValueError:
        detail = resp.text.strip()

    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        if detail:
            raise requests.HTTPError(f"{exc}: {detail}", response=resp) from exc
        raise


def get_token_via_auth_code(code: str) -> dict:
    resp = requests.post(
        "https://accounts.spotify.com/api/token",
        auth=(CLIENT_ID, CLIENT_SECRET),
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
        },
    )
    raise_for_spotify_error(resp)
    return resp.json()


def refresh_token(refresh: str) -> dict:
    resp = requests.post(
        "https://accounts.spotify.com/api/token",
        auth=(CLIENT_ID, CLIENT_SECRET),
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh,
        },
    )
    raise_for_spotify_error(resp)
    data = resp.json()
    # Spotify may or may not return a new refresh token
    if "refresh_token" not in data:
        data["refresh_token"] = refresh
    return data


def load_cached_token() -> dict | None:
    try:
        with open(TOKEN_CACHE) as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def save_token(token_data: dict):
    with open(TOKEN_CACHE, "w") as f:
        json.dump(token_data, f)


def build_auth_url() -> str:
    return "https://accounts.spotify.com/authorize?" + urlencode({
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPE,
    })


def extract_auth_code(value: str) -> str:
    if value.startswith("https://accounts.spotify.com/authorize"):
        raise SystemExit(
            "Paste the redirect URL after approving access, not the Spotify authorize URL."
        )

    if value.startswith("http://") or value.startswith("https://"):
        code = parse_qs(urlparse(value).query).get("code", [None])[0]
        if not code:
            raise SystemExit("No authorization code found in the redirect URL.")
        return code

    return value


def get_access_token(code: str | None = None) -> str:
    cached = load_cached_token()
    if cached and "refresh_token" in cached:
        try:
            token_data = refresh_token(cached["refresh_token"])
            save_token(token_data)
            return token_data["access_token"]
        except Exception:
            pass  # fall through to full auth

    if not code:
        auth_url = build_auth_url()
        print("Open this URL in your browser to authorize:\n")
        print(auth_url)
        print("\nRegister this exact redirect URI in the Spotify dashboard first if needed:\n")
        print(REDIRECT_URI)
        print("\nAfter authorizing, copy the full redirect URL and re-run:")
        print('  uv run python my_podcasts.py "PASTE_REDIRECT_URL_HERE"')
        raise SystemExit(0)

    token_data = get_token_via_auth_code(extract_auth_code(code))
    save_token(token_data)
    return token_data["access_token"]


def main():
    code = sys.argv[1] if len(sys.argv) > 1 else None
    token = get_access_token(code)
    headers = {"Authorization": f"Bearer {token}"}

    print("\nFetching your saved podcasts...\n")
    shows = []
    url = "https://api.spotify.com/v1/me/shows?limit=50"
    while url:
        resp = requests.get(url, headers=headers)
        raise_for_spotify_error(resp)
        data = resp.json()
        shows.extend(data["items"])
        url = data.get("next")

    if not shows:
        print("No saved podcasts found.")
        return

    print(f"Found {len(shows)} saved podcast(s):\n")
    for i, item in enumerate(shows, 1):
        show = item["show"]
        print(f"  {i}. {show['name']}")


if __name__ == "__main__":
    main()
