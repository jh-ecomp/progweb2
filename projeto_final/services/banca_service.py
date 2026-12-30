from datetime import date
from django.db import transaction

from domain import rules
from domain.entities import StatusAceiteBanca, StatusInscricao
from domain.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from infrastructure import repositories
from infrastructure.models import Banca, InscricaoProjeto, Professor, Projeto, Usuario


def _parse_data_defesa(valor: str | date) -> date:
    if isinstance(valor, date):
        return valor
    texto = (valor or "").strip()
    if not texto:
        raise ValidationError("Informe a data da defesa.")
    try:
        return date.fromisoformat(texto)
    except ValueError as exc:
        raise ValidationError("Data da defesa inválida.") from exc


@transaction.atomic
def agendar_banca(
    usuario: Usuario,
    *,
    projeto_id: int,
    data_defesa: str | date,
    convidado_1_id: int,
    convidado_2_id: int,
) -> Banca:
    """RF07.1: Professor responsável pela turma agenda a banca com orientador + 2 convidados."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem agendar bancas.")

    projeto = (
        Projeto.objects.select_related("turma", "orientador__usuario")
        .filter(id=projeto_id)
        .first()
    )
    if projeto is None:
        raise NotFoundError("Projeto não encontrado.")
    if projeto.turma.professor_responsavel_id != usuario.professor.id:
        raise PermissionDeniedError("Apenas o professor responsável pela turma pode agendar a banca.")

    c1 = Professor.objects.select_related("usuario").filter(id=convidado_1_id).first()
    c2 = Professor.objects.select_related("usuario").filter(id=convidado_2_id).first()
    if c1 is None or c2 is None:
        raise NotFoundError("Professor convidado não encontrado.")

    rules.validar_composicao_banca(
        orientador_id=projeto.orientador_id,
        convidado_1_id=c1.id,
        convidado_2_id=c2.id,
    )

    dt_defesa = _parse_data_defesa(data_defesa)
    if Banca.objects.filter(projeto=projeto).exists():
        raise ValidationError("Este projeto já possui uma banca agendada.")

    banca = Banca.objects.create(
        projeto=projeto,
        data_defesa=dt_defesa,
        orientador=projeto.orientador,
        convidado_1=c1,
        convidado_2=c2,
    )

    aviso_texto = " O texto do projeto já está disponível para leitura." if (projeto.texto_projeto or projeto.arquivo_texto_projeto) else ""
    for convidado in (c1, c2):
        repositories.registrar_notificacao(
            convidado.usuario_id,
            f"Convite para banca de defesa do projeto '{projeto.nome}' em {dt_defesa.strftime('%d/%m/%Y')}.{aviso_texto}",
            link="/bancas/",
        )
    repositories.registrar_notificacao(
        projeto.orientador.usuario_id,
        f"Banca de defesa agendada para o projeto orientado '{projeto.nome}' em {dt_defesa.strftime('%d/%m/%Y')}.{aviso_texto}",
        link="/bancas/",
    )

    membros_projeto = InscricaoProjeto.objects.filter(
        projeto=projeto,
        status=StatusInscricao.ACEITA.value,
    ).select_related("aluno")
    for vinculo in membros_projeto:
        repositories.registrar_notificacao(
            vinculo.aluno.usuario_id,
            f"A banca de defesa do projeto '{projeto.nome}' foi agendada para {dt_defesa.strftime('%d/%m/%Y')}.",
            link=f"/projetos/{projeto.id}/",
        )
    return banca


@transaction.atomic
def responder_convite_banca(
    usuario: Usuario,
    *,
    banca_id: int,
    aceitar: bool,
) -> Banca:
    """RF07.2: Professores convidados aceitam ou recusam o termo de participação na banca."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores convidados podem responder ao termo de aceite.")

    banca = Banca.objects.select_related("projeto__turma__professor_responsavel").filter(id=banca_id).first()
    if banca is None:
        raise NotFoundError("Banca não encontrada.")

    novo_status = StatusAceiteBanca.ACEITO.value if aceitar else StatusAceiteBanca.RECUSADO.value
    prof_id = usuario.professor.id

    if banca.convidado_1_id == prof_id:
        banca.aceite_1 = novo_status
        banca.save(update_fields=["aceite_1"])
    elif banca.convidado_2_id == prof_id:
        banca.aceite_2 = novo_status
        banca.save(update_fields=["aceite_2"])
    else:
        raise PermissionDeniedError("Você não figura como convidado nesta banca.")

    verbo = "aceitou" if aceitar else "recusou"
    repositories.registrar_notificacao(
        banca.projeto.turma.professor_responsavel.usuario_id,
        f"Prof. {usuario.nome} {verbo} o convite para a banca do projeto '{banca.projeto.nome}'.",
        link=f"/projetos/{banca.projeto_id}/",
    )
    return banca


