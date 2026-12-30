from datetime import date
from django.db import transaction

from domain import rules
from domain.entities import StatusInscricao, StatusProjeto, TipoRespostaQuestao
from domain.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from infrastructure import repositories
from infrastructure.models import (
    ArquivoExemploAtividade,
    Atividade,
    InscricaoProjeto,
    MatriculaTurma,
    Questao,
    RespostaQuestao,
    Submissao,
    Turma,
    Usuario,
)


def _notificar_alunos_nova_atividade(atividade: Atividade) -> None:
    matriculas = MatriculaTurma.objects.filter(turma_id=atividade.turma_id).select_related("aluno")
    for mat in matriculas:
        repositories.registrar_notificacao(
            mat.aluno.usuario_id,
            f"Nova atividade publicada na turma '{atividade.turma.codigo_disciplina} - {atividade.turma.nome_disciplina}': '{atividade.nome}'.",
            link=f"/atividades/{atividade.id}/",
        )


def _parse_data(valor: str | date, campo: str) -> date:
    if isinstance(valor, date):
        return valor
    texto = (valor or "").strip()
    if not texto:
        raise ValidationError(f"Informe a data de {campo}.")
    try:
        return date.fromisoformat(texto)
    except ValueError as exc:
        raise ValidationError(f"Data de {campo} inválida.") from exc


def obter_atividade(atividade_id: int) -> Atividade:
    ativ = (
        Atividade.objects.select_related("turma__professor_responsavel__usuario", "criado_por__usuario")
        .prefetch_related("questoes", "exemplos")
        .filter(id=atividade_id)
        .first()
    )
    if ativ is None:
        raise NotFoundError("Atividade não encontrada.")
    return ativ


