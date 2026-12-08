import time
from rest_framework_simplejwt.authentication import JWTAuthentication
from modules.logs.services.log_service import LogService


def _resolver_identificador_usuario(request) -> str:
    """Obtiene el usuario autenticado por sesión Django o por token JWT Bearer."""
    if getattr(request, 'user', None) and request.user.is_authenticated:
        return str(request.user)
    auth_header = request.META.get('HTTP_AUTHORIZATION', '')
    if auth_header.startswith('Bearer '):
        try:
            resultado = JWTAuthentication().authenticate(request)
            if resultado is not None:
                user, _ = resultado
                return str(user)
        except Exception:
            pass
    return 'Anonymous'


class AuditLogMiddleware:
    """
    Middleware that intercepts HTTP requests and asynchronously/synchronously records audit logs.
    """
    def __init__(self, get_response):
        self.get_response = get_response
        self.log_service = LogService()

    def __call__(self, request):
        start_time = time.time()
        response = self.get_response(request)
        duration_ms = round((time.time() - start_time) * 1000, 2)

        # Do not log static files or internal health checks
        if not request.path.startswith('/static/') and not request.path.startswith('/favicon.ico'):
            user_id = _resolver_identificador_usuario(request)
            forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR', '')
            ip = forwarded_for.split(',')[0].strip() if forwarded_for else request.META.get('REMOTE_ADDR')

            try:
                self.log_service.record_http_event(
                    method=request.method,
                    path=request.path,
                    status_code=response.status_code,
                    duration_ms=duration_ms,
                    user_identifier=user_id,
                    ip_address=ip
                )
            except Exception:
                # Middleware should never crash the user request on logging failure
                pass

        return response
