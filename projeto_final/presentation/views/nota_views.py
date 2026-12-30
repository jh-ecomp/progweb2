from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from domain.exceptions import DomainError, NotFoundError, PermissionDeniedError
from infrastructure.models import MatriculaTurma, RegistroNota, Submissao
from presentation.decorators import aluno_required, professor_required
from services import nota_service, turma_service


@professor_required
@require_POST
def avaliar_submissao_view(request, submissao_id: int):
    sub = Submissao.objects.filter(id=submissao_id).first()
    if sub is None:
        raise Http404("Submissão não encontrada.")
    try:
        nota_service.avaliar_submissao(
            request.user,
            submissao_id=submissao_id,
            nota=request.POST.get("nota", ""),
        )
        messages.success(request, "Nota registrada e replicada aos integrantes atuais do projeto.")
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("atividade_detalhe", atividade_id=sub.atividade_id)


@aluno_required
def meu_boletim_view(request):
    aluno = request.user.aluno
    registros = list(
        RegistroNota.objects.filter(aluno=aluno)
        .select_related("atividade__turma", "projeto")
        .order_by("atividade__turma__codigo_disciplina", "atividade__data_limite_entrega")
    )
    resumos_turma = []
    for mat in MatriculaTurma.objects.filter(aluno=aluno).select_related("turma"):
        quadro = nota_service.consultar_quadro_notas_turma(mat.turma)
        minha_linha = next((l for l in quadro if l["aluno"].id == aluno.id), None)
        if minha_linha:
            resumos_turma.append({"turma": mat.turma, "dados": minha_linha})

    return render(
        request,
        "notas/boletim.html",
        {
            "registros": registros,
            "resumos_turma": resumos_turma,
        },
    )


@professor_required
def fechamento_turma_view(request, turma_id: int):
    try:
        turma = turma_service.obter_turma(turma_id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc

    if turma.professor_responsavel_id != request.user.professor.id:
        raise PermissionDenied("Apenas o professor responsável pode fechar as médias desta turma.")

    atividades = list(turma.atividades.order_by("data_limite_entrega", "id"))

    if request.method == "POST":
        pesos_atividades = {
            ativ.id: request.POST.get(f"peso_ativ_{ativ.id}", ativ.peso)
            for ativ in atividades
        }
        try:
            quadro = nota_service.atualizar_pesos_e_calcular_medias(
                request.user,
                turma_id=turma.id,
                pesos_atividades=pesos_atividades,
                peso_defesa=request.POST.get("peso_defesa", turma.peso_defesa),
            )
            turma.refresh_from_db()
            atividades = list(turma.atividades.order_by("data_limite_entrega", "id"))
            messages.success(request, "Pesos atualizados e médias finais recalculadas.")
        except DomainError as exc:
            messages.error(request, str(exc))
            quadro = nota_service.consultar_quadro_notas_turma(turma)
    else:
        quadro = nota_service.consultar_quadro_notas_turma(turma)

    return render(
        request,
        "notas/fechamento.html",
        {
            "turma": turma,
            "atividades": atividades,
            "quadro": quadro,
        },
    )
