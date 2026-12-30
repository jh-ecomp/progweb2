from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
import pytest

from services import auth_service, projeto_service, turma_service


@pytest.mark.django_db
class TestAtividadeViews:
    def test_fluxo_http_criar_atividade_reaproveitar_modelo_e_submeter_multipart(self, client):
        prof = auth_service.cadastrar_professor(
            siap="3101", nome="Profa. Júlia", email="julia@ifpi.edu.br", senha="senha123"
        )
        t1 = turma_service.criar_turma(
            prof.usuario, codigo_disciplina="EX1", nome_disciplina="Extensão A", semestre="2026.2", turno="NOTURNO"
        )
        t2 = turma_service.criar_turma(
            prof.usuario, codigo_disciplina="EX2", nome_disciplina="Extensão B", semestre="2026.2", turno="VESPERTINO"
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026601", nome="Rafael", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="rafael@ifpi.edu.br", senha="senha123"
        )
        turma_service.matricular_aluno(aluno.usuario, turma_id=t1.id)
        projeto_service.criar_projeto(aluno.usuario, turma_id=t1.id, nome="Oficina de Robótica")

        client.force_login(prof.usuario)
        resp_criar = client.post(
            reverse("criar_atividade_form", args=[t1.id]),
            {
                "nome": "Plano de Trabalho",
                "data_lancamento": "2026-08-05",
                "data_limite_entrega": "2026-08-25",
                "nota_maxima": "10.0",
                "questao_titulo": ["Objetivo geral", "Documento base"],
                "questao_tipo": ["TEXTO", "ANEXO"],
            },
        )
        assert resp_criar.status_code == 302
        ativ = t1.atividades.first()
        assert ativ is not None

        # Reaproveita modelo na turma t2
        resp_clone = client.post(
            reverse("reaproveitar_modelo", args=[ativ.id]),
            {
                "turma_destino_id": t2.id,
                "data_lancamento": "2026-09-01",
                "data_limite_entrega": "2026-09-20",
            },
        )
        assert resp_clone.status_code == 302
        assert t2.atividades.count() == 1

        # Aluno submete texto + DOCX via multipart
        q1, q2 = list(ativ.questoes.all())
        client.force_login(aluno.usuario)
        docx = SimpleUploadedFile("plano.docx", b"conteudo docx", content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        resp_sub = client.post(
            reverse("submeter_atividade", args=[ativ.id]),
            {
                f"texto_{q1.id}": "Capacitar 30 estudantes do ensino médio.",
                f"arquivo_{q2.id}": docx,
            },
        )
        assert resp_sub.status_code == 302

        # Professor vê a submissão e o link de download do DOCX
        client.force_login(prof.usuario)
        resp_ver = client.get(reverse("atividade_detalhe", args=[ativ.id]))
        html = resp_ver.content.decode()
        assert "Oficina de Robótica" in html
        assert "plano.docx" in html

    def test_submissoes_sem_nota_primeiro_e_avaliadas_colapsadas(self, client):
        from services import atividade_service, nota_service

        prof = auth_service.cadastrar_professor(
            siap="3102", nome="Profa. Ordem", email="ordem@ifpi.edu.br", senha="senha123"
        )
        turma = turma_service.criar_turma(
            prof.usuario, codigo_disciplina="ORD", nome_disciplina="Turma Ordem", semestre="2026.2", turno="NOTURNO"
        )
        a1 = auth_service.cadastrar_aluno(
            matricula="2026611", nome="A1", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="oa1s@ifpi.edu.br", senha="senha123"
        )
        a2 = auth_service.cadastrar_aluno(
            matricula="2026612", nome="A2", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="oa2s@ifpi.edu.br", senha="senha123"
        )
        turma_service.matricular_aluno(a1.usuario, turma_id=turma.id)
        turma_service.matricular_aluno(a2.usuario, turma_id=turma.id)
        projeto_service.criar_projeto(a1.usuario, turma_id=turma.id, nome="Projeto Sem Nota")
        projeto_service.criar_projeto(a2.usuario, turma_id=turma.id, nome="Projeto Avaliado")

        ativ = atividade_service.criar_atividade(
            prof.usuario,
            turma_id=turma.id,
            nome="Entrega Ordem",
            data_lancamento="2026-08-01",
            data_limite_entrega="2026-08-20",
            nota_maxima=10.0,
            questoes_dados=[{"titulo": "Resumo", "tipo_resposta": "TEXTO"}],
        )
        q = ativ.questoes.first()
        atividade_service.submeter_atividade(
            a1.usuario, atividade_id=ativ.id, respostas_por_questao={q.id: {"texto": "Texto 1"}}
        )
        sub_avaliada = atividade_service.submeter_atividade(
            a2.usuario, atividade_id=ativ.id, respostas_por_questao={q.id: {"texto": "Texto 2"}}
        )
        nota_service.avaliar_submissao(prof.usuario, submissao_id=sub_avaliada.id, nota=8.5)

        client.force_login(prof.usuario)
        html = client.get(reverse("atividade_detalhe", args=[ativ.id])).content.decode()
        assert html.index("Projeto Sem Nota") < html.index("Projeto Avaliado")
        assert "data-toggle-submissao" in html
        assert "Detalhes" in html
        assert f'id="sub-body-{sub_avaliada.id}" hidden' in html
