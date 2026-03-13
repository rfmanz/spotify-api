"""Fetch the last 40 episodes of Top Traders Unplugged from Spotify."""

import json
import requests

CLIENT_ID = "7fb1be85577a44a99036ae5afeded772"
CLIENT_SECRET = "fc05d3027d754b149c8d8d82aca9daee"


def get_access_token():
    resp = requests.post(
        "https://accounts.spotify.com/api/token",
        data={
            "grant_type": "client_credentials",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        },
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def search_show(token, query):
    resp = requests.get(
        "https://api.spotify.com/v1/search",
        headers={"Authorization": f"Bearer {token}"},
        params={"q": query, "type": "show", "limit": 5},
    )
    resp.raise_for_status()
    return resp.json()["shows"]["items"]


def get_show_episodes(token, show_id, limit=40):
    episodes = []
    url = f"https://api.spotify.com/v1/shows/{show_id}/episodes"
    params = {"limit": min(limit, 50), "market": "US"}
    while url and len(episodes) < limit:
        resp = requests.get(url, headers={"Authorization": f"Bearer {token}"}, params=params)
        resp.raise_for_status()
        data = resp.json()
        episodes.extend(data["items"])
        url = data.get("next")
        params = None  # next URL has params built in
    return episodes[:limit]


def main():
    token = get_access_token()

    shows = search_show(token, "Top Traders Unplugged")
    if not shows:
        print("Show not found!")
        return

    show = shows[0]
    print(f"Show: {show['name']}")
    print(f"Publisher: {show.get('publisher', 'N/A')}")
    print(f"ID: {show['id']}\n")
    print("=" * 80)

    episodes = get_show_episodes(token, show["id"], limit=40)

    results = []
    for i, ep in enumerate(episodes, 1):
        desc = ep.get("description", "No description available.")
        # Truncate description to first ~300 chars at a word boundary
        if len(desc) > 300:
            desc = desc[:300].rsplit(" ", 1)[0] + "..."
        results.append({
            "number": i,
            "date": ep["release_date"],
            "name": ep["name"],
            "description": desc,
        })

    # Save to JSON
    output_file = "top_traders_last40.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(results)} episodes to {output_file}\n")

    # Print concise summary
    for r in results:
        print(f"#{r['number']:>2} | {r['date']} | {r['name']}")
        print(f"     {r['description'][:200]}")
        print()


if __name__ == "__main__":
    main()
