# BleepOff roadmap

## Phase 1 — Spotify connection
- Register a Spotify developer application.
- Implement OAuth authorization.
- Read the currently playing track using the official Web API.
- Handle no playback, expired authorization, and API limits.

## Phase 2 — Clean/explicit matching
- Normalize track and artist names.
- Search for possible alternate versions.
- Compare title, artist, duration, album, and version labels.
- Show a confidence score and require confirmation for uncertain matches.

## Phase 3 — Personal mappings
- Save user-approved clean-to-original track mappings.
- Let users edit and remove mappings.

## Phase 4 — Clients
- Validate the workflow in a desktop client.
- Evaluate Android support and platform limitations.

## Boundaries
BleepOff will use supported Spotify APIs and links. It will not bypass DRM, intercept protected audio, or alter Spotify audio content.
