# BleepOff backend — first Spotify proof of concept

This local proof of concept uses Spotify OAuth Authorization Code with PKCE. It does not need a Client Secret.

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

The app opens at `http://127.0.0.1:8888`. Choose **Connect Spotify**, approve the single requested permission, then choose **Show currently playing track**.

The access and refresh tokens are held in memory only and are cleared when the process stops. This is intentional for the first local prototype. Do not expose this development server to the public internet.

## Current limitations

- Local desktop proof of concept only; no Android or Windows installer yet.
- Reads track metadata only. It does not capture, download, alter, or stream audio.
- Matching clean/explicit versions is the next milestone.
