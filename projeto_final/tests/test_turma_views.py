import pytest
from django.urls import reverse

from services import auth_service, turma_service


@pytest.mark.django_db
class TestTurmaViews:
    def test_fluxo_http_criar_turma_e_matricular_aluno(self, client):
        prof = auth_service.cadastrar_professor(
            siap="8801",
            nome="Prof. Marcos",
            email="marcos@ifpi.edu.br",
            senha="senha123",
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026301",
            nome="Beatriz",
            curso="Análise e Desenvolvimento de Sistemas (ADS)",
            email="beatriz@ifpi.edu.br",
            senha="senha123",
        )

        client.force_login(prof.usuario)
        resp_criar = client.post(
            reverse("criar_turma"),
            {
                "codigo_disciplina": "EXT-II",
                "nome_disciplina": "Extensão Tecnológica II",
                "semestre": "2026.2",
                "turno": "VESPERTINO",
            },
        )
        assert resp_criar.status_code == 302

        client.force_login(aluno.usuario)
        resp_lista = client.get(reverse("turmas_lista"))
        assert resp_lista.status_code == 200
        assert "Extensão Tecnológica II" in resp_lista.content.decode()

        turma_id = prof.turmas_responsaveis.first().id
        resp_mat = client.post(reverse("matricular_turma", args=[turma_id]))
        assert resp_mat.status_code == 302

        resp_detalhe = client.get(reverse("turma_detalhe", args=[turma_id]))
        assert resp_detalhe.status_code == 200
        assert "Beatriz" in resp_detalhe.content.decode()

    def test_fluxo_http_bloqueio_segunda_turma_projeto_outra_turma_e_encerramento(self, client):
        prof = auth_service.cadastrar_professor(
            siap="8802",
            nome="Prof. Cláudio",
            email="claudio@ifpi.edu.br",
            senha="senha123",
        )
        t1 = turma_service.criar_turma(
            prof.usuario,
            codigo_disciplina="EXT-10",
            nome_disciplina="Extensão X",
            semestre="2026.1",
            turno="MATUTINO",
        )
        t2 = turma_service.criar_turma(
            prof.usuario,
            codigo_disciplina="EXT-20",
            nome_disciplina="Extensão XX",
            semestre="2026.2",
            turno="NOTURNO",
        )
        a1 = auth_service.cadastrar_aluno(
            matricula="2026311",
            nome="Aluno T1",
            curso="Engenharia Civil",
            email="at1@ifpi.edu.br",
            senha="senha123",
        )
        a2 = auth_service.cadastrar_aluno(
            matricula="2026312",
            nome="Aluno T2",
            curso="Licenciatura em Física",
            email="at2@ifpi.edu.br",
            senha="senha123",
        )

        # a2 cria projeto em t2
        client.force_login(a2.usuario)
        client.post(reverse("matricular_turma", args=[t2.id]))
        client.post(reverse("criar_projeto", args=[t2.id]), {"nome": "Projeto Exclusivo T2"})
        proj_t2 = t2.projetos.first()

        # a1 se matricula em t1 -> bloqueado de se matricular em t2 e de entrar em proj_t2
        client.force_login(a1.usuario)
        client.post(reverse("matricular_turma", args=[t1.id]))
        client.post(reverse("matricular_turma", args=[t2.id]))
        assert not t2.matriculas.filter(aluno=a1).exists()

        client.post(reverse("solicitar_inscricao", args=[proj_t2.id]))
        assert not proj_t2.inscricoes.filter(aluno=a1).exists()

        # Prof encerra t1 via HTTP -> a1 agora consegue se matricular em t2 e solicitar inscrição em proj_t2
        client.force_login(prof.usuario)
        resp_enc = client.post(reverse("encerrar_turma", args=[t1.id]))
        assert resp_enc.status_code == 302
        t1.refresh_from_db()
        assert t1.encerrada is True

        client.force_login(a1.usuario)
        client.post(reverse("matricular_turma", args=[t2.id]))
        assert t2.matriculas.filter(aluno=a1).exists()

        client.post(reverse("solicitar_inscricao", args=[proj_t2.id]))
        assert proj_t2.inscricoes.filter(aluno=a1).exists()

    def test_abas_turma_contador_entregas_e_setas_navegacao(self, client):
        from services import atividade_service, projeto_service

        prof = auth_service.cadastrar_professor(
            siap="8810", nome="Prof. Abas", email="abas_p@ifpi.edu.br", senha="senha123"
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026881",
            nome="Aluno Abas",
            curso="Análise e Desenvolvimento de Sistemas (ADS)",
            email="abas_a@ifpi.edu.br",
            senha="senha123",
        )
        turma = turma_service.criar_turma(
            prof.usuario, codigo_disciplina="ABA1", nome_disciplina="Turma Abas", semestre="2026.2", turno="NOTURNO"
        )
        turma_service.matricular_aluno(aluno.usuario, turma_id=turma.id)
        projeto_service.criar_projeto(aluno.usuario, turma_id=turma.id, nome="Projeto Abas")
        ativ = atividade_service.criar_atividade(
            prof.usuario,
            turma_id=turma.id,
            nome="Atividade Abas",
            data_lancamento="2026-08-01",
            data_limite_entrega="2026-08-20",
            nota_maxima=10.0,
            questoes_dados=[{"titulo": "Q1", "tipo_resposta": "TEXTO"}],
        )

        # Aluno já participa de projeto -> sem botão "Criar projeto nesta turma"; 0/1 entregue
        client.force_login(aluno.usuario)
        html_antes = client.get(reverse("turma_detalhe", args=[turma.id])).content.decode()
        assert "Criar projeto nesta turma" not in html_antes
        assert "Atividades (0/1)" in html_antes
        assert "data-history-back" in html_antes
        assert "data-history-forward" in html_antes

        # Submete atividade -> 1/1 entregue com destaque marfim
        q = ativ.questoes.first()
        atividade_service.submeter_atividade(
            aluno.usuario, atividade_id=ativ.id, respostas_por_questao={q.id: {"texto": "Feito"}}
        )
        html_depois = client.get(reverse("turma_detalhe", args=[turma.id])).content.decode()
        assert "Atividades (1/1)" in html_depois
        assert "atividade-item--entregue" in html_depois

        # Professor vê total de atividades (1) e 1/1 submissões
        client.force_login(prof.usuario)
        html_prof = client.get(reverse("turma_detalhe", args=[turma.id])).content.decode()
        assert "Atividades (1)" in html_prof
        assert "1/1 submissões" in html_prof
