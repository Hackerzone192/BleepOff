# Spotify integration

## First proof of concept
1. Authorize the user with Spotify OAuth.
2. Request only the `user-read-currently-playing` scope initially.
3. Call `GET /v1/me/player/currently-playing`.
4. Display track name, artists, album, and Spotify URL.
5. Handle HTTP 204 (nothing currently playing), 401, 403, and 429.

Official reference: https://developer.spotify.com/documentation/web-api/reference/get-the-users-currently-playing-track

## Matching
Spotify metadata may not reliably identify every edited version. Treat explicit/clean labels as signals, compare multiple metadata fields, and show uncertainty to the user.

## Playback boundary
Use Spotify's supported links and playback functionality only. Do not bypass DRM, capture protected audio, or modify Spotify content.
