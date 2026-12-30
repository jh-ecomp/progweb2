from datetime import date
from django.urls import reverse
import pytest

from services import auth_service, projeto_service, turma_service


@pytest.mark.django_db
class TestBancaViews:
    def test_fluxo_http_agendar_banca_termo_no_perfil_texto_e_notas(self, client):
        p_resp = auth_service.cadastrar_professor(
            siap="6101", nome="Prof. Resp", email="bv_resp@ifpi.edu.br", senha="senha123"
        )
        p_ori = auth_service.cadastrar_professor(
            siap="6102", nome="Prof. Ori", email="bv_ori@ifpi.edu.br", senha="senha123"
        )
        p_c1 = auth_service.cadastrar_professor(
            siap="6103", nome="Prof. Conv1", email="bv_c1@ifpi.edu.br", senha="senha123"
        )
        p_c2 = auth_service.cadastrar_professor(
            siap="6104", nome="Prof. Conv2", email="bv_c2@ifpi.edu.br", senha="senha123"
        )

        turma = turma_service.criar_turma(
            p_resp.usuario, codigo_disciplina="EB2", nome_disciplina="Ext Banca Web", semestre="2026.2", turno="NOTURNO"
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026991", nome="Líder Web", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="lweb@ifpi.edu.br", senha="senha123"
        )
        turma_service.matricular_aluno(aluno.usuario, turma_id=turma.id)
        proj = projeto_service.criar_projeto(
            aluno.usuario, turma_id=turma.id, nome="Saúde Conectada", orientador_id=p_ori.id
        )

        # Agendar banca para hoje para permitir lançamento imediato da nota via HTTP
        hoje_iso = date.today().isoformat()
        client.force_login(p_resp.usuario)
        resp_ag = client.post(
            reverse("agendar_banca", args=[proj.id]),
            {"data_defesa": hoje_iso, "convidado_1_id": p_c1.id, "convidado_2_id": p_c2.id},
        )
        assert resp_ag.status_code == 302
        proj.refresh_from_db()
        banca = proj.banca

        # Aluno líder envia texto do projeto via HTTP
        client.force_login(aluno.usuario)
        client.post(
            reverse("enviar_texto_projeto", args=[proj.id]),
            {"texto_projeto": "Texto final para leitura da banca examinadora."},
        )

        # Convidado 1 vê termo de aceite no próprio perfil + notificação na barra direita
        client.force_login(p_c1.usuario)
        resp_perfil = client.get(reverse("perfil"))
        html_perfil = resp_perfil.content.decode()
        assert "Termos de Aceite de Banca Pendentes" in html_perfil
        assert "texto para avaliação" in html_perfil

        # Ao marcar notificações como lidas, elas desaparecem da lista
        client.post(reverse("ler_notificacoes"))
        resp_perfil_lida = client.get(reverse("perfil"))
        assert "texto para avaliação" not in resp_perfil_lida.content.decode()

        client.post(reverse("responder_convite_banca", args=[banca.id]), {"decisao": "aceitar"})
        client.post(reverse("lancar_nota_banca", args=[banca.id]), {"nota": "8.0"})

        # Convidado 2 aceita e lança nota
        client.force_login(p_c2.usuario)
        client.post(reverse("responder_convite_banca", args=[banca.id]), {"decisao": "aceitar"})
        client.post(reverse("lancar_nota_banca", args=[banca.id]), {"nota": "9.0"})

        # Orientador vê texto e lança nota
        client.force_login(p_ori.usuario)
        resp_bancas = client.get(reverse("minhas_bancas"))
        assert "Texto final para leitura da banca examinadora." in resp_bancas.content.decode()
        client.post(reverse("lancar_nota_banca", args=[banca.id]), {"nota": "10.0"})

        banca.refresh_from_db()
        assert banca.nota_final_banca == 9.0
