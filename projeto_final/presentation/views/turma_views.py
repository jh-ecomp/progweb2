from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from domain.entities import StatusInscricao, StatusProjeto
from domain.exceptions import DomainError, NotFoundError, PermissionDeniedError
from infrastructure.models import InscricaoProjeto, MatriculaTurma, Professor, Submissao, Turma
from presentation.decorators import aluno_required, professor_required
from services import projeto_service, turma_service


@login_required
def turmas_lista_view(request):
    turmas = list(
        Turma.objects.select_related("professor_responsavel__usuario").prefetch_related("matriculas")
    )
    matriculadas_ids = set()
    turma_ativa_id = None
    possui_turma_ativa = False
    if request.user.eh_aluno:
        aluno = request.user.aluno
        matriculas_aluno = list(
            MatriculaTurma.objects.select_related("turma").filter(aluno=aluno)
        )
        matriculadas_ids = {m.turma_id for m in matriculas_aluno}
        turma_ativa_id = next(
            (m.turma_id for m in matriculas_aluno if not m.turma.encerrada),
            None,
        )
        possui_turma_ativa = turma_ativa_id is not None
        turmas.sort(
            key=lambda t: (
                0 if t.id == turma_ativa_id else (1 if t.id in matriculadas_ids else 2),
                t.encerrada,
                -t.id,
            )
        )
    elif request.user.eh_professor:
        prof_id = request.user.professor.id
        turmas.sort(
            key=lambda t: (
                0 if t.professor_responsavel_id == prof_id else 1,
                t.encerrada,
                -t.id,
            )
        )
    return render(
        request,
        "turmas/lista.html",
        {
            "turmas": turmas,
            "matriculadas_ids": matriculadas_ids,
            "possui_turma_ativa": possui_turma_ativa,
        },
    )


@professor_required
@require_POST
def criar_turma_view(request):
    try:
        turma = turma_service.criar_turma(
            request.user,
            codigo_disciplina=request.POST.get("codigo_disciplina", ""),
            nome_disciplina=request.POST.get("nome_disciplina", ""),
            semestre=request.POST.get("semestre", ""),
            turno=request.POST.get("turno", ""),
        )
        messages.success(request, f"Turma '{turma.nome_disciplina}' criada com sucesso.")
        return redirect("turma_detalhe", turma_id=turma.id)
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
        return redirect("turmas_lista")


@aluno_required
@require_POST
def matricular_turma_view(request, turma_id: int):
    try:
        turma_service.matricular_aluno(request.user, turma_id=turma_id)
        messages.success(request, "Matrícula realizada na turma.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("turma_detalhe", turma_id=turma_id)


@professor_required
@require_POST
def encerrar_turma_view(request, turma_id: int):
    try:
        turma = turma_service.encerrar_turma(request.user, turma_id=turma_id)
        messages.success(
            request,
            f"Turma '{turma.nome_disciplina}' encerrada. Os alunos estão liberados para se matricular em novas turmas.",
        )
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("turma_detalhe", turma_id=turma_id)


@login_required
def turma_detalhe_view(request, turma_id: int):
    try:
        turma = turma_service.obter_turma(turma_id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc

    matriculas = list(turma.matriculas.select_related("aluno__usuario").order_by("aluno__usuario__nome"))
    esta_matriculado = (
        request.user.eh_aluno
        and any(m.aluno_id == request.user.aluno.id for m in matriculas)
    )
    possui_turma_ativa = (
        request.user.eh_aluno and turma_service.aluno_possui_turma_ativa(request.user.aluno)
    )
    eh_responsavel = (
        request.user.eh_professor
        and turma.professor_responsavel_id == request.user.professor.id
    )

    projetos = list(
        turma.projetos.filter(status=StatusProjeto.ATIVO.value)
        .select_related("lider__usuario", "orientador__usuario")
        .order_by("-criado_em")
    )
    atividades = list(turma.atividades.order_by("-data_lancamento", "-criado_em", "-id"))

    possui_projeto_ativo = False
    meu_projeto_na_turma = None
    entregues_ativ_ids = set()
    if request.user.eh_aluno:
        aluno = request.user.aluno
        possui_projeto_ativo = projeto_service.aluno_possui_projeto_ativo(aluno)
        vinculo = (
            InscricaoProjeto.objects.select_related("projeto")
            .filter(
                aluno=aluno,
                status=StatusInscricao.ACEITA.value,
                projeto__status=StatusProjeto.ATIVO.value,
                projeto__turma_id=turma.id,
            )
            .first()
        )
        if vinculo:
            meu_projeto_na_turma = vinculo.projeto
            entregues_ativ_ids = set(
                Submissao.objects.filter(
                    projeto=meu_projeto_na_turma,
                    atividade__turma_id=turma.id,
                ).values_list("atividade_id", flat=True)
            )

    submissoes_por_ativ: dict[int, int] = {}
    for sub in Submissao.objects.filter(
        atividade__turma_id=turma.id,
        projeto__status=StatusProjeto.ATIVO.value,
    ).values_list("atividade_id", flat=True):
        submissoes_por_ativ[sub] = submissoes_por_ativ.get(sub, 0) + 1

    atividades_info = [
        {
            "atividade": ativ,
            "entregue": ativ.id in entregues_ativ_ids,
            "total_submissoes": submissoes_por_ativ.get(ativ.id, 0),
        }
        for ativ in atividades
    ]
    atividades_entregues_count = sum(1 for item in atividades_info if item["entregue"])

    projetos_info = [
        {
            "projeto": proj,
            "pode_ver_detalhes": bool(
                eh_responsavel
                or (request.user.eh_professor and proj.orientador_id == request.user.professor.id)
                or (meu_projeto_na_turma and proj.id == meu_projeto_na_turma.id)
            ),
        }
        for proj in projetos
    ]

    professores_elegiveis = []
    if esta_matriculado and not turma.encerrada and not possui_projeto_ativo:
        professores_elegiveis = list(
            Professor.objects.select_related("usuario")
            .exclude(id=turma.professor_responsavel_id)
            .order_by("usuario__nome")
        )

    return render(
        request,
        "turmas/detalhe.html",
        {
            "turma": turma,
            "matriculas": matriculas,
            "esta_matriculado": esta_matriculado,
            "possui_turma_ativa": possui_turma_ativa,
            "possui_projeto_ativo": possui_projeto_ativo,
            "meu_projeto_na_turma": meu_projeto_na_turma,
            "eh_responsavel": eh_responsavel,
            "projetos": projetos,
            "projetos_info": projetos_info,
            "total_projetos": len(projetos),
            "atividades": atividades,
            "atividades_info": atividades_info,
            "total_atividades": len(atividades),
            "atividades_entregues_count": atividades_entregues_count,
            "professores_elegiveis": professores_elegiveis,
        },
    )
