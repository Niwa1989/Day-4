from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException


def register_exception_handlers(app):
    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        codes = {401: "unauthorized", 403: "forbidden", 404: "not_found", 409: "conflict", 422: "validation_error"}
        return JSONResponse(status_code=exc.status_code, headers=exc.headers,
                            content={"error": {"code": codes.get(exc.status_code, "http_error"),
                                               "message": str(exc.detail), "details": []}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Do not echo submitted password values into the error response.
        details = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content=jsonable_encoder({"error": {
            "code": "validation_error", "message": "Проверьте входные данные", "details": details}}))

    @app.exception_handler(IntegrityError)
    async def conflict(request, exc):
        return JSONResponse(status_code=409, content={"error": {
            "code": "conflict", "message": "Запись конфликтует с существующими данными", "details": []}})
