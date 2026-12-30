from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from domain.entities import StatusInscricao, StatusProjeto
from domain.exceptions import DomainError, NotFoundError, PermissionDeniedError
from infrastructure.models import Aluno, InscricaoProjeto, MatriculaTurma, Professor, Projeto, Turma
from presentation.decorators import aluno_required, professor_required
from services import projeto_service


@login_required
def projetos_lista_view(request):
    projetos = list(
        Projeto.objects.filter(status=StatusProjeto.ATIVO.value)
        .select_related("turma", "lider__usuario", "orientador__usuario")
    )
    meu_projeto_ativo = None
    minhas_inscricoes = []
    matriculadas_ids = set()
    pendentes_ids = set()
    itens_projetos = []

    if request.user.eh_aluno:
        aluno = request.user.aluno
        matriculas = list(MatriculaTurma.objects.select_related("turma").filter(aluno=aluno))
        matriculadas_ids = {m.turma_id for m in matriculas}
        turma_ativa_id = next((m.turma_id for m in matriculas if not m.turma.encerrada), None)

        vinculo = (
            InscricaoProjeto.objects.select_related("projeto__turma")
            .filter(
                aluno=aluno,
                status=StatusInscricao.ACEITA.value,
                projeto__status=StatusProjeto.ATIVO.value,
            )
            .first()
        )
        meu_projeto_ativo = vinculo.projeto if vinculo else None
        minhas_inscricoes = list(
            InscricaoProjeto.objects.select_related("projeto__turma")
            .filter(aluno=aluno)
            .order_by("-criado_em")
        )
        pendentes_ids = {
            i.projeto_id
            for i in minhas_inscricoes
            if i.status == StatusInscricao.PENDENTE.value
        }

        def _ordem_aluno(p: Projeto):
            if meu_projeto_ativo and p.id == meu_projeto_ativo.id:
                return (0, -p.id)
            if p.turma_id == turma_ativa_id or p.turma_id in matriculadas_ids:
                return (1, -p.id)
            return (2, -p.id)

        projetos.sort(key=_ordem_aluno)
        for p in projetos:
            pode_ver = bool(meu_projeto_ativo and p.id == meu_projeto_ativo.id)
            pode_solicitar = (
                not pode_ver
                and not meu_projeto_ativo
                and p.turma_id in matriculadas_ids
                and not p.turma.encerrada
                and p.id not in pendentes_ids
            )
            itens_projetos.append(
                {
                    "projeto": p,
                    "pode_ver_detalhes": pode_ver,
                    "pode_solicitar_inscricao": pode_solicitar,
                    "solicitacao_pendente": p.id in pendentes_ids,
                    "pode_orientar": False,
                    "destaque": pode_ver,
                }
            )
    else:
        prof_id = request.user.professor.id

        def _ordem_professor(p: Projeto):
            if p.turma.professor_responsavel_id == prof_id:
                return (0, -p.id)
            if p.orientador_id == prof_id:
                return (1, -p.id)
            return (2, -p.id)

        projetos.sort(key=_ordem_professor)
        for p in projetos:
            eh_resp = p.turma.professor_responsavel_id == prof_id
            eh_ori = p.orientador_id == prof_id
            pode_ver = eh_resp or eh_ori
            pode_orientar = (
                not eh_resp
                and p.orientador_id is None
                and not p.turma.encerrada
            )
            itens_projetos.append(
                {
                    "projeto": p,
                    "pode_ver_detalhes": pode_ver,
                    "pode_solicitar_inscricao": False,
                    "solicitacao_pendente": False,
                    "pode_orientar": pode_orientar,
                    "destaque": eh_ori or eh_resp,
                }
            )

    return render(
        request,
        "projetos/lista.html",
        {
            "projetos": projetos,
            "itens_projetos": itens_projetos,
            "meu_projeto_ativo": meu_projeto_ativo,
            "minhas_inscricoes": minhas_inscricoes,
        },
    )


