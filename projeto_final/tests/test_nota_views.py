from django.urls import reverse
import pytest

from services import atividade_service, auth_service, projeto_service, turma_service


@pytest.mark.django_db
class TestNotaViews:
    def test_fluxo_http_avaliar_submissao_boletim_e_fechamento(self, client):
        prof = auth_service.cadastrar_professor(
            siap="1501", nome="Prof. Daniel", email="daniel@ifpi.edu.br", senha="senha123"
        )
        turma = turma_service.criar_turma(
            prof.usuario, codigo_disciplina="EN2", nome_disciplina="Extensão Notas II", semestre="2026.2", turno="NOTURNO"
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026801", nome="Camila", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="camila@ifpi.edu.br", senha="senha123"
        )
        turma_service.matricular_aluno(aluno.usuario, turma_id=turma.id)
        projeto_service.criar_projeto(aluno.usuario, turma_id=turma.id, nome="Biblioteca Viva")

        ativ = atividade_service.criar_atividade(
            prof.usuario,
            turma_id=turma.id,
            nome="Entrega 1",
            data_lancamento="2026-08-01",
            data_limite_entrega="2026-08-15",
            nota_maxima=10.0,
            questoes_dados=[{"titulo": "Relato", "tipo_resposta": "TEXTO"}],
        )
        q = ativ.questoes.first()
        sub = atividade_service.submeter_atividade(
            aluno.usuario, atividade_id=ativ.id, respostas_por_questao={q.id: {"texto": "Texto entregue"}}
        )

        client.force_login(prof.usuario)
        resp_av = client.post(reverse("avaliar_submissao", args=[sub.id]), {"nota": "9.0"})
        assert resp_av.status_code == 302

        resp_fech = client.post(
            reverse("fechamento_turma", args=[turma.id]),
            {f"peso_ativ_{ativ.id}": "2.0", "peso_defesa": "2.0"},
        )
        assert resp_fech.status_code == 200
        assert "4.5" in resp_fech.content.decode()  # (9*2 + 0*2) / 4 = 4.5

        client.force_login(aluno.usuario)
        resp_bol = client.get(reverse("meu_boletim"))
        assert resp_bol.status_code == 200
        assert "Biblioteca Viva" in resp_bol.content.decode()
        assert "9.0" in resp_bol.content.decode()
