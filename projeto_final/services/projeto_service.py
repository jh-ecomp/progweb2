from django.db import transaction

from domain import rules
from domain.entities import MembroInscrito, StatusInscricao, StatusProjeto
from domain.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from infrastructure import repositories
from infrastructure.models import (
    Aluno,
    InscricaoProjeto,
    MatriculaTurma,
    Professor,
    Projeto,
    Turma,
    Usuario,
)


def obter_projeto(projeto_id: int) -> Projeto:
    projeto = (
        Projeto.objects.select_related(
            "turma__professor_responsavel__usuario",
            "lider__usuario",
            "orientador__usuario",
        )
        .filter(id=projeto_id)
        .first()
    )
    if projeto is None:
        raise NotFoundError("Projeto não encontrado.")
    return projeto


def aluno_possui_projeto_ativo(aluno: Aluno) -> bool:
    return InscricaoProjeto.objects.filter(
        aluno=aluno,
        status=StatusInscricao.ACEITA.value,
        projeto__status=StatusProjeto.ATIVO.value,
        projeto__turma__encerrada=False,
    ).exists()


def _expirar_outras_pendentes(aluno: Aluno, exceto_inscricao_id: int | None = None) -> None:
    qs = InscricaoProjeto.objects.filter(aluno=aluno, status=StatusInscricao.PENDENTE.value)
    if exceto_inscricao_id is not None:
        qs = qs.exclude(id=exceto_inscricao_id)
    qs.update(status=StatusInscricao.EXPIRADA.value)


@transaction.atomic
def criar_projeto(
    usuario: Usuario,
    *,
    turma_id: int,
    nome: str,
    orientador_id: int | None = None,
) -> Projeto:
    """RF03.1: Aluno matriculado cria projeto na turma, tornando-se líder."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas alunos podem criar projetos.")

    turma = Turma.objects.filter(id=turma_id).first()
    if turma is None:
        raise NotFoundError("Turma não encontrada.")
    rules.validar_turma_aberta(turma.encerrada)

    aluno = usuario.aluno
    rules.validar_aluno_matriculado_na_turma(
        MatriculaTurma.objects.filter(turma=turma, aluno=aluno).exists()
    )

    rules.validar_aluno_sem_projeto_ativo(aluno_possui_projeto_ativo(aluno))

    nome_limpo = (nome or "").strip()
    if not nome_limpo:
        raise ValidationError("Informe o nome do projeto.")

    orientador = None
    if orientador_id:
        orientador = Professor.objects.filter(id=orientador_id).first()
        if orientador is None:
            raise NotFoundError("Professor orientador não encontrado.")
        rules.validar_orientador_projeto(orientador.id, turma.professor_responsavel_id)

    projeto = Projeto.objects.create(
        nome=nome_limpo,
        turma=turma,
        lider=aluno,
        orientador=orientador,
        status=StatusProjeto.ATIVO.value,
    )
    InscricaoProjeto.objects.create(
        projeto=projeto,
        aluno=aluno,
        status=StatusInscricao.ACEITA.value,
    )
    _expirar_outras_pendentes(aluno)
    return projeto


@transaction.atomic
def solicitar_inscricao(usuario: Usuario, *, projeto_id: int) -> InscricaoProjeto:
    """RF03.2: Aluno envia solicitação de inscrição (pode enviar várias enquanto não aceito)."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas alunos podem solicitar inscrição em projetos.")

    projeto = obter_projeto(projeto_id)
    rules.validar_turma_aberta(projeto.turma.encerrada)
    if projeto.status != StatusProjeto.ATIVO.value:
        raise ValidationError("Não é possível solicitar inscrição em um projeto arquivado.")

    aluno = usuario.aluno
    rules.validar_aluno_matriculado_na_turma(
        MatriculaTurma.objects.filter(turma=projeto.turma, aluno=aluno).exists()
    )
    rules.validar_aluno_sem_projeto_ativo(aluno_possui_projeto_ativo(aluno))

    existente = InscricaoProjeto.objects.filter(projeto=projeto, aluno=aluno).first()
    if existente:
        if existente.status == StatusInscricao.PENDENTE.value:
            raise ValidationError("Você já possui uma solicitação pendente para este projeto.")
        if existente.status == StatusInscricao.ACEITA.value:
            raise ValidationError("Você já faz parte deste projeto.")
        existente.status = StatusInscricao.PENDENTE.value
        existente.save(update_fields=["status"])
        inscricao = existente
    else:
        inscricao = InscricaoProjeto.objects.create(
            projeto=projeto,
            aluno=aluno,
            status=StatusInscricao.PENDENTE.value,
        )

    if projeto.lider:
        repositories.registrar_notificacao(
            projeto.lider.usuario_id,
            f"{usuario.nome} solicitou inscrição no projeto '{projeto.nome}'.",
            link=f"/projetos/{projeto.id}/#inscricoes-pendentes",
        )
    return inscricao


