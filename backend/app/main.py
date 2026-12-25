from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError

from app.api import agent, auth, chat, conversation, documents, memories, projects, repository, reviews
from app.core.config import settings
from app.core.exception_handlers import nexus_exception_handler
from app.core.exceptions import NexusException
from app.logging.middleware import LoggingMiddleware

app = FastAPI(title="Nexus Backend", version=settings.VERSION)
app.add_middleware(LoggingMiddleware)
app.add_exception_handler(NexusException, nexus_exception_handler)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Default validation details can echo passwords and uploaded content.
    return await nexus_exception_handler(
        request, NexusException("INVALID_REQUEST", "Invalid request fields.", 422)
    )


app.include_router(auth.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
for module in (chat, conversation, documents, memories, agent, repository, reviews):
    app.include_router(
        module.router,
        prefix="/api/v1/projects/{project_id}",
        dependencies=[Depends(projects.require_project)],
    )
