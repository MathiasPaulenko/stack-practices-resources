"""CSP with per-request nonces for inline scripts (Flask).

Inline scripts/styles run only when they carry the request's nonce —
injected scripts have no way to know it.

Run: pip install flask && python csp_nonce_flask.py
"""

import secrets

from flask import Flask, render_template_string

app = Flask(__name__)


@app.route('/')
def index():
    # Unique nonce per request
    nonce = secrets.token_urlsafe(16)
    csp = (
        "default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}'; "
        f"style-src 'self' 'nonce-{nonce}'; "
        "img-src 'self' data: https:; "
        "connect-src 'self' https://api.example.com; "
        "object-src 'none'; "
        "base-uri 'self'"
    )
    response = app.make_response(render_template_string(
        '''<!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style nonce="{{ nonce }}">
                body { font-family: sans-serif; }
            </style>
        </head>
        <body>
            <h1>Hello</h1>
            <script nonce="{{ nonce }}">
                console.log("Safe inline script");
            </script>
        </body>
        </html>''',
        nonce=nonce,
    ))
    response.headers['Content-Security-Policy'] = csp
    return response


if __name__ == '__main__':
    app.run(debug=False)
