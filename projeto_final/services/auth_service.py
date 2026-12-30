from django.contrib.auth import authenticate
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from domain.entities import CURSOS_DISPONIVEIS, PapelUsuario
from domain.exceptions import PermissionDeniedError, ValidationError
from infrastructure import repositories
from infrastructure.models import Aluno, Notificacao, Professor, Usuario


def _validar_email_formato(email: str) -> str:
    limpo = (email or "").strip().lower()
    if not limpo:
        raise ValidationError("Informe um endereço de e-mail.")
    try:
        validate_email(limpo)
    except DjangoValidationError as exc:
        raise ValidationError("Informe um endereço de e-mail válido.") from exc
    return limpo


def _validar_senha(senha: str) -> str:
    if not senha or len(senha) < 6:
        raise ValidationError("A senha deve ter pelo menos 6 caracteres.")
    return senha


@transaction.atomic
def cadastrar_aluno(*, matricula: str, nome: str, curso: str, email: str, senha: str) -> Aluno:
    """Cadastra um novo Aluno com senha em hash e unicidade garantida."""
    matricula_limpa = (matricula or "").strip()
    nome_limpo = (nome or "").strip()
    curso_limpo = (curso or "").strip()
    email_limpo = _validar_email_formato(email)
    _validar_senha(senha)

    if not matricula_limpa or not nome_limpo or not curso_limpo:
        raise ValidationError("Matrícula, nome e curso são obrigatórios.")
    if curso_limpo not in CURSOS_DISPONIVEIS:
        raise ValidationError("Selecione um curso válido da lista.")
    if repositories.email_existe(email_limpo):
        raise ValidationError("Este e-mail já está cadastrado.")
    if repositories.matricula_existe(matricula_limpa):
        raise ValidationError("Esta matrícula já está cadastrada.")

    usuario = Usuario.objects.create_user(
        email=email_limpo,
        nome=nome_limpo,
        papel=PapelUsuario.ALUNO.value,
        password=senha,
    )
    return Aluno.objects.create(usuario=usuario, matricula=matricula_limpa, curso=curso_limpo)


@transaction.atomic
def cadastrar_professor(*, siap: str, nome: str, email: str, senha: str) -> Professor:
    """Cadastra um novo Professor com senha em hash e unicidade garantida."""
    siap_limpo = (siap or "").strip()
    nome_limpo = (nome or "").strip()
    email_limpo = _validar_email_formato(email)
    _validar_senha(senha)

    if not siap_limpo or not nome_limpo:
        raise ValidationError("SIAPE e nome são obrigatórios.")
    if repositories.email_existe(email_limpo):
        raise ValidationError("Este e-mail já está cadastrado.")
    if repositories.siap_existe(siap_limpo):
        raise ValidationError("Este SIAPE já está cadastrado.")

    usuario = Usuario.objects.create_user(
        email=email_limpo,
        nome=nome_limpo,
        papel=PapelUsuario.PROFESSOR.value,
        password=senha,
    )
    return Professor.objects.create(usuario=usuario, siap=siap_limpo)


def autenticar_usuario(request, *, email: str, senha: str) -> Usuario:
    """Autentica aluno ou professor pelo mesmo fluxo de login (bloqueia contas apenas admin)."""
    email_limpo = (email or "").strip().lower()
    if not email_limpo or not senha:
        raise ValidationError("Informe e-mail e senha.")
    user = authenticate(request, email=email_limpo, password=senha)
    if user is None:
        raise ValidationError("E-mail ou senha incorretos.")
    tem_perfil = hasattr(user, "aluno") or hasattr(user, "professor")
    if user.is_superuser or not tem_perfil:
        raise ValidationError("Usuário não cadastrado.")
    return user


@transaction.atomic
def atualizar_perfil_aluno(
    usuario: Usuario,
    *,
    nome: str,
    email: str,
    matricula: str,
    curso: str,
) -> Aluno:
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas alunos podem editar dados de aluno.")
    aluno = usuario.aluno
    nome_limpo = (nome or "").strip()
    matricula_limpa = (matricula or "").strip()
    curso_limpo = (curso or "").strip()
    email_limpo = _validar_email_formato(email)

    if not nome_limpo or not matricula_limpa or not curso_limpo:
        raise ValidationError("Nome, matrícula e curso são obrigatórios.")
    if curso_limpo not in CURSOS_DISPONIVEIS:
        raise ValidationError("Selecione um curso válido da lista.")
    if repositories.email_existe(email_limpo, excluir_usuario_id=usuario.id):
        raise ValidationError("Este e-mail já está em uso por outra conta.")
    if repositories.matricula_existe(matricula_limpa, excluir_aluno_id=aluno.id):
        raise ValidationError("Esta matrícula já está em uso por outro aluno.")

    usuario.nome = nome_limpo
    usuario.email = email_limpo
    usuario.save(update_fields=["nome", "email"])

    aluno.matricula = matricula_limpa
    aluno.curso = curso_limpo
    aluno.save(update_fields=["matricula", "curso"])
    return aluno


@transaction.atomic
def atualizar_perfil_professor(
    usuario: Usuario,
    *,
    nome: str,
    email: str,
    siap: str,
) -> Professor:
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem editar dados de professor.")
    professor = usuario.professor
    nome_limpo = (nome or "").strip()
    siap_limpo = (siap or "").strip()
    email_limpo = _validar_email_formato(email)

    if not nome_limpo or not siap_limpo:
        raise ValidationError("Nome e SIAPE são obrigatórios.")
    if repositories.email_existe(email_limpo, excluir_usuario_id=usuario.id):
        raise ValidationError("Este e-mail já está em uso por outra conta.")
    if repositories.siap_existe(siap_limpo, excluir_professor_id=professor.id):
        raise ValidationError("Este SIAPE já está em uso por outro professor.")

    usuario.nome = nome_limpo
    usuario.email = email_limpo
    usuario.save(update_fields=["nome", "email"])

    professor.siap = siap_limpo
    professor.save(update_fields=["siap"])
    return professor


def marcar_notificacoes_lidas(usuario: Usuario) -> int:
    return Notificacao.objects.filter(usuario=usuario, lida=False).update(lida=True)
