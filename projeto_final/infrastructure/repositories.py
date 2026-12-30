from infrastructure.models import Aluno, Notificacao, Professor, Usuario


def email_existe(email: str, excluir_usuario_id: int | None = None) -> bool:
    qs = Usuario.objects.filter(email__iexact=email.strip())
    if excluir_usuario_id is not None:
        qs = qs.exclude(id=excluir_usuario_id)
    return qs.exists()


def matricula_existe(matricula: str, excluir_aluno_id: int | None = None) -> bool:
    qs = Aluno.objects.filter(matricula__iexact=matricula.strip())
    if excluir_aluno_id is not None:
        qs = qs.exclude(id=excluir_aluno_id)
    return qs.exists()


def siap_existe(siap: str, excluir_professor_id: int | None = None) -> bool:
    qs = Professor.objects.filter(siap__iexact=siap.strip())
    if excluir_professor_id is not None:
        qs = qs.exclude(id=excluir_professor_id)
    return qs.exists()


def registrar_notificacao(usuario_id: int, mensagem: str, link: str = "") -> Notificacao:
    return Notificacao.objects.create(usuario_id=usuario_id, mensagem=mensagem.strip(), link=link)
