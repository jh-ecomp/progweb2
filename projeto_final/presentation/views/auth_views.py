from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from domain.entities import (
    CURSOS_DISPONIVEIS,
    StatusAceiteBanca,
    StatusInscricao,
    StatusProjeto,
)
from domain.exceptions import DomainError, PermissionDeniedError
from infrastructure.models import (
    Banca,
    InscricaoProjeto,
    MatriculaTurma,
)
from services import auth_service


@login_required
def home_view(request):
    """Redireciona para a página inicial conforme o perfil e vínculos ativos."""
    if request.user.eh_professor:
        return redirect("turmas_lista")

    aluno = request.user.aluno
    vinculo_projeto = (
        InscricaoProjeto.objects.filter(
            aluno=aluno,
            status=StatusInscricao.ACEITA.value,
            projeto__status=StatusProjeto.ATIVO.value,
            projeto__turma__encerrada=False,
        )
        .select_related("projeto")
        .first()
    )
    if vinculo_projeto is not None:
        return redirect("projeto_detalhe", projeto_id=vinculo_projeto.projeto_id)

    matricula_ativa = (
        MatriculaTurma.objects.filter(aluno=aluno, turma__encerrada=False)
        .order_by("-id")
        .first()
    )
    if matricula_ativa is not None:
        return redirect("turma_detalhe", turma_id=matricula_ativa.turma_id)

    return redirect("turmas_lista")


def _usuario_possui_perfil(user) -> bool:
    return not user.is_superuser and (hasattr(user, "aluno") or hasattr(user, "professor"))


def login_view(request):
    if request.user.is_authenticated and _usuario_possui_perfil(request.user):
        return redirect("home")
    email_informado = ""
    if request.method == "POST":
        email_informado = request.POST.get("email", "")
        try:
            usuario = auth_service.autenticar_usuario(
                request,
                email=email_informado,
                senha=request.POST.get("senha", ""),
            )
            login(request, usuario)
            return redirect("home")
        except DomainError as exc:
            messages.error(request, str(exc))
    return render(request, "auth/login.html", {"email_informado": email_informado})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")


def cadastro_aluno_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form_data = {}
    if request.method == "POST":
        form_data = request.POST.dict()
        try:
            aluno = auth_service.cadastrar_aluno(
                matricula=request.POST.get("matricula", ""),
                nome=request.POST.get("nome", ""),
                curso=request.POST.get("curso", ""),
                email=request.POST.get("email", ""),
                senha=request.POST.get("senha", ""),
            )
            login(request, aluno.usuario)
            messages.success(request, "Conta de aluno criada com sucesso.")
            return redirect("home")
        except DomainError as exc:
            messages.error(request, str(exc))
    return render(
        request,
        "auth/cadastro_aluno.html",
        {"form_data": form_data, "cursos_disponiveis": CURSOS_DISPONIVEIS},
    )


def cadastro_professor_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form_data = {}
    if request.method == "POST":
        form_data = request.POST.dict()
        try:
            prof = auth_service.cadastrar_professor(
                siap=request.POST.get("siap", ""),
                nome=request.POST.get("nome", ""),
                email=request.POST.get("email", ""),
                senha=request.POST.get("senha", ""),
            )
            login(request, prof.usuario)
            messages.success(request, "Conta de professor criada com sucesso.")
            return redirect("home")
        except DomainError as exc:
            messages.error(request, str(exc))
    return render(request, "auth/cadastro_professor.html", {"form_data": form_data})


@login_required
def perfil_view(request):
    if request.method == "POST":
        try:
            if request.user.eh_aluno:
                auth_service.atualizar_perfil_aluno(
                    request.user,
                    nome=request.POST.get("nome", ""),
                    email=request.POST.get("email", ""),
                    matricula=request.POST.get("matricula", ""),
                    curso=request.POST.get("curso", ""),
                )
            else:
                auth_service.atualizar_perfil_professor(
                    request.user,
                    nome=request.POST.get("nome", ""),
                    email=request.POST.get("email", ""),
                    siap=request.POST.get("siap", ""),
                )
            messages.success(request, "Dados atualizados com sucesso.")
            return redirect("perfil")
        except PermissionDeniedError as exc:
            raise PermissionDenied(str(exc)) from exc
        except DomainError as exc:
            messages.error(request, str(exc))

    convites_banca_perfil = []
    if request.user.eh_professor:
        prof = request.user.professor
        convites_banca_perfil = list(
            Banca.objects.filter(
                (Q(convidado_1=prof) & Q(aceite_1=StatusAceiteBanca.PENDENTE.value))
                | (Q(convidado_2=prof) & Q(aceite_2=StatusAceiteBanca.PENDENTE.value))
            ).select_related("projeto__turma")
        )
    return render(
        request,
        "auth/perfil.html",
        {
            "convites_banca_perfil": convites_banca_perfil,
            "cursos_disponiveis": CURSOS_DISPONIVEIS,
        },
    )


@login_required
@require_POST
def ler_notificacoes_view(request):
    auth_service.marcar_notificacoes_lidas(request.user)
    return redirect(request.META.get("HTTP_REFERER") or "home")


@login_required
def abrir_notificacao_view(request, notificacao_id: int):
    from django.shortcuts import get_object_or_404
    from infrastructure.models import Notificacao

    notif = get_object_or_404(Notificacao, id=notificacao_id, usuario=request.user)
    destino = notif.link or "/"
    if not notif.lida:
        notif.lida = True
        notif.save(update_fields=["lida"])
    return redirect(destino)
