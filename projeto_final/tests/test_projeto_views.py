import pytest
from django.urls import reverse

from domain.entities import StatusProjeto
from services import auth_service, turma_service


@pytest.mark.django_db
class TestProjetoViews:
    def test_fluxo_http_criar_projeto_inscrever_orientar_arquivar_e_delegar(self, client):
        prof_resp = auth_service.cadastrar_professor(
            siap="5001", nome="Prof. Resp", email="p_resp@ifpi.edu.br", senha="senha123"
        )
        prof_orient = auth_service.cadastrar_professor(
            siap="5002", nome="Prof. Orient", email="p_orient@ifpi.edu.br", senha="senha123"
        )
        turma = turma_service.criar_turma(
            prof_resp.usuario,
            codigo_disciplina="EXT3",
            nome_disciplina="Extensão III",
            semestre="2026.2",
            turno="MATUTINO",
        )
        a1 = auth_service.cadastrar_aluno(
            matricula="2026501", nome="Alice", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="alice@ifpi.edu.br", senha="senha123"
        )
        a2 = auth_service.cadastrar_aluno(
            matricula="2026502", nome="Bruno", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="bruno@ifpi.edu.br", senha="senha123"
        )
        turma_service.matricular_aluno(a1.usuario, turma_id=turma.id)
        turma_service.matricular_aluno(a2.usuario, turma_id=turma.id)

        # Alice cria projeto via POST
        client.force_login(a1.usuario)
        resp_criar = client.post(
            reverse("criar_projeto", args=[turma.id]),
            {"nome": "Horta Comunitária Digital", "orientador_id": ""},
        )
        assert resp_criar.status_code == 302
        proj = turma.projetos.first()
        assert proj is not None

        # Prof. Orient assume orientação via POST
        client.force_login(prof_orient.usuario)
        resp_orient = client.post(reverse("inscrever_orientador", args=[proj.id]))
        assert resp_orient.status_code == 302
        proj.refresh_from_db()
        assert proj.orientador_id == prof_orient.id

        # Alice sai como única integrante -> arquivado
        client.force_login(a1.usuario)
        client.post(reverse("desinscrever_projeto", args=[proj.id]))
        proj.refresh_from_db()
        assert proj.status == StatusProjeto.ARQUIVADO.value

        # Prof. Resp delega Bruno como novo líder
        client.force_login(prof_resp.usuario)
        resp_arq = client.get(reverse("projetos_arquivados"))
        assert "Horta Comunitária Digital" in resp_arq.content.decode()
        client.post(reverse("delegar_lider", args=[proj.id]), {"novo_lider_id": a2.id})
        proj.refresh_from_db()
        assert proj.status == StatusProjeto.ATIVO.value
        assert proj.lider_id == a2.id

    def test_ordenacao_e_controle_acesso_detalhes_projeto(self, client):
        p_resp = auth_service.cadastrar_professor(
            siap="5101", nome="Prof. Resp", email="ord_resp@ifpi.edu.br", senha="senha123"
        )
        p_ori = auth_service.cadastrar_professor(
            siap="5102", nome="Prof. Ori", email="ord_ori@ifpi.edu.br", senha="senha123"
        )
        p_outro = auth_service.cadastrar_professor(
            siap="5103", nome="Prof. Outro", email="ord_outro@ifpi.edu.br", senha="senha123"
        )

        t_resp = turma_service.criar_turma(
            p_resp.usuario, codigo_disciplina="ORD1", nome_disciplina="Turma Resp", semestre="2026.2", turno="NOTURNO"
        )
        t_outro = turma_service.criar_turma(
            p_outro.usuario, codigo_disciplina="ORD2", nome_disciplina="Turma Outro", semestre="2026.2", turno="MATUTINO"
        )

        a1 = auth_service.cadastrar_aluno(
            matricula="2026551", nome="Aluno 1", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="oa1@ifpi.edu.br", senha="senha123"
        )
        a2 = auth_service.cadastrar_aluno(
            matricula="2026552", nome="Aluno 2", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="oa2@ifpi.edu.br", senha="senha123"
        )
        a3 = auth_service.cadastrar_aluno(
            matricula="2026553", nome="Aluno 3", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="oa3@ifpi.edu.br", senha="senha123"
        )
        turma_service.matricular_aluno(a1.usuario, turma_id=t_resp.id)
        turma_service.matricular_aluno(a2.usuario, turma_id=t_resp.id)
        turma_service.matricular_aluno(a3.usuario, turma_id=t_outro.id)

        client.force_login(a1.usuario)
        client.post(reverse("criar_projeto", args=[t_resp.id]), {"nome": "Proj Resp", "orientador_id": ""})
        proj_resp = t_resp.projetos.first()

        client.force_login(a2.usuario)
        client.post(reverse("criar_projeto", args=[t_resp.id]), {"nome": "Proj Resp 2", "orientador_id": ""})
        proj_resp_2 = t_resp.projetos.exclude(id=proj_resp.id).first()

        client.force_login(a3.usuario)
        client.post(reverse("criar_projeto", args=[t_outro.id]), {"nome": "Proj Ori", "orientador_id": str(p_resp.id)})
        proj_ori = t_outro.projetos.first()

        # Professor p_resp vê Turma Resp antes de Turma Outro
        client.force_login(p_resp.usuario)
        html_turmas_prof = client.get(reverse("turmas_lista")).content.decode()
        assert html_turmas_prof.index("Turma Resp") < html_turmas_prof.index("Turma Outro")

        # Professor p_resp vê projetos da turma responsável antes dos orientados
        html_proj_prof = client.get(reverse("projetos_lista")).content.decode()
        assert html_proj_prof.index("Proj Resp") < html_proj_prof.index("Proj Ori")

        # Professor p_ori (nem responsável nem orientador) recebe 403 nos detalhes
        client.force_login(p_ori.usuario)
        assert client.get(reverse("projeto_detalhe", args=[proj_resp.id])).status_code == 403

        # Professor p_resp (orientador de proj_ori e responsável de proj_resp) acessa ambos
        client.force_login(p_resp.usuario)
        assert client.get(reverse("projeto_detalhe", args=[proj_resp.id])).status_code == 200
        assert client.get(reverse("projeto_detalhe", args=[proj_ori.id])).status_code == 200

        # Aluno a1 vê Turma Resp primeiro
        client.force_login(a1.usuario)
        html_turmas_a1 = client.get(reverse("turmas_lista")).content.decode()
        assert html_turmas_a1.index("Turma Resp") < html_turmas_a1.index("Turma Outro")

        # Aluno a1 vê Proj Resp primeiro, depois Proj Resp 2 (mesma turma), depois Proj Ori
        html_proj_a1 = client.get(reverse("projetos_lista")).content.decode()
        assert html_proj_a1.index("Proj Resp") < html_proj_a1.index("Proj Resp 2") < html_proj_a1.index("Proj Ori")

        # Aluno a1 NÃO acessa detalhes de proj_resp_2 (não faz parte) nem de proj_ori
        assert client.get(reverse("projeto_detalhe", args=[proj_resp.id])).status_code == 200
        assert client.get(reverse("projeto_detalhe", args=[proj_resp_2.id])).status_code == 403
        assert client.get(reverse("projeto_detalhe", args=[proj_ori.id])).status_code == 403
