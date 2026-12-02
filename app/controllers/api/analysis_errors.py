"""Map plain domain failures to the same JSON contract in both Lab 5 APIs."""
from contextlib import contextmanager
from fastapi import HTTPException
from app.errors import InvalidQueryError, UnknownAlgorithmError, UnknownIndicatorError


@contextmanager
def domain_errors_as_http():
    try:
        yield
    except (UnknownIndicatorError, UnknownAlgorithmError) as error:
        raise HTTPException(404, str(error)) from error
    except InvalidQueryError as error:
        raise HTTPException(422, str(error)) from error
