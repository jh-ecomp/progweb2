from domain.entities import (
    ItemNotaPeso,
    MembroInscrito,
    StatusProjeto,
    TipoRespostaQuestao,
)
from domain.exceptions import ValidationError

EXTENSOES_ANEXO_PERMITIDAS = frozenset({"png", "jpg", "jpeg", "gif", "webp", "pdf", "docx"})
EXTENSOES_TEXTO_PROJETO = frozenset({"pdf", "docx"})
LIMITE_CARACTERES_QUESTAO = 5000


def validar_orientador_projeto(professor_id: int, professor_responsavel_turma_id: int) -> None:
    """RF04.2: Professor responsável pela turma não pode orientar projeto da mesma turma."""
    if professor_id == professor_responsavel_turma_id:
        raise ValidationError(
            "O professor responsável pela turma não pode ser orientador de um projeto da mesma turma."
        )


def validar_aluno_sem_projeto_ativo(ja_possui_projeto_ativo: bool) -> None:
    """RF03.2: Aluno só pode estar inscrito em um projeto ativo por vez."""
    if ja_possui_projeto_ativo:
        raise ValidationError("O aluno já está inscrito em um projeto ativo.")


def validar_matricula_unica_ativa(ja_possui_turma_ativa: bool) -> None:
    """Aluno não pode estar matriculado em mais de uma turma em andamento."""
    if ja_possui_turma_ativa:
        raise ValidationError(
            "Você já está matriculado em uma turma em andamento. Aguarde o encerramento dela para se matricular em outra."
        )


def validar_aluno_matriculado_na_turma(esta_matriculado: bool) -> None:
    """Aluno só pode ingressar em projeto de turma na qual já está matriculado."""
    if not esta_matriculado:
        raise ValidationError(
            "O aluno precisa estar matriculado na turma deste projeto para participar dele."
        )


def validar_turma_aberta(encerrada: bool) -> None:
    """Bloqueia novas matrículas ou movimentações em turmas já encerradas."""
    if encerrada:
        raise ValidationError("Esta turma já foi encerrada.")


def determinar_sucessao_lideranca(
    lider_saindo_id: int,
    membros_ativos: list[MembroInscrito],
) -> tuple[str, int | None]:
    """
    RF03.6 / RF03.7: Ao sair o líder, assume o membro mais antigo inscrito.
    Se não restar ninguém, o projeto fica órfão (ARQUIVADO).
    """
    restantes = [m for m in membros_ativos if m.aluno_id != lider_saindo_id]
    if not restantes:
        return StatusProjeto.ARQUIVADO.value, None
    mais_antigo = min(restantes, key=lambda m: (m.criado_em, m.aluno_id))
    return StatusProjeto.ATIVO.value, mais_antigo.aluno_id


def validar_extensao_arquivo(nome_arquivo: str, permitidas: frozenset[str] = EXTENSOES_ANEXO_PERMITIDAS) -> str:
    partes = (nome_arquivo or "").strip().rsplit(".", 1)
    if len(partes) != 2 or not partes[1]:
        raise ValidationError("O arquivo enviado precisa ter uma extensão válida.")
    ext = partes[1].lower()
    if ext not in permitidas:
        lista = ", ".join(sorted(permitidas))
        raise ValidationError(f"Extensão '.{ext}' não permitida. Use: {lista}.")
    return ext


def validar_resposta_questao(
    *,
    tipo_resposta: str,
    texto: str | None,
    nome_arquivo: str | None,
) -> None:
    """RF05.2: Valida limite de 5000 caracteres e obrigatoriedade conforme formato da questão."""
    texto_limpo = (texto or "").strip()
    if len(texto or "") > LIMITE_CARACTERES_QUESTAO:
        raise ValidationError(f"A resposta em texto excede o limite de {LIMITE_CARACTERES_QUESTAO} caracteres.")

    tem_arquivo = bool((nome_arquivo or "").strip())
    if tem_arquivo:
        validar_extensao_arquivo(nome_arquivo, EXTENSOES_ANEXO_PERMITIDAS)

    if tipo_resposta == TipoRespostaQuestao.TEXTO.value:
        if not texto_limpo:
            raise ValidationError("Esta questão exige uma resposta em texto.")
    elif tipo_resposta == TipoRespostaQuestao.ANEXO.value:
        if not tem_arquivo:
            raise ValidationError("Esta questão exige o envio de um arquivo anexo.")
    elif tipo_resposta == TipoRespostaQuestao.MISTO.value:
        if not texto_limpo and not tem_arquivo:
            raise ValidationError("Envie ao menos texto ou anexo para responder a esta questão.")
    else:
        raise ValidationError("Tipo de resposta de questão inválido.")


def validar_composicao_banca(
    *,
    orientador_id: int | None,
    convidado_1_id: int,
    convidado_2_id: int,
) -> None:
    """RF07.1: Banca exige orientador definido e 2 professores convidados distintos."""
    if not orientador_id:
        raise ValidationError("O projeto precisa ter um professor orientador antes de agendar a banca.")
    membros = {orientador_id, convidado_1_id, convidado_2_id}
    if len(membros) < 3:
        raise ValidationError("A banca deve ser composta pelo orientador e dois convidados distintos.")


def validar_nota(valor: float, maximo: float = 10.0) -> float:
    if valor < 0 or valor > maximo:
        raise ValidationError(f"A nota deve estar entre 0 e {maximo}.")
    return round(float(valor), 2)


def calcular_nota_final_banca(
    nota_orientador: float | None,
    nota_convidado_1: float | None,
    nota_convidado_2: float | None,
) -> float | None:
    """RF07.4: Média aritmética simples das 3 notas quando todas forem lançadas."""
    notas = [nota_orientador, nota_convidado_1, nota_convidado_2]
    for n in notas:
        if n is not None:
            validar_nota(float(n), 10.0)
    if any(n is None for n in notas):
        return None
    return round((float(nota_orientador) + float(nota_convidado_1) + float(nota_convidado_2)) / 3.0, 2)


def calcular_media_ponderada(itens: list[ItemNotaPeso]) -> float:
    """RF06.4: Calcula média ponderada validando pesos positivos."""
    if not itens:
        raise ValidationError("Informe ao menos um item avaliativo com peso para calcular a média.")
    soma_pesos = 0.0
    soma_produtos = 0.0
    for item in itens:
        if item.peso <= 0:
            raise ValidationError("Todos os pesos devem ser maiores que zero.")
        if item.nota < 0:
            raise ValidationError("As notas não podem ser negativas.")
        soma_pesos += item.peso
        soma_produtos += item.nota * item.peso
    return round(soma_produtos / soma_pesos, 2)
