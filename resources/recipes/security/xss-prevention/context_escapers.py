"""Context-aware output escapers for XSS prevention.

Different output contexts need different escaping: HTML body, attributes,
JavaScript strings and URLs each have their own rules. Always escape on
output, never on storage.

Run: python context_escapers.py
"""

import html
import json
import urllib.parse


def escape_for_html(text: str) -> str:
    """Escape for HTML body context."""
    return html.escape(text, quote=True)


def escape_for_attribute(text: str) -> str:
    """Escape for HTML attribute context."""
    return html.escape(text, quote=True)


def escape_for_javascript(text: str) -> str:
    """Escape for JavaScript string context (JSON encoding)."""
    return json.dumps(text)


def escape_for_url(text: str) -> str:
    """Escape for URL parameter context."""
    return urllib.parse.quote(text, safe='')


def safe_url(url: str) -> str:
    """Validate URL protocol against an allowlist, then attribute-escape."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ('http', 'https', 'mailto', ''):
        return ''  # block javascript:, data:, vbscript:
    return escape_for_attribute(url)


_ESCAPERS = {
    "html": escape_for_html,
    "attribute": escape_for_attribute,
    "javascript": escape_for_javascript,
    "url": escape_for_url,
}


def safe_output(value: str, context: str = "html") -> str:
    """Apply context-appropriate escaping."""
    return _ESCAPERS.get(context, escape_for_html)(value)


if __name__ == "__main__":
    user_name = '<script>alert("xss")</script>'
    user_url = 'javascript:alert(1)'
    user_data = '{"key":"value</script><script>alert(1)</script>"}'

    print(f'<span>{safe_output(user_name, "html")}</span>')
    print(f'<a title="{safe_output(user_name, "attribute")}">link</a>')
    print(f'<script>var data = {safe_output(user_data, "javascript")};</script>')
    print(f'<a href="{safe_url(user_url)}">click</a>')
