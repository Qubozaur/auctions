import logging

from django.db import DatabaseError, connection
from django.http import HttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@never_cache
@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        logger.exception("Baza danych nie odpowiada")
        return HttpResponse("baza niedostepna", status=503, content_type="text/plain")
    return HttpResponse("ok", content_type="text/plain")
