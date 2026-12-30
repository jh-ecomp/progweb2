import pytest
from django.urls import reverse

from services import auth_service, projeto_service, turma_service


@pytest.mark.django_db
class TestAuthViews:
    def test_usuario_anonimo_redirecionado_para_login(self, client):
        resp = client.get(reverse("home"))
        assert resp.status_code == 302
        assert "/login/" in resp.url

    def test_fluxo_cadastro_login_perfil_e_protecao_403_por_papel(self, client):
        resp_cad = client.post(
            reverse("cadastro_aluno"),
            {
                "nome": "Maria Souza",
                "matricula": "2026100",
                "curso": "Análise e Desenvolvimento de Sistemas (ADS)",
                "email": "maria@ifpi.edu.br",
                "senha": "senha123",
            },
        )
        assert resp_cad.status_code == 302
        resp_home = client.get(reverse("home"), follow=True)
        assert resp_home.status_code == 200
        assert "Maria Souza" in resp_home.content.decode()
        assert "Feed" not in resp_home.content.decode()

        # Aluno tentando acessar rota exclusiva de professor recebe 403 personalizado
        resp_403 = client.get(reverse("modelos_lista"))
        assert resp_403.status_code == 403
        assert "Erro 403" in resp_403.content.decode()

        # Página 404 personalizada
        resp_404 = client.get("/rota-inexistente-xyz/")
        assert resp_404.status_code == 404
        assert "Erro 404" in resp_404.content.decode()

        # Editar perfil via HTTP
        resp_perfil = client.post(
            reverse("perfil"),
            {
                "nome": "Maria Clara Souza",
                "email": "maria@ifpi.edu.br",
                "matricula": "2026100",
                "curso": "Licenciatura em Física",
            },
        )
        assert resp_perfil.status_code == 302
        resp_perfil_get = client.get(reverse("perfil"))
        assert "Maria Clara Souza" in resp_perfil_get.content.decode()

    def test_redirecionamento_pagina_inicial_por_perfil_e_vinculo(self, client):
        prof = auth_service.cadastrar_professor(
            siap="3301", nome="Prof. Inicio", email="prof_ini@ifpi.edu.br", senha="senha123"
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026331",
            nome="Aluno Inicio",
            curso="Análise e Desenvolvimento de Sistemas (ADS)",
            email="aluno_ini@ifpi.edu.br",
            senha="senha123",
        )

        # Professor sempre vai para /turmas/
        client.force_login(prof.usuario)
        resp_prof = client.get(reverse("home"))
        assert resp_prof.status_code == 302
        assert resp_prof.url == reverse("turmas_lista")

        # Aluno sem turma vai para /turmas/
        client.force_login(aluno.usuario)
        resp_sem_turma = client.get(reverse("home"))
        assert resp_sem_turma.status_code == 302
        assert resp_sem_turma.url == reverse("turmas_lista")

        # Aluno matriculado em turma (sem projeto) vai para a página da turma
        turma = turma_service.criar_turma(
            prof.usuario,
            codigo_disciplina="INI01",
            nome_disciplina="Extensão Inicial",
            semestre="2026.2",
            turno="NOTURNO",
        )
        turma_service.matricular_aluno(aluno.usuario, turma_id=turma.id)
        resp_com_turma = client.get(reverse("home"))
        assert resp_com_turma.status_code == 302
        assert resp_com_turma.url == reverse("turma_detalhe", args=[turma.id])

        # Aluno em projeto vai para a página do projeto
        proj = projeto_service.criar_projeto(aluno.usuario, turma_id=turma.id, nome="Projeto Inicial")
        resp_com_proj = client.get(reverse("home"))
        assert resp_com_proj.status_code == 302
        assert resp_com_proj.url == reverse("projeto_detalhe", args=[proj.id])

    def test_admin_nao_loga_na_tela_inicial_e_loga_no_django_admin(self, client):
        from infrastructure.models import Usuario

        Usuario.objects.create_superuser(
            email="admin@ifpi.edu.br",
            nome="Admin",
            password="adminpassword",
        )
        # Na tela de login inicial retorna "Usuário não cadastrado." sem redirecionar para erro 500
        resp_login = client.post(
            reverse("login"),
            {"email": "admin@ifpi.edu.br", "senha": "adminpassword"},
        )
        assert resp_login.status_code == 200
        assert "Usuário não cadastrado." in resp_login.content.decode()

        # No /admin/login/ o login do admin funciona normalmente
        resp_admin = client.post(
            "/admin/login/",
            {"username": "admin@ifpi.edu.br", "password": "adminpassword", "next": "/admin/"},
        )
        assert resp_admin.status_code == 302
        assert resp_admin.url == "/admin/"

    def test_abrir_notificacao_redireciona_e_marca_como_lida(self, client):
        from infrastructure.models import Notificacao

        prof = auth_service.cadastrar_professor(
            siap="3399", nome="Prof. Notif", email="notif_p@ifpi.edu.br", senha="senha123"
        )
        notif = Notificacao.objects.create(
            usuario=prof.usuario,
            mensagem="Nova submissão para avaliar",
            link="/turmas/",
        )
        client.force_login(prof.usuario)
        resp = client.get(reverse("abrir_notificacao", args=[notif.id]))
        assert resp.status_code == 302
        assert resp.url == "/turmas/"
        notif.refresh_from_db()
        assert notif.lida is True