@transaction.atomic
def enviar_texto_projeto(
    usuario: Usuario,
    *,
    projeto_id: int,
    texto: str | None,
    arquivo=None,
) -> Projeto:
    """RF07.3: Líder envia/atualiza texto do projeto e dispara aviso aos membros da banca."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas o aluno líder pode enviar o texto do projeto.")

    projeto = (
        Projeto.objects.select_related("turma__professor_responsavel", "orientador")
        .filter(id=projeto_id)
        .first()
    )
    if projeto is None:
        raise NotFoundError("Projeto não encontrado.")
    if projeto.lider_id != usuario.aluno.id:
        raise PermissionDeniedError("Apenas o líder do projeto pode enviar o texto para a banca.")

    texto_limpo = (texto or "").strip()
    if not texto_limpo and not arquivo and not projeto.arquivo_texto_projeto:
        raise ValidationError("Envie o texto escrito ou anexe um documento PDF/DOCX do projeto.")

    if arquivo:
        rules.validar_extensao_arquivo(arquivo.name, rules.EXTENSOES_TEXTO_PROJETO)
        projeto.arquivo_texto_projeto = arquivo

    projeto.texto_projeto = texto_limpo
    projeto.save()

    banca = Banca.objects.select_related("orientador", "convidado_1", "convidado_2").filter(projeto=projeto).first()
    destinatarios_links: dict[int, str] = {
        projeto.turma.professor_responsavel.usuario_id: f"/projetos/{projeto.id}/",
    }
    if projeto.orientador_id:
        destinatarios_links[projeto.orientador.usuario_id] = f"/projetos/{projeto.id}/"
    if banca:
        for convidado in (banca.convidado_1, banca.convidado_2):
            destinatarios_links.setdefault(convidado.usuario_id, f"/bancas/#banca-{banca.id}")

    for uid, link_destino in destinatarios_links.items():
        repositories.registrar_notificacao(
            uid,
            f"O texto para avaliação do projeto '{projeto.nome}' foi enviado/atualizado.",
            link=link_destino,
        )

    return projeto


@transaction.atomic
def lancar_nota_banca(
    usuario: Usuario,
    *,
    banca_id: int,
    nota: float | str,
    data_referencia: date | None = None,
) -> Banca:
    """RF07.4: Na data da defesa (ou a partir dela), cada membro da banca lança sua nota."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores da banca podem lançar notas.")

    banca = Banca.objects.select_related("projeto").filter(id=banca_id).first()
    if banca is None:
        raise NotFoundError("Banca não encontrada.")

    hoje = data_referencia or date.today()
    if hoje < banca.data_defesa:
        raise ValidationError("As notas da banca só podem ser lançadas a partir da data da defesa.")

    try:
        nota_val = rules.validar_nota(float(nota), maximo=10.0)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Informe um valor numérico válido para a nota.") from exc

    prof_id = usuario.professor.id
    if banca.orientador_id == prof_id:
        banca.nota_orientador = nota_val
        banca.save(update_fields=["nota_orientador"])
    elif banca.convidado_1_id == prof_id:
        if banca.aceite_1 != StatusAceiteBanca.ACEITO.value:
            raise ValidationError("Aceite o termo de participação na banca antes de lançar sua nota.")
        banca.nota_convidado_1 = nota_val
        banca.save(update_fields=["nota_convidado_1"])
    elif banca.convidado_2_id == prof_id:
        if banca.aceite_2 != StatusAceiteBanca.ACEITO.value:
            raise ValidationError("Aceite o termo de participação na banca antes de lançar sua nota.")
        banca.nota_convidado_2 = nota_val
        banca.save(update_fields=["nota_convidado_2"])
    else:
        raise PermissionDeniedError("Você não faz parte desta banca examinadora.")

    return banca
