from datetime import datetime, timezone
import pytest

from domain.entities import ItemNotaPeso, MembroInscrito, StatusProjeto
from domain.exceptions import ValidationError
from domain import rules


def test_orientador_nao_pode_ser_responsavel_pela_turma():
    with pytest.raises(ValidationError, match="não pode ser orientador"):
        rules.validar_orientador_projeto(professor_id=7, professor_responsavel_turma_id=7)
    rules.validar_orientador_projeto(professor_id=8, professor_responsavel_turma_id=7)


def test_sucessao_lideranca_assume_mais_antigo_ou_arquiva():
    t1 = datetime(2026, 3, 1, 10, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 3, 2, 10, 0, tzinfo=timezone.utc)
    t3 = datetime(2026, 3, 3, 10, 0, tzinfo=timezone.utc)

    status, novo_lider = rules.determinar_sucessao_lideranca(
        lider_saindo_id=1,
        membros_ativos=[
            MembroInscrito(aluno_id=1, criado_em=t1),
            MembroInscrito(aluno_id=30, criado_em=t3),
            MembroInscrito(aluno_id=20, criado_em=t2),
        ],
    )
    assert status == StatusProjeto.ATIVO.value
    assert novo_lider == 20

    status_orfao, lider_orfao = rules.determinar_sucessao_lideranca(
        lider_saindo_id=1,
        membros_ativos=[MembroInscrito(aluno_id=1, criado_em=t1)],
    )
    assert status_orfao == StatusProjeto.ARQUIVADO.value
    assert lider_orfao is None


def test_validacao_questao_limite_5000_e_extensoes():
    with pytest.raises(ValidationError, match="5000"):
        rules.validar_resposta_questao(tipo_resposta="TEXTO", texto="a" * 5001, nome_arquivo=None)

    with pytest.raises(ValidationError, match="Extensão"):
        rules.validar_resposta_questao(tipo_resposta="ANEXO", texto="", nome_arquivo="script.exe")

    rules.validar_resposta_questao(tipo_resposta="ANEXO", texto="", nome_arquivo="relatorio.pdf")
    rules.validar_resposta_questao(tipo_resposta="ANEXO", texto="", nome_arquivo="entrega.docx")
    rules.validar_resposta_questao(tipo_resposta="MISTO", texto="Resumo", nome_arquivo="foto.png")


def test_banca_e_media_ponderada():
    with pytest.raises(ValidationError, match="distintos"):
        rules.validar_composicao_banca(orientador_id=1, convidado_1_id=1, convidado_2_id=2)

    assert rules.calcular_nota_final_banca(9.0, 8.0, None) is None
    assert rules.calcular_nota_final_banca(9.0, 8.0, 10.0) == 9.0

    media = rules.calcular_media_ponderada([
        ItemNotaPeso(nota=8.0, peso=2.0),
        ItemNotaPeso(nota=10.0, peso=3.0),
    ])
    assert media == 9.2


def test_regras_matricula_unica_turma_aberta_e_vinculo_projeto():
    with pytest.raises(ValidationError, match="turma em andamento"):
        rules.validar_matricula_unica_ativa(True)
    rules.validar_matricula_unica_ativa(False)

    with pytest.raises(ValidationError, match="matriculado na turma"):
        rules.validar_aluno_matriculado_na_turma(False)
    rules.validar_aluno_matriculado_na_turma(True)

    with pytest.raises(ValidationError, match="encerrada"):
        rules.validar_turma_aberta(True)
    rules.validar_turma_aberta(False)
