from django.db import transaction
from django.utils import timezone

from domain import rules
from domain.entities import StatusInscricao, TurnoTurma
from domain.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from infrastructure import repositories
from infrastructure.models import Aluno, InscricaoProjeto, MatriculaTurma, Turma, Usuario


def obter_turma(turma_id: int) -> Turma:
    turma = Turma.objects.select_related("professor_responsavel__usuario").filter(id=turma_id).first()
    if turma is None:
        raise NotFoundError("Turma não encontrada.")
    return turma


def aluno_possui_turma_ativa(aluno: Aluno) -> bool:
    return MatriculaTurma.objects.filter(aluno=aluno, turma__encerrada=False).exists()


@transaction.atomic
def criar_turma(
    usuario: Usuario,
    *,
    codigo_disciplina: str,
    nome_disciplina: str,
    semestre: str,
    turno: str,
) -> Turma:
    """RF02.1: Professor cadastra turma e torna-se automaticamente o responsável."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem cadastrar turmas.")

    codigo = (codigo_disciplina or "").strip()
    nome = (nome_disciplina or "").strip()
    sem = (semestre or "").strip()
    turno_limpo = (turno or "").strip().upper()

    if not codigo or not nome or not sem or not turno_limpo:
        raise ValidationError("Código, nome da disciplina, semestre e turno são obrigatórios.")

    turnos_validos = {t.value for t in TurnoTurma}
    if turno_limpo not in turnos_validos:
        raise ValidationError("Turno informado é inválido.")

    return Turma.objects.create(
        codigo_disciplina=codigo,
        nome_disciplina=nome,
        semestre=sem,
        turno=turno_limpo,
        professor_responsavel=usuario.professor,
    )


@transaction.atomic
def matricular_aluno(usuario: Usuario, *, turma_id: int) -> MatriculaTurma:
    """RF02.2: Aluno só pode estar matriculado em uma turma aberta por vez."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas alunos podem se matricular em turmas.")

    turma = obter_turma(turma_id)
    rules.validar_turma_aberta(turma.encerrada)

    aluno = usuario.aluno
    if MatriculaTurma.objects.filter(turma=turma, aluno=aluno).exists():
        raise ValidationError("Você já está matriculado nesta turma.")

    rules.validar_matricula_unica_ativa(aluno_possui_turma_ativa(aluno))

    return MatriculaTurma.objects.create(turma=turma, aluno=aluno)


@transaction.atomic
def encerrar_turma(usuario: Usuario, *, turma_id: int) -> Turma:
    """Encerra a turma, liberando os alunos matriculados para novas turmas."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem encerrar turmas.")

    turma = obter_turma(turma_id)
    if turma.professor_responsavel_id != usuario.professor.id:
        raise PermissionDeniedError("Apenas o professor responsável pode encerrar esta turma.")

    rules.validar_turma_aberta(turma.encerrada)

    turma.encerrada = True
    turma.encerrada_em = timezone.now()
    turma.save(update_fields=["encerrada", "encerrada_em"])

    InscricaoProjeto.objects.filter(
        projeto__turma=turma,
        status=StatusInscricao.PENDENTE.value,
    ).update(status=StatusInscricao.EXPIRADA.value)

    for mat in turma.matriculas.select_related("aluno"):
        repositories.registrar_notificacao(
            mat.aluno.usuario_id,
            f"A turma '{turma.codigo_disciplina} - {turma.nome_disciplina}' foi encerrada. Você já pode se matricular em uma nova turma.",
            link="/turmas/",
        )

    return turma
