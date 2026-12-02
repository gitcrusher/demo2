import os
from uuid import UUID

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from postgrest import APIError
from supabase import Client, create_client

load_dotenv()

app = Flask(__name__)

supabase_url = os.environ.get("SUPABASE_URL")
supabase_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY")
if not supabase_url or not supabase_key:
    raise RuntimeError("Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in .env")

supabase: Client = create_client(supabase_url, supabase_key)


@app.after_request
def add_cors_headers(response):
    """Allow browser clients hosted at any origin to call this API."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


def valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def api_error(error, status=500):
    message = getattr(error, "message", str(error))
    return jsonify({"error": message}), status


@app.get("/")
def index():
    return jsonify({"message": "Events API", "endpoints": [
        "GET /api/events",
        "GET /api/events/<id>",
        "POST /api/registrations",
        "GET /api/me/registrations?user_id=<uuid>",
        "GET /api/events/<id>/registrations?organizer_id=<uuid>",
    ]})


@app.get("/api/events")
def list_events():
    try:
        response = supabase.table("events").select("*").execute()
        return jsonify(response.data)
    except APIError as error:
        return api_error(error)


@app.get("/api/events/<event_id>")
def get_event(event_id):
    event_id = valid_uuid(event_id)
    if not event_id:
        return jsonify({"error": "event id must be a UUID"}), 400
    try:
        response = supabase.table("events").select("*").eq("id", event_id).limit(1).execute()
        if not response.data:
            return jsonify({"error": "Event not found"}), 404
        return jsonify(response.data[0])
    except APIError as error:
        return api_error(error)


@app.post("/api/registrations")
def create_registration():
    payload = request.get_json(silent=True) or {}
    user_id = valid_uuid(payload.get("user_id"))
    event_id = valid_uuid(payload.get("event_id"))
    if not user_id or not event_id:
        return jsonify({"error": "JSON body must include valid user_id and event_id UUIDs"}), 400

    try:
        event_response = supabase.table("events").select("id, capacity, status").eq("id", event_id).limit(1).execute()
        if not event_response.data:
            return jsonify({"error": "Event not found"}), 404
        event = event_response.data[0]
        existing = (supabase.table("registrations").select("id")
                    .eq("user_id", user_id).eq("event_id", event_id).limit(1).execute())
        if existing.data:
            return jsonify({"error": "User is already registered for this event"}), 409

        registrations = supabase.table("registrations").select("id").eq("event_id", event_id).execute()
        capacity = event.get("capacity")
        if capacity is not None and len(registrations.data) >= int(capacity):
            return jsonify({"error": "Event is full"}), 409

        created = supabase.table("registrations").insert({
            "user_id": user_id,
            "event_id": event_id,
        }).execute()
        return jsonify(created.data[0] if created.data else {}), 201
    except APIError as error:
        # A unique constraint on (user_id, event_id) also protects concurrent requests.
        message = getattr(error, "message", str(error))
        if "duplicate" in message.lower() or "unique" in message.lower():
            return jsonify({"error": "User is already registered for this event"}), 409
        return api_error(error)


@app.get("/api/me/registrations")
def my_registrations():
    user_id = valid_uuid(request.args.get("user_id"))
    if not user_id:
        return jsonify({"error": "user_id query parameter must be a UUID"}), 400
    try:
        response = (supabase.table("registrations")
                    .select("*, events(*)").eq("user_id", user_id).execute())
        return jsonify(response.data)
    except APIError as error:
        return api_error(error)


@app.get("/api/events/<event_id>/registrations")
def event_registrations(event_id):
    event_id = valid_uuid(event_id)
    organizer_id = valid_uuid(request.args.get("organizer_id"))
    if not event_id or not organizer_id:
        return jsonify({"error": "event id and organizer_id must be UUIDs"}), 400
    try:
        event_response = (supabase.table("events").select("id, organizer_id")
                          .eq("id", event_id).limit(1).execute())
        if not event_response.data:
            return jsonify({"error": "Event not found"}), 404
        if event_response.data[0].get("organizer_id") != organizer_id:
            return jsonify({"error": "Only the event organizer may view attendees"}), 403
        response = (supabase.table("registrations")
                    .select("*, users(id, email)").eq("event_id", event_id).execute())
        return jsonify(response.data)
    except APIError as error:
        return api_error(error)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
