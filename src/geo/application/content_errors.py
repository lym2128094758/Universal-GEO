"""Safe errors for the WP04 boundary."""


class ContentError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def forbidden() -> ContentError:
    return ContentError(
        403, "ERR_TENANT_FORBIDDEN", "Resource is not accessible in this tenant."
    )


def invalid(message: str = "Request fields are invalid.") -> ContentError:
    return ContentError(422, "ERR_SCHEMA_INVALID", message)
