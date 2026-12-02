"""Mock agency account service for the Uniform support agent demo.

IMPORTANT: Uniform does not have agency accounts today. This service simulates
an accounts backend so the agent's verify, look up and update flow can be
demonstrated. All data is fake and held in memory only.

Run:   python3 server.py            (listens on port 8080, or $PORT)
Needs: Python 3.8+, no extra packages.

Endpoints
  POST /lookup_agency         {"account_id": "UF-1001", "email": "ops@testrecruitment.example.com"}
  POST /update_agency_details {"account_id": "...", "email": "...", "field": "...", "new_value": "..."}
  POST /check_file_support    {"file_type": "pdf", "size_mb": 3.2}   (no verification needed)
  GET  /health

Set API_KEY in the environment to require an X-API-Key header.
"""
import json
import os
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
API_KEY = os.environ.get("API_KEY", "")
MAX_FILE_MB = 10

with open(os.path.join(HERE, "agencies.json")) as f:
    AGENCIES = json.load(f)

STYLES = {"classic": "Classic", "executive": "Executive", "modern": "Modern", "minimal": "Minimal"}
UPDATABLE = {
    "consultant_name", "consultant_job_title", "contact_phone",
    "contact_email", "website", "footer_note", "default_style",
}
SUPPORTED_TYPES = {
    "pdf": "PDF", "docx": "Word (.docx)", "txt": "Text", "text": "Text",
    "jpg": "JPG", "jpeg": "JPG", "png": "PNG", "webp": "WEBP",
}


def norm(value):
    return re.sub(r"\s+", "", str(value or "")).lower()


def find_verified(account_id, email):
    record = AGENCIES.get(str(account_id or "").strip().upper().replace(" ", ""))
    if record and norm(record["email"]) == norm(email):
        return record
    return None


def lookup_agency(body):
    record = find_verified(body.get("account_id"), body.get("email"))
    if record is None:
        # Same response for unknown account and wrong email, so nothing leaks.
        return {"verified": False}
    return {
        "verified": True,
        "agency_name": record["agency_name"],
        "plan": record["plan"],
        "cvs_formatted_this_month": record["cvs_formatted_this_month"],
        "default_style": record["default_style"],
        "anonymise_by_default": record["anonymise_by_default"],
        "hide_contact_details_by_default": record["hide_contact_details_by_default"],
        "email_domain": record["email"].split("@", 1)[1],
        "phone_last_four": re.sub(r"\D", "", record["phone"])[-4:],
    }


def update_agency_details(body):
    record = find_verified(body.get("account_id"), body.get("email"))
    if record is None:
        return {"updated": False, "reason": "not_verified"}
    field = body.get("field")
    value = str(body.get("new_value", "")).strip()
    if field not in UPDATABLE:
        return {"updated": False, "reason": "unsupported_field"}
    if field == "default_style":
        style = STYLES.get(value.lower())
        if style is None:
            return {"updated": False, "reason": "unknown_style", "valid_styles": sorted(STYLES.values())}
        record[field] = style
    elif field == "contact_phone":
        if not (10 <= len(re.sub(r"\D", "", value)) <= 13):
            return {"updated": False, "reason": "invalid_phone"}
        record[field] = value
    elif field == "contact_email":
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            return {"updated": False, "reason": "invalid_email"}
        record[field] = value
    elif field == "website":
        if not re.fullmatch(r"(https?://)?[^\s/]+\.[^\s]+", value):
            return {"updated": False, "reason": "invalid_website"}
        record[field] = value
    else:
        if len(value) > 200:
            return {"updated": False, "reason": "too_long"}
        record[field] = value
    return {"updated": True, "field": field}


def check_file_support(body):
    raw_type = str(body.get("file_type", "")).strip().lower().lstrip(".")
    try:
        size_mb = float(body.get("size_mb"))
    except (TypeError, ValueError):
        return {"supported": False, "reason": "size_missing_or_invalid"}
    if raw_type not in SUPPORTED_TYPES:
        return {
            "supported": False,
            "reason": "file_type_not_supported",
            "supported_types": ["PDF", "Word (.docx)", "Text", "JPG", "PNG", "WEBP"],
        }
    if size_mb > MAX_FILE_MB:
        return {"supported": False, "reason": "file_too_large", "max_size_mb": MAX_FILE_MB}
    return {"supported": True, "type": SUPPORTED_TYPES[raw_type], "max_size_mb": MAX_FILE_MB}


ROUTES = {
    "/lookup_agency": lookup_agency,
    "/update_agency_details": update_agency_details,
    "/check_file_support": check_file_support,
}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"ok": True})
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self):
        if API_KEY and self.headers.get("X-API-Key") != API_KEY:
            self._send(401, {"error": "unauthorised"})
            return
        handler = ROUTES.get(self.path)
        if handler is None:
            self._send(404, {"error": "not_found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("body must be an object")
        except (ValueError, json.JSONDecodeError):
            self._send(400, {"error": "invalid_json"})
            return
        self._send(200, handler(body))

    def log_message(self, fmt, *args):
        # Keep personal details out of logs: only method and path.
        print("%s %s" % (self.command, self.path))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print("Listening on port %d" % port)
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()
