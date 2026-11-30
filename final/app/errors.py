"""Errores públicos del servicio: no incluyen respuestas ni claves del proveedor."""


class ServiceError(Exception):
    def __init__(self, code, message, status_code=503):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
