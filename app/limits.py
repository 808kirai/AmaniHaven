import logging
import re

from starlette.exceptions import HTTPException

# request body cap and log redaction

# africa's talking callbacks and dashboard requests are a few kilobytes at most
max_body_bytes = 64 * 1024


class body_limit:
    # refuses bodies over the cap with 413, counting chunked bodies as they arrive
    def __init__(self, app, limit=max_body_bytes):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        for name, value in scope.get("headers", []):
            if name == b"content-length" and value.isdigit() and int(value) > self.limit:
                return await _too_large(send)
        seen = 0

        async def counted():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.limit:
                    raise _body_too_large()
            return message

        try:
            await self.app(scope, counted, send)
        except _body_too_large:
            await _too_large(send)


# an http error so fastapi's body parsing passes it on as 413 instead of a 400
class _body_too_large(HTTPException):
    def __init__(self):
        super().__init__(status_code=413, detail="Request too large")


async def _too_large(send):
    await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"text/plain")]})
    await send({"type": "http.response.body", "body": b"Request too large"})


class redact_query:
    # the access log prints each path with its query, which holds the webhook key and demo ids
    def filter(self, record):
        if isinstance(record.args, tuple):
            record.args = tuple(re.sub(r"\?.*", "?redacted", a) if isinstance(a, str) else a for a in record.args)
        return True


def redact_access_log():
    logging.getLogger("uvicorn.access").addFilter(redact_query())
