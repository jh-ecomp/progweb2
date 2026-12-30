from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def aluno_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.eh_aluno:
            raise PermissionDenied("Acesso restrito a alunos.")
        return view_func(request, *args, **kwargs)

    return _wrapped


def professor_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.eh_professor:
            raise PermissionDenied("Acesso restrito a professores.")
        return view_func(request, *args, **kwargs)

    return _wrapped
