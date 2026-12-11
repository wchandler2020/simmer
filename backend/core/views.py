from django.db import connection
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def health(request):
    # Actually touch the database, so this endpoint reports "up" only if Postgres is reachable
    try:
        connection.ensure_connection()
        db_status = "ok"
    except Exception:
        db_status = "unreachable"

    status_code = 200 if db_status == "ok" else 503
    return Response({"status": "ok", "database": db_status}, status=status_code)
