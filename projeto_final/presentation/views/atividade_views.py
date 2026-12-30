from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from domain.exceptions import DomainError, NotFoundError, PermissionDeniedError
from infrastructure.models import Atividade, Submissao, Turma
from presentation.decorators import aluno_required, professor_required
from services import atividade_service, turma_service


@professor_required
def criar_atividade_form_view(request, turma_id: int):
    try:
        turma = turma_service.obter_turma(turma_id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc

    if turma.professor_responsavel_id != request.user.professor.id:
        raise PermissionDenied("Apenas o professor responsável pela turma pode cadastrar atividades.")

    if request.method == "POST":
        titulos = request.POST.getlist("questao_titulo")
        tipos = request.POST.getlist("questao_tipo")
        questoes_dados = [
            {"titulo": t, "tipo_resposta": tipos[idx] if idx < len(tipos) else "TEXTO"}
            for idx, t in enumerate(titulos)
        ]
        try:
            ativ = atividade_service.criar_atividade(
                request.user,
                turma_id=turma.id,
                nome=request.POST.get("nome", ""),
                instrucoes=request.POST.get("instrucoes", ""),
                data_lancamento=request.POST.get("data_lancamento", ""),
                data_limite_entrega=request.POST.get("data_limite_entrega", ""),
                nota_maxima=request.POST.get("nota_maxima", "10"),
                questoes_dados=questoes_dados,
                arquivos_exemplo=request.FILES.getlist("arquivos_exemplo"),
            )
            messages.success(
                request,
                f"Atividade '{ativ.nome}' criada e publicada no repositório de modelos.",
            )
            return redirect("atividade_detalhe", atividade_id=ativ.id)
        except PermissionDeniedError as exc:
            raise PermissionDenied(str(exc)) from exc
        except DomainError as exc:
            messages.error(request, str(exc))

    return render(request, "atividades/nova.html", {"turma": turma})


@professor_required
def modelos_lista_view(request):
    modelos = list(
        Atividade.objects.filter(eh_modelo=True)
        .select_related("turma", "criado_por__usuario")
        .prefetch_related("questoes")
        .order_by("-criado_em")
    )
    minhas_turmas = list(
        Turma.objects.filter(professor_responsavel=request.user.professor).order_by("-criado_em")
    )
    turma_preselecionada = request.GET.get("turma_destino", "")
    return render(
        request,
        "atividades/modelos.html",
        {
            "modelos": modelos,
            "minhas_turmas": minhas_turmas,
            "turma_preselecionada": turma_preselecionada,
        },
    )


@professor_required
@require_POST
def reaproveitar_modelo_view(request, modelo_id: int):
    turma_raw = (request.POST.get("turma_destino_id") or "").strip()
    if not turma_raw.isdigit():
        messages.error(request, "Selecione uma turma de destino válida.")
        return redirect("modelos_lista")
    try:
        nova = atividade_service.reaproveitar_modelo_atividade(
            request.user,
            modelo_id=modelo_id,
            turma_destino_id=int(turma_raw),
            data_lancamento=request.POST.get("data_lancamento", ""),
            data_limite_entrega=request.POST.get("data_limite_entrega", ""),
        )
        messages.success(request, f"Modelo reaproveitado na turma '{nova.turma.nome_disciplina}'.")
        return redirect("atividade_detalhe", atividade_id=nova.id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
        return redirect("modelos_lista")


@login_required
def atividade_detalhe_view(request, atividade_id: int):
    try:
        atividade = atividade_service.obter_atividade(atividade_id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc

    eh_responsavel = (
        request.user.eh_professor
        and atividade.turma.professor_responsavel_id == request.user.professor.id
    )
    projeto_aluno = atividade_service.obter_projeto_ativo_do_aluno_na_turma(
        request.user, atividade.turma_id
    )
    minha_submissao = None
    respostas_atuais = {}
    if projeto_aluno:
        minha_submissao = (
            Submissao.objects.select_related("autor_aluno__usuario")
            .prefetch_related("respostas__questao")
            .filter(atividade=atividade, projeto=projeto_aluno)
            .first()
        )
        if minha_submissao:
            respostas_atuais = {r.questao_id: r for r in minha_submissao.respostas.all()}

    questoes_com_resposta = [
        {"questao": q, "resposta": respostas_atuais.get(q.id)}
        for q in atividade.questoes.all()
    ]

    submissoes_turma = []
    if eh_responsavel:
        submissoes_turma = list(
            Submissao.objects.filter(atividade=atividade)
            .select_related("projeto", "autor_aluno__usuario")
            .prefetch_related("respostas__questao")
            .order_by("-enviado_em")
        )
        # Submissões sem nota primeiro; já avaliadas vêm depois
        submissoes_turma.sort(key=lambda s: (s.nota_atribuida is not None, -s.enviado_em.timestamp()))

    return render(
        request,
        "atividades/detalhe.html",
        {
            "atividade": atividade,
            "eh_responsavel": eh_responsavel,
            "projeto_aluno": projeto_aluno,
            "minha_submissao": minha_submissao,
            "questoes_com_resposta": questoes_com_resposta,
            "submissoes_turma": submissoes_turma,
        },
    )


@aluno_required
@require_POST
def submeter_atividade_view(request, atividade_id: int):
    try:
        atividade = atividade_service.obter_atividade(atividade_id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc

    respostas = {}
    for q in atividade.questoes.all():
        respostas[q.id] = {
            "texto": request.POST.get(f"texto_{q.id}", ""),
            "arquivo": request.FILES.get(f"arquivo_{q.id}"),
        }

    try:
        sub = atividade_service.submeter_atividade(
            request.user,
            atividade_id=atividade.id,
            respostas_por_questao=respostas,
        )
        messages.success(
            request,
            f"Respostas enviadas pelo projeto '{sub.projeto.nome}'.",
        )
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("atividade_detalhe", atividade_id=atividade.id)