@transaction.atomic
def aceitar_inscricao(usuario: Usuario, *, inscricao_id: int) -> InscricaoProjeto:
    """RF03.3 / RF03.4: Líder aceita inscrição e expira demais pendentes do aluno."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas o aluno líder pode aceitar inscrições.")

    inscricao = (
        InscricaoProjeto.objects.select_related("projeto__turma", "aluno__usuario")
        .filter(id=inscricao_id)
        .first()
    )
    if inscricao is None:
        raise NotFoundError("Solicitação de inscrição não encontrada.")

    projeto = inscricao.projeto
    rules.validar_turma_aberta(projeto.turma.encerrada)
    if projeto.lider_id != usuario.aluno.id:
        raise PermissionDeniedError("Apenas o líder do projeto pode aceitar inscrições.")
    if inscricao.status != StatusInscricao.PENDENTE.value:
        raise ValidationError("Esta solicitação não está mais pendente.")

    rules.validar_aluno_matriculado_na_turma(
        MatriculaTurma.objects.filter(turma=projeto.turma, aluno=inscricao.aluno).exists()
    )
    rules.validar_aluno_sem_projeto_ativo(aluno_possui_projeto_ativo(inscricao.aluno))

    inscricao.status = StatusInscricao.ACEITA.value
    inscricao.save(update_fields=["status"])

    _expirar_outras_pendentes(inscricao.aluno, exceto_inscricao_id=inscricao.id)

    repositories.registrar_notificacao(
        inscricao.aluno.usuario_id,
        f"Sua inscrição no projeto '{projeto.nome}' foi aceita.",
        link=f"/projetos/{projeto.id}/",
    )
    return inscricao


@transaction.atomic
def recusar_inscricao(usuario: Usuario, *, inscricao_id: int) -> InscricaoProjeto:
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas o aluno líder pode recusar inscrições.")

    inscricao = (
        InscricaoProjeto.objects.select_related("projeto", "aluno__usuario")
        .filter(id=inscricao_id)
        .first()
    )
    if inscricao is None:
        raise NotFoundError("Solicitação de inscrição não encontrada.")
    if inscricao.projeto.lider_id != usuario.aluno.id:
        raise PermissionDeniedError("Apenas o líder do projeto pode recusar inscrições.")
    if inscricao.status != StatusInscricao.PENDENTE.value:
        raise ValidationError("Esta solicitação não está mais pendente.")

    inscricao.status = StatusInscricao.RECUSADA.value
    inscricao.save(update_fields=["status"])

    repositories.registrar_notificacao(
        inscricao.aluno.usuario_id,
        f"Sua solicitação para o projeto '{inscricao.projeto.nome}' foi recusada.",
    )
    return inscricao


@transaction.atomic
def transferir_lideranca(usuario: Usuario, *, projeto_id: int, novo_lider_aluno_id: int) -> Projeto:
    """RF03.4: Líder transfere liderança para outro membro ativo do projeto."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas o aluno líder pode transferir a liderança.")

    projeto = obter_projeto(projeto_id)
    if projeto.lider_id != usuario.aluno.id:
        raise PermissionDeniedError("Apenas o líder atual pode transferir a liderança.")

    eh_membro = InscricaoProjeto.objects.filter(
        projeto=projeto,
        aluno_id=novo_lider_aluno_id,
        status=StatusInscricao.ACEITA.value,
    ).exists()
    if not eh_membro:
        raise ValidationError("O novo líder precisa estar inscrito como membro ativo deste projeto.")

    projeto.lider_id = novo_lider_aluno_id
    projeto.save(update_fields=["lider"])

    novo_lider = Aluno.objects.select_related("usuario").get(id=novo_lider_aluno_id)
    repositories.registrar_notificacao(
        novo_lider.usuario_id,
        f"Você recebeu a liderança do projeto '{projeto.nome}'.",
        link=f"/projetos/{projeto.id}/",
    )
    return projeto


