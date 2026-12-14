# Architecture

## MVP flow
1. Read the currently visible track metadata from a supported client surface.
2. Normalize title, artist, album and duration.
3. Query the BleepOff mapping service.
4. If an approved alternative exists, present its Spotify URI/link to the user.
5. Let the user open/play the alternative through Spotify's supported interface.

## Important constraint
The Spotify Web API and client surfaces do not provide a general-purpose mechanism to replace the protected audio stream currently playing inside the official app. The first MVP therefore focuses on detection, matching and user-directed navigation.
