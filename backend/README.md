# BleepOff backend — local Spotify prototype

This proof of concept uses Spotify OAuth Authorization Code with PKCE. It does not need a Client Secret.

## Run

1. Install Python 3.10 or newer.
2. Copy the repository-root `.env.example` to `.env`.
3. Put your Spotify **Client ID** in `.env`. Do not add a Client Secret.
4. Confirm the Spotify Dashboard Redirect URI is exactly `http://127.0.0.1:8888/callback`.
5. From the repository root run:

```bash
python -m pip install -r backend/requirements.txt
python backend/app.py
```

Open `http://127.0.0.1:8888`, connect Spotify, and approve the currently-playing-track permission.

## Features in this prototype

- Spotify PKCE sign-in and token refresh.
- Read the currently playing track.
- Search Spotify for possible explicit versions and rank candidates by title, artist, and duration similarity.
- Save a chosen clean-to-explicit replacement in a local SQLite database.
- View and remove saved replacements at **My replacements**.

The database file `bleepoff.sqlite3` is created in the repository root on first use and is ignored by Git. It stays on this computer; it is not synced to GitHub. OAuth tokens are held in memory only and are cleared when the process stops.

## Limitations

- Local desktop proof of concept only; no Android or Windows installer yet.
- Matching is heuristic. Review candidates before saving; a high score is not a guarantee.
- Reads metadata and links only. It does not capture, download, alter, or stream audio.
- Do not expose this development server to the public internet.
