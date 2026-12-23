import logging

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.exceptions import NexusException
from app.logging.context import get_request_id
from app.logging.logger import logger


async def nexus_exception_handler(
    request: Request,
    exc: NexusException,
):

    request_id = get_request_id()

    logger.log(
        logging.ERROR if exc.status_code >= 500 else logging.WARNING,
        "application_error "
        "request_id=%s "
        "code=%s "
        "message=%s",
        request_id,
        exc.code,
        exc.message,
    )

    return JSONResponse(
        status_code=exc.status_code,
        headers={"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "request_id": request_id,
            }
        },
    )