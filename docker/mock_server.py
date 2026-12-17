#!/usr/bin/env python3
"""Local stand-in for the Scavenger Hunt website (scavenger-hunt.cs.utexas.edu).

Implements the four PHP endpoints that ScavengerHuntClient talks to, using the
request/response formats that scavenger_hunt_client.cpp expects:

  POST /script/get_tasks.php         hunt_name            -> <hunt><task ...><parameter .../></task></hunt>
  POST /script/upload_proof.php      image, email, pass_hash, instr_id, time -> "... Proof ID: <n>"
  POST /script/get_proof_status.php  id                   -> "1" (correct) / "0" (incorrect)
  POST /script/get_proof_material_url.php id              -> stored file name

Uploaded proofs are kept in the directory given by --store and summarised in
<store>/uploads.json so the demo client can check what actually arrived.
"""
import argparse
import cgi
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from xml.sax.saxutils import quoteattr  # nosec B406 (escapes output, parses nothing)

HUNT_NAME = "Demo Hunt"
TASKS = [
    {"name": "Find Object", "description": "Find an object and take a picture of it",
     "proof_format": "image", "proof_description": "picture of the object",
     "points": 10, "id": 101, "parameters": [("object", "mug")]},
    {"name": "Conduct Survey", "description": "Ask a person a question",
     "proof_format": "video", "proof_description": "video of the answer",
     "points": 25, "id": 102, "parameters": [("question", "What is your favourite colour?")]},
]
USERS = {"robot@example.org": "demo-password"}


def java_string_hash(text):
    """32-bit Java String.hashCode(), the hash used for pass_hash."""
    value = 0
    for char in text.encode():
        signed = char - 256 if char > 127 else char  # C++ side hashes signed chars
        value = (31 * value + signed) & 0xFFFFFFFF
    return value - (1 << 32) if value >= (1 << 31) else value


def hunt_xml(hunt_name):
    if hunt_name != HUNT_NAME:
        return "<hunt name=%s></hunt>" % quoteattr(hunt_name)
    parts = ["<hunt name=%s>" % quoteattr(hunt_name)]
    for task in TASKS:
        parts.append(
            "<task name=%s description=%s proof_format=%s proof_description=%s points=\"%d\" id=\"%d\">"
            % (quoteattr(task["name"]), quoteattr(task["description"]), quoteattr(task["proof_format"]),
               quoteattr(task["proof_description"]), task["points"], task["id"]))
        for name, value in task["parameters"]:
            parts.append("<parameter name=%s value=%s/>" % (quoteattr(name), quoteattr(value)))
        parts.append("</task>")
    parts.append("</hunt>")
    return "".join(parts)


class Handler(BaseHTTPRequestHandler):
    store = "."
    uploads = []

    def _form(self):
        return cgi.FieldStorage(fp=self.rfile, headers=self.headers,
                                environ={"REQUEST_METHOD": "POST",
                                         "CONTENT_TYPE": self.headers.get("Content-Type", "")})

    def _reply(self, body, code=200):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print("[mock_server] " + fmt % args, flush=True)

    def do_POST(self):
        form = self._form()
        if self.path == "/script/get_tasks.php":
            self._reply(hunt_xml(form.getfirst("hunt_name", "")))
        elif self.path == "/script/upload_proof.php":
            self._upload(form)
        elif self.path == "/script/get_proof_status.php":
            proof_id = int(form.getfirst("id", "-1"))
            known = any(u["id"] == proof_id for u in self.uploads)
            self._reply("1" if known else "0")
        elif self.path == "/script/get_proof_material_url.php":
            proof_id = int(form.getfirst("id", "-1"))
            names = [u["stored_as"] for u in self.uploads if u["id"] == proof_id]
            self._reply(names[0] if names else "", 200 if names else 404)
        else:
            self._reply("not found", 404)

    def _upload(self, form):
        email = form.getfirst("email", "")
        pass_hash = form.getfirst("pass_hash", "")
        if email not in USERS or str(java_string_hash(USERS[email])) != pass_hash:
            self._reply("Upload failed: bad credentials")
            return
        item = form["image"] if "image" in form else None
        if item is None or not item.filename:
            self._reply("Upload failed: no file")
            return
        payload = item.file.read()
        proof_id = 5000 + len(self.uploads)
        stored_as = "%d_%s" % (proof_id, os.path.basename(item.filename))
        with open(os.path.join(self.store, stored_as), "wb") as out:
            out.write(payload)
        record = {"id": proof_id, "email": email, "instr_id": int(form.getfirst("instr_id", "-1")),
                  "time": float(form.getfirst("time", "nan")), "filename": item.filename,
                  "stored_as": stored_as, "bytes": len(payload)}
        self.uploads.append(record)
        with open(os.path.join(self.store, "uploads.json"), "w") as out:
            json.dump(self.uploads, out, indent=1)
        self._reply("Upload successful. Proof ID: %d" % proof_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--store", required=True, help="directory for uploaded proofs")
    args = parser.parse_args()
    Handler.store = args.store
    server = HTTPServer(("127.0.0.1", args.port), Handler)
    print("[mock_server] listening on http://127.0.0.1:%d" % args.port, flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
