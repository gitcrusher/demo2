# Events API

Flask API backed by Supabase. Deploy this folder as the Render service root, or connect the repository and set the Render **Root Directory** to `backend`.

## Render setup

The included `render.yaml` defines a Python web service. Render installs `requirements.txt` and starts the app with Gunicorn. Set these environment variables in the Render service settings:

- `SUPABASE_URL`
- `SUPABASE_PUBLISHABLE_KEY`

The `.env` file is for local development and is excluded from Git. Do not upload credentials to a public repository.

## Run locally

Create a `.env` file with the two variables above, install dependencies with `pip install -r requirements.txt`, then run `python app.py`.

## Routes

- `GET /api/events`
- `GET /api/events/<event_id>`
- `POST /api/registrations` with JSON `{ "user_id": "<uuid>", "event_id": "<uuid>" }`
- `GET /api/me/registrations?user_id=<uuid>`
- `GET /api/events/<event_id>/registrations?organizer_id=<uuid>`

The API allows cross-origin requests and does not authenticate callers. Configure Supabase table access policies to permit the operations this API performs.