@aluno_required
@require_POST
def criar_projeto_view(request, turma_id: int):
    orientador_raw = (request.POST.get("orientador_id") or "").strip()
    orientador_id = int(orientador_raw) if orientador_raw.isdigit() else None
    try:
        proj = projeto_service.criar_projeto(
            request.user,
            turma_id=turma_id,
            nome=request.POST.get("nome", ""),
            orientador_id=orientador_id,
        )
        messages.success(request, f"Projeto '{proj.nome}' criado com sucesso.")
        return redirect("projeto_detalhe", projeto_id=proj.id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
        return redirect("turma_detalhe", turma_id=turma_id)


@login_required
def projeto_detalhe_view(request, projeto_id: int):
    try:
        projeto = projeto_service.obter_projeto(projeto_id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc

    membros = list(
        projeto.inscricoes.filter(status=StatusInscricao.ACEITA.value)
        .select_related("aluno__usuario")
        .order_by("criado_em", "id")
    )
    pendentes = list(
        projeto.inscricoes.filter(status=StatusInscricao.PENDENTE.value)
        .select_related("aluno__usuario")
        .order_by("criado_em", "id")
    )

    eh_lider = request.user.eh_aluno and projeto.lider_id == request.user.aluno.id
    eh_membro = request.user.eh_aluno and any(m.aluno_id == request.user.aluno.id for m in membros)
    eh_prof_responsavel_turma = (
        request.user.eh_professor
        and projeto.turma.professor_responsavel_id == request.user.professor.id
    )
    eh_orientador = (
        request.user.eh_professor
        and projeto.orientador_id == request.user.professor.id
    )

    if request.user.eh_aluno and not eh_membro:
        raise PermissionDenied("Você só pode acessar os detalhes do projeto do qual faz parte.")
    if request.user.eh_professor and not (eh_prof_responsavel_turma or eh_orientador):
        raise PermissionDenied(
            "Você só pode acessar os detalhes de projetos em que é orientador ou responsável pela turma."
        )

    matriculado_na_turma = (
        request.user.eh_aluno
        and MatriculaTurma.objects.filter(
            turma_id=projeto.turma_id,
            aluno=request.user.aluno,
        ).exists()
    )
    possui_projeto_ativo = (
        request.user.eh_aluno and projeto_service.aluno_possui_projeto_ativo(request.user.aluno)
    )
    ja_solicitou = (
        request.user.eh_aluno
        and any(p.aluno_id == request.user.aluno.id for p in pendentes)
    )
    pode_assumir_orientacao = (
        request.user.eh_professor
        and projeto.status == StatusProjeto.ATIVO.value
        and projeto.orientador_id is None
        and not eh_prof_responsavel_turma
    )

    banca = getattr(projeto, "banca", None) if hasattr(Projeto, "banca") else None
    eh_membro_banca = bool(
        banca
        and request.user.eh_professor
        and request.user.professor.id
        in {banca.orientador_id, banca.convidado_1_id, banca.convidado_2_id}
    )
    professores_convidaveis = []
    if eh_prof_responsavel_turma and projeto.orientador_id:
        professores_convidaveis = list(
            Professor.objects.select_related("usuario")
            .exclude(id=projeto.orientador_id)
            .order_by("usuario__nome")
        )

    return render(
        request,
        "projetos/detalhe.html",
        {
            "projeto": projeto,
            "membros": membros,
            "pendentes": pendentes,
            "eh_lider": eh_lider,
            "eh_membro": eh_membro,
            "matriculado_na_turma": matriculado_na_turma,
            "possui_projeto_ativo": possui_projeto_ativo,
            "ja_solicitou": ja_solicitou,
            "eh_prof_responsavel_turma": eh_prof_responsavel_turma,
            "pode_assumir_orientacao": pode_assumir_orientacao,
            "banca": banca,
            "eh_membro_banca": eh_membro_banca,
            "professores_convidaveis": professores_convidaveis,
        },
    )


@aluno_required
@require_POST
def solicitar_inscricao_view(request, projeto_id: int):
    try:
        projeto_service.solicitar_inscricao(request.user, projeto_id=projeto_id)
        messages.success(request, "Solicitação de inscrição enviada ao líder do projeto.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projetos_lista")


@aluno_required
@require_POST
def aceitar_inscricao_view(request, inscricao_id: int):
    insc = InscricaoProjeto.objects.filter(id=inscricao_id).first()
    if insc is None:
        raise Http404("Solicitação não encontrada.")
    try:
        projeto_service.aceitar_inscricao(request.user, inscricao_id=inscricao_id)
        messages.success(request, "Inscrição aceita. Solicitações pendentes em outros projetos expiraram.")
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projeto_detalhe", projeto_id=insc.projeto_id)


@aluno_required
@require_POST
def recusar_inscricao_view(request, inscricao_id: int):
    insc = InscricaoProjeto.objects.filter(id=inscricao_id).first()
    if insc is None:
        raise Http404("Solicitação não encontrada.")
    try:
        projeto_service.recusar_inscricao(request.user, inscricao_id=inscricao_id)
        messages.success(request, "Solicitação recusada.")
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projeto_detalhe", projeto_id=insc.projeto_id)


@aluno_required
@require_POST
def desinscrever_projeto_view(request, projeto_id: int):
    try:
        proj = projeto_service.desinscrever_do_projeto(request.user, projeto_id=projeto_id)
        if proj.status == StatusProjeto.ARQUIVADO.value:
            messages.success(request, "Você saiu do projeto. Como não restaram membros, ele foi arquivado.")
            return redirect("projetos_lista")
        messages.success(request, "Você se desinscreveu do projeto.")
        return redirect("projetos_lista")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projetos_lista")


@aluno_required
@require_POST
def remover_membro_view(request, projeto_id: int, aluno_id: int):
    try:
        projeto_service.remover_membro(request.user, projeto_id=projeto_id, aluno_alvo_id=aluno_id)
        messages.success(request, "Membro removido do projeto.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projeto_detalhe", projeto_id=projeto_id)


@aluno_required
@require_POST
def transferir_lideranca_view(request, projeto_id: int):
    alvo_raw = (request.POST.get("novo_lider_id") or "").strip()
    if not alvo_raw.isdigit():
        messages.error(request, "Selecione um membro válido para assumir a liderança.")
        return redirect("projeto_detalhe", projeto_id=projeto_id)
    try:
        projeto_service.transferir_lideranca(
            request.user,
            projeto_id=projeto_id,
            novo_lider_aluno_id=int(alvo_raw),
        )
        messages.success(request, "Liderança transferida com sucesso.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projeto_detalhe", projeto_id=projeto_id)


@professor_required
@require_POST
def inscrever_orientador_view(request, projeto_id: int):
    try:
        projeto_service.inscrever_orientador(request.user, projeto_id=projeto_id)
        messages.success(request, "Você assumiu a orientação deste projeto.")
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
    return redirect("projeto_detalhe", projeto_id=projeto_id)


@professor_required
def projetos_arquivados_view(request):
    arquivados_qs = list(
        Projeto.objects.filter(status=StatusProjeto.ARQUIVADO.value, turma__encerrada=False)
        .select_related("turma", "orientador__usuario")
    )
    alunos_livres_ids = {
        a.id
        for a in Aluno.objects.all()
        if not projeto_service.aluno_possui_projeto_ativo(a)
    }
    itens_arquivados = []
    for proj in arquivados_qs:
        elegiveis = [
            m.aluno
            for m in MatriculaTurma.objects.filter(
                turma_id=proj.turma_id,
                aluno_id__in=alunos_livres_ids,
            )
            .select_related("aluno__usuario")
            .order_by("aluno__usuario__nome")
        ]
        itens_arquivados.append({"projeto": proj, "alunos_elegiveis": elegiveis})

    eh_responsavel_alguma_turma = Turma.objects.filter(
        professor_responsavel=request.user.professor
    ).exists()
    return render(
        request,
        "projetos/arquivados.html",
        {
            "itens_arquivados": itens_arquivados,
            "eh_responsavel_alguma_turma": eh_responsavel_alguma_turma,
        },
    )


@professor_required
@require_POST
def delegar_lider_view(request, projeto_id: int):
    alvo_raw = (request.POST.get("novo_lider_id") or "").strip()
    if not alvo_raw.isdigit():
        messages.error(request, "Selecione um aluno válido.")
        return redirect("projetos_arquivados")
    try:
        proj = projeto_service.delegar_lider_projeto_arquivado(
            request.user,
            projeto_id=projeto_id,
            novo_lider_aluno_id=int(alvo_raw),
        )
        messages.success(request, f"Projeto '{proj.nome}' reativado com novo líder.")
        return redirect("projeto_detalhe", projeto_id=proj.id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc
    except PermissionDeniedError as exc:
        raise PermissionDenied(str(exc)) from exc
    except DomainError as exc:
        messages.error(request, str(exc))
        return redirect("projetos_arquivados")