@transaction.atomic
def criar_atividade(
    usuario: Usuario,
    *,
    turma_id: int,
    nome: str,
    instrucoes: str = "",
    data_lancamento: str | date,
    data_limite_entrega: str | date,
    nota_maxima: float | str,
    questoes_dados: list[dict],
    arquivos_exemplo: list | None = None,
) -> Atividade:
    """RF05.1 / RF05.2 / RF05.3: Professor responsável cadastra atividade e disponibiliza como modelo."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem cadastrar atividades.")

    turma = Turma.objects.filter(id=turma_id).first()
    if turma is None:
        raise NotFoundError("Turma não encontrada.")
    if turma.professor_responsavel_id != usuario.professor.id:
        raise PermissionDeniedError("Apenas o professor responsável pela turma pode cadastrar atividades nela.")
    rules.validar_turma_aberta(turma.encerrada)

    nome_limpo = (nome or "").strip()
    if not nome_limpo:
        raise ValidationError("Informe o nome da atividade.")

    dt_lanc = _parse_data(data_lancamento, "lançamento")
    dt_lim = _parse_data(data_limite_entrega, "limite de entrega")
    if dt_lim < dt_lanc:
        raise ValidationError("A data limite de entrega não pode ser anterior à data de lançamento.")

    try:
        nota_val = float(nota_maxima)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Informe um valor numérico válido para a nota máxima.") from exc
    if nota_val <= 0:
        raise ValidationError("A nota máxima deve ser maior que zero.")

    questoes_limpas = []
    tipos_validos = {t.value for t in TipoRespostaQuestao}
    for idx, q in enumerate(questoes_dados or [], start=1):
        titulo = (q.get("titulo") or "").strip()
        tipo = (q.get("tipo_resposta") or TipoRespostaQuestao.TEXTO.value).strip().upper()
        if not titulo:
            continue
        if tipo not in tipos_validos:
            raise ValidationError(f"Tipo de resposta inválido na questão {idx}.")
        questoes_limpas.append((idx, titulo, tipo))

    if not questoes_limpas:
        raise ValidationError("Cadastre ao menos uma questão para a atividade.")

    atividade = Atividade.objects.create(
        turma=turma,
        criado_por=usuario.professor,
        nome=nome_limpo,
        instrucoes=(instrucoes or "").strip(),
        data_lancamento=dt_lanc,
        data_limite_entrega=dt_lim,
        nota_maxima=round(nota_val, 2),
        eh_modelo=True,
    )

    for ordem, titulo, tipo in questoes_limpas:
        Questao.objects.create(
            atividade=atividade,
            ordem=ordem,
            titulo=titulo,
            tipo_resposta=tipo,
        )

    for arq in arquivos_exemplo or []:
        rules.validar_extensao_arquivo(arq.name)
        ArquivoExemploAtividade.objects.create(
            atividade=atividade,
            nome_original=arq.name,
            arquivo=arq,
        )

    _notificar_alunos_nova_atividade(atividade)
    return atividade


@transaction.atomic
def reaproveitar_modelo_atividade(
    usuario: Usuario,
    *,
    modelo_id: int,
    turma_destino_id: int,
    data_lancamento: str | date,
    data_limite_entrega: str | date,
) -> Atividade:
    """RF05.3: Clona atividade do repositório de modelos para uma turma do professor."""
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem reaproveitar modelos.")

    modelo = obter_atividade(modelo_id)
    if not modelo.eh_modelo:
        raise ValidationError("A atividade selecionada não pertence ao repositório de modelos.")

    turma_destino = Turma.objects.filter(id=turma_destino_id).first()
    if turma_destino is None:
        raise NotFoundError("Turma de destino não encontrada.")
    if turma_destino.professor_responsavel_id != usuario.professor.id:
        raise PermissionDeniedError("Você só pode reaproveitar atividades em turmas pelas quais é responsável.")
    rules.validar_turma_aberta(turma_destino.encerrada)

    dt_lanc = _parse_data(data_lancamento, "lançamento")
    dt_lim = _parse_data(data_limite_entrega, "limite de entrega")
    if dt_lim < dt_lanc:
        raise ValidationError("A data limite de entrega não pode ser anterior à data de lançamento.")

    nova = Atividade.objects.create(
        turma=turma_destino,
        criado_por=usuario.professor,
        nome=modelo.nome,
        instrucoes=modelo.instrucoes,
        data_lancamento=dt_lanc,
        data_limite_entrega=dt_lim,
        nota_maxima=modelo.nota_maxima,
        eh_modelo=False,
        modelo_origem=modelo,
    )

    for q in modelo.questoes.all():
        Questao.objects.create(
            atividade=nova,
            ordem=q.ordem,
            titulo=q.titulo,
            tipo_resposta=q.tipo_resposta,
        )

    for ex in modelo.exemplos.all():
        ArquivoExemploAtividade.objects.create(
            atividade=nova,
            nome_original=ex.nome_original,
            arquivo=ex.arquivo.name,
        )

    _notificar_alunos_nova_atividade(nova)
    return nova


def obter_projeto_ativo_do_aluno_na_turma(usuario: Usuario, turma_id: int):
    if not usuario.eh_aluno:
        return None
    vinculo = (
        InscricaoProjeto.objects.select_related("projeto")
        .filter(
            aluno=usuario.aluno,
            status=StatusInscricao.ACEITA.value,
            projeto__status=StatusProjeto.ATIVO.value,
            projeto__turma_id=turma_id,
        )
        .first()
    )
    return vinculo.projeto if vinculo else None


@transaction.atomic
def submeter_atividade(
    usuario: Usuario,
    *,
    atividade_id: int,
    respostas_por_questao: dict[int, dict],
) -> Submissao:
    """RF05.4: Basta 1 membro inscrito em projeto da turma enviar para contar pelo projeto."""
    if not usuario.eh_aluno:
        raise PermissionDeniedError("Apenas alunos inscritos em projeto podem enviar submissões.")

    atividade = obter_atividade(atividade_id)
    rules.validar_turma_aberta(atividade.turma.encerrada)
    projeto = obter_projeto_ativo_do_aluno_na_turma(usuario, atividade.turma_id)
    if projeto is None:
        raise ValidationError("Você precisa estar inscrito em um projeto ativo desta turma para responder.")

    questoes = list(atividade.questoes.all())
    respostas_existentes = {}
    submissao_existente = Submissao.objects.filter(atividade=atividade, projeto=projeto).first()
    if submissao_existente:
        respostas_existentes = {
            r.questao_id: r for r in submissao_existente.respostas.all()
        }

    # Valida todas as questões antes de gravar
    preparadas = []
    for q in questoes:
        dado = respostas_por_questao.get(q.id, {})
        texto = dado.get("texto", "")
        arquivo = dado.get("arquivo")
        resp_antiga = respostas_existentes.get(q.id)
        nome_arq = arquivo.name if arquivo else (resp_antiga.nome_arquivo_original if resp_antiga else None)

        rules.validar_resposta_questao(
            tipo_resposta=q.tipo_resposta,
            texto=texto,
            nome_arquivo=nome_arq,
        )
        preparadas.append((q, texto, arquivo, resp_antiga))

    if submissao_existente:
        submissao = submissao_existente
        submissao.autor_aluno = usuario.aluno
        submissao.save(update_fields=["autor_aluno", "enviado_em"])
    else:
        submissao = Submissao.objects.create(
            atividade=atividade,
            projeto=projeto,
            autor_aluno=usuario.aluno,
        )

    for q, texto, arquivo, resp_antiga in preparadas:
        if resp_antiga:
            resp_antiga.texto = texto or ""
            if arquivo:
                resp_antiga.arquivo = arquivo
                resp_antiga.nome_arquivo_original = arquivo.name
            resp_antiga.save()
        else:
            RespostaQuestao.objects.create(
                submissao=submissao,
                questao=q,
                texto=texto or "",
                arquivo=arquivo,
                nome_arquivo_original=arquivo.name if arquivo else "",
            )

    repositories.registrar_notificacao(
        atividade.turma.professor_responsavel.usuario_id,
        f"O projeto '{projeto.nome}' enviou resposta na atividade '{atividade.nome}'.",
        link=f"/atividades/{atividade.id}/#submissao-{submissao.id}",
    )

    return submissao
