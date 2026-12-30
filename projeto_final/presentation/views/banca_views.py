from datetime import date
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from domain.exceptions import DomainError, NotFoundError, PermissionDeniedError
from infrastructure.models import Banca
from presentation.decorators import aluno_required, professor_required
from services import banca_service


@professor_required
@require_POST
def agendar_banca_view(request, projeto_id: int):
    c1_raw = (request.POST.get("convidado_1_id") or "").strip()
    c2_raw = (request.POST.get("convidado_2_id") or "").strip()
    if not c1_raw.isdigit() or not c2_raw.isdigit():
        messages.error(request, "Selecione os dois professores convidados para a banca.")
        return redirect("projeto_detalhe", projeto_id=projeto_id)
    try:
        banca_service.agendar_banca(
            request.user,
            projeto_id=projeto_id,
            data_defesa=request.POST.get("data_defesa", ""),
            convidado_1_id=int(c1_raw),
            convidado_2_id=int(c2_raw),
        )
        messages.success(request, "Banca agendada e convites enviados aos professores.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projeto_detalhe", projeto_id=projeto_id)


@aluno_required
@require_POST
def enviar_texto_projeto_view(request, projeto_id: int):
    try:
        banca_service.enviar_texto_projeto(
            request.user,
            projeto_id=projeto_id,
            texto=request.POST.get("texto_projeto", ""),
            arquivo=request.FILES.get("arquivo_texto_projeto"),
        )
        messages.success(request, "Texto do projeto salvo e professores da banca notificados.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projeto_detalhe", projeto_id=projeto_id)


@professor_required
def minhas_bancas_view(request):
    prof = request.user.professor
    bancas_qs = (
        Banca.objects.filter(
            Q(orientador=prof) | Q(convidado_1=prof) | Q(convidado_2=prof)
        )
        .select_related(
            "projeto__turma",
            "orientador__usuario",
            "convidado_1__usuario",
            "convidado_2__usuario",
        )
        .order_by("data_defesa", "-id")
    )
    hoje = date.today()
    itens = []
    for b in bancas_qs:
        papel = "Orientador"
        status_aceite = "ACEITO"
        minha_nota = b.nota_orientador
        precisa_responder_termo = False
        if b.convidado_1_id == prof.id:
            papel = "Professor Convidado 1"
            status_aceite = b.aceite_1
            minha_nota = b.nota_convidado_1
            precisa_responder_termo = b.aceite_1 == "PENDENTE"
        elif b.convidado_2_id == prof.id:
            papel = "Professor Convidado 2"
            status_aceite = b.aceite_2
            minha_nota = b.nota_convidado_2
            precisa_responder_termo = b.aceite_2 == "PENDENTE"

        pode_lancar_nota = (hoje >= b.data_defesa) and (status_aceite == "ACEITO")
        itens.append(
            {
                "banca": b,
                "papel": papel,
                "status_aceite": status_aceite,
                "precisa_responder_termo": precisa_responder_termo,
                "minha_nota": minha_nota,
                "pode_lancar_nota": pode_lancar_nota,
            }
        )

    return render(
        request,
        "bancas/minhas_bancas.html",
        {"itens_banca": itens, "hoje": hoje},
    )


@professor_required
@require_POST
def responder_convite_banca_view(request, banca_id: int):
    decisao = request.POST.get("decisao", "")
    try:
        banca_service.responder_convite_banca(
            request.user,
            banca_id=banca_id,
            aceitar=(decisao == "aceitar"),
        )
        messages.success(request, "Termo de participação na banca atualizado.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect(request.POST.get("next") or "minhas_bancas")


@professor_required
@require_POST
def lancar_nota_banca_view(request, banca_id: int):
    try:
        banca_service.lancar_nota_banca(
            request.user,
            banca_id=banca_id,
            nota=request.POST.get("nota", ""),
        )
        messages.success(request, "Nota da defesa registrada com sucesso.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("minhas_bancas")