@transaction.atomic
def desinscrever_do_projeto(usuario: Usuario, *, projeto_id: int) -> Projeto:
    """RF03.5 / RF03.6 / RF03.7: Aluno sai do projeto; aplica sucessão ou arquivamento se líder."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas alunos podem se desinscrever de projetos.")

    projeto = obter_projeto(projeto_id)
    aluno = usuario.aluno

    inscricao = InscricaoProjeto.objects.filter(
        projeto=projeto,
        aluno=aluno,
        status=StatusInscricao.ACEITA.value,
    ).first()
    if inscricao is None:
        raise ValidationError("Você não está inscrito neste projeto.")

    membros_atuais = [
        MembroInscrito(aluno_id=i.aluno_id, criado_em=i.criado_em)
        for i in InscricaoProjeto.objects.filter(
            projeto=projeto,
            status=StatusInscricao.ACEITA.value,
        )
    ]

    inscricao.status = StatusInscricao.DESINSCRITO.value
    inscricao.save(update_fields=["status"])

    if projeto.lider_id == aluno.id:
        novo_status, novo_lider_id = rules.determinar_sucessao_lideranca(aluno.id, membros_atuais)
        projeto.status = novo_status
        projeto.lider_id = novo_lider_id
        projeto.save(update_fields=["status", "lider"])

        if novo_lider_id is not None:
            sucessor = Aluno.objects.select_related("usuario").get(id=novo_lider_id)
            repositories.registrar_notificacao(
                sucessor.usuario_id,
                f"Você assumiu automaticamente a liderança do projeto '{projeto.nome}'.",
                link=f"/projetos/{projeto.id}/",
            )
        else:
            repositories.registrar_notificacao(
                projeto.turma.professor_responsavel.usuario_id,
                f"O projeto '{projeto.nome}' ficou órfão e foi movido para arquivados.",
                link="/projetos/arquivados/",
            )

    return projeto


@transaction.atomic
def remover_membro(usuario: Usuario, *, projeto_id: int, aluno_alvo_id: int) -> Projeto:
    """RF03.4: Líder desinscreve um aluno do projeto."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas o líder pode remover membros.")

    projeto = obter_projeto(projeto_id)
    if projeto.lider_id != usuario.aluno.id:
        raise PermissionDeniedError("Apenas o líder do projeto pode remover membros.")

    if aluno_alvo_id == usuario.aluno.id:
        return desinscrever_do_projeto(usuario, projeto_id=projeto_id)

    inscricao = InscricaoProjeto.objects.select_related("aluno__usuario").filter(
        projeto=projeto,
        aluno_id=aluno_alvo_id,
        status=StatusInscricao.ACEITA.value,
    ).first()
    if inscricao is None:
        raise ValidationError("Este aluno não é membro ativo do projeto.")

    inscricao.status = StatusInscricao.DESINSCRITO.value
    inscricao.save(update_fields=["status"])

    repositories.registrar_notificacao(
        inscricao.aluno.usuario_id,
        f"Você foi desinscrito do projeto '{projeto.nome}'.",
    )
    return projeto


@transaction.atomic
def delegar_lider_projeto_arquivado(
    usuario: Usuario,
    *,
    projeto_id: int,
    novo_lider_aluno_id: int,
) -> Projeto:
    """RF03.7: Professor responsável por turma delega novo aluno líder para projeto órfão."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores responsáveis podem delegar líder.")

    eh_responsavel_de_turma = Turma.objects.filter(professor_responsavel=usuario.professor).exists()
    if not eh_responsavel_de_turma:
        raise PermissionDeniedError("Apenas professores responsáveis por turmas podem reativar projetos órfãos.")

    projeto = obter_projeto(projeto_id)
    rules.validar_turma_aberta(projeto.turma.encerrada)
    if projeto.status != StatusProjeto.ARQUIVADO.value:
        raise ValidationError("Apenas projetos arquivados podem receber delegação de liderança.")

    novo_lider = Aluno.objects.select_related("usuario").filter(id=novo_lider_aluno_id).first()
    if novo_lider is None:
        raise NotFoundError("Aluno indicado não encontrado.")

    rules.validar_aluno_matriculado_na_turma(
        MatriculaTurma.objects.filter(turma=projeto.turma, aluno=novo_lider).exists()
    )
    rules.validar_aluno_sem_projeto_ativo(aluno_possui_projeto_ativo(novo_lider))

    projeto.status = StatusProjeto.ATIVO.value
    projeto.lider = novo_lider
    projeto.save(update_fields=["status", "lider"])

    inscricao = InscricaoProjeto.objects.filter(projeto=projeto, aluno=novo_lider).first()
    if inscricao:
        inscricao.status = StatusInscricao.ACEITA.value
        inscricao.save(update_fields=["status"])
    else:
        InscricaoProjeto.objects.create(
            projeto=projeto,
            aluno=novo_lider,
            status=StatusInscricao.ACEITA.value,
        )

    _expirar_outras_pendentes(novo_lider, exceto_inscricao_id=inscricao.id if inscricao else None)

    repositories.registrar_notificacao(
        novo_lider.usuario_id,
        f"Você foi designado líder do projeto '{projeto.nome}'.",
        link=f"/projetos/{projeto.id}/",
    )
    return projeto


@transaction.atomic
def inscrever_orientador(usuario: Usuario, *, projeto_id: int) -> Projeto:
    """RF04.1 / RF04.2: Professor se inscreve como orientador (exceto responsável da turma)."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem orientar projetos.")

    projeto = obter_projeto(projeto_id)
    if projeto.status != StatusProjeto.ATIVO.value:
        raise ValidationError("Não é possível assumir orientação de um projeto arquivado.")
    if projeto.orientador_id is not None:
        raise ValidationError("Este projeto já possui um professor orientador.")

    rules.validar_orientador_projeto(usuario.professor.id, projeto.turma.professor_responsavel_id)

    projeto.orientador = usuario.professor
    projeto.save(update_fields=["orientador"])

    if projeto.lider:
        repositories.registrar_notificacao(
            projeto.lider.usuario_id,
            f"Prof. {usuario.nome} assumiu a orientação do projeto '{projeto.nome}'.",
            link=f"/projetos/{projeto.id}/",
        )
    return projeto
