from datetime import date
import pytest

from domain.exceptions import ValidationError
from infrastructure.models import Notificacao
from services import auth_service, banca_service, projeto_service, turma_service


@pytest.mark.django_db
class TestBancaService:
    def test_fluxo_banca_aceite_notificacao_texto_e_calculo_nota_final(self):
        p_resp = auth_service.cadastrar_professor(
            siap="1101", nome="Prof. Resp", email="b_resp@ifpi.edu.br", senha="senha123"
        )
        p_ori = auth_service.cadastrar_professor(
            siap="1102", nome="Prof. Ori", email="b_ori@ifpi.edu.br", senha="senha123"
        )
        p_c1 = auth_service.cadastrar_professor(
            siap="1103", nome="Prof. C1", email="b_c1@ifpi.edu.br", senha="senha123"
        )
        p_c2 = auth_service.cadastrar_professor(
            siap="1104", nome="Prof. C2", email="b_c2@ifpi.edu.br", senha="senha123"
        )
        turma = turma_service.criar_turma(
            p_resp.usuario, codigo_disciplina="EB1", nome_disciplina="Ext Banca", semestre="2026.2", turno="NOTURNO"
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026950", nome="Líder Banca", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="lbanca@ifpi.edu.br", senha="senha123"
        )
        turma_service.matricular_aluno(aluno.usuario, turma_id=turma.id)
        proj = projeto_service.criar_projeto(
            aluno.usuario, turma_id=turma.id, nome="Energia Limpa", orientador_id=p_ori.id
        )

        banca = banca_service.agendar_banca(
            p_resp.usuario,
            projeto_id=proj.id,
            data_defesa=date(2026, 12, 20),
            convidado_1_id=p_c1.id,
            convidado_2_id=p_c2.id,
        )

        assert Notificacao.objects.filter(
            usuario=aluno.usuario,
            mensagem__icontains="banca de defesa",
            link=f"/projetos/{proj.id}/",
        ).exists()

        # Líder envia texto do projeto -> responsáveis/orientador vão para detalhes do projeto;
        # convidados vão direto para a página da banca daquele projeto
        banca_service.enviar_texto_projeto(
            aluno.usuario,
            projeto_id=proj.id,
            texto="Monografia completa do projeto Energia Limpa.",
        )
        assert Notificacao.objects.filter(
            usuario=p_c1.usuario,
            mensagem__icontains="texto para avaliação",
            link=f"/bancas/#banca-{banca.id}",
        ).exists()
        assert Notificacao.objects.filter(
            usuario=p_c2.usuario,
            mensagem__icontains="texto para avaliação",
            link=f"/bancas/#banca-{banca.id}",
        ).exists()
        assert Notificacao.objects.filter(
            usuario=p_ori.usuario,
            mensagem__icontains="texto para avaliação",
            link=f"/projetos/{proj.id}/",
        ).exists()
        assert Notificacao.objects.filter(
            usuario=p_resp.usuario,
            mensagem__icontains="texto para avaliação",
            link=f"/projetos/{proj.id}/",
        ).exists()

        # Bloqueia lançamento antes da data da defesa
        with pytest.raises(ValidationError, match="a partir da data da defesa"):
            banca_service.lancar_nota_banca(
                p_ori.usuario, banca_id=banca.id, nota=9.0, data_referencia=date(2026, 12, 19)
            )

        # Convidado precisa aceitar o termo antes de lançar nota
        with pytest.raises(ValidationError, match="Aceite o termo"):
            banca_service.lancar_nota_banca(
                p_c1.usuario, banca_id=banca.id, nota=8.0, data_referencia=date(2026, 12, 20)
            )

        banca_service.responder_convite_banca(p_c1.usuario, banca_id=banca.id, aceitar=True)
        banca_service.responder_convite_banca(p_c2.usuario, banca_id=banca.id, aceitar=True)

        banca_service.lancar_nota_banca(p_ori.usuario, banca_id=banca.id, nota=9.5, data_referencia=date(2026, 12, 20))
        banca_service.lancar_nota_banca(p_c1.usuario, banca_id=banca.id, nota=8.5, data_referencia=date(2026, 12, 20))
        banca = banca_service.lancar_nota_banca(p_c2.usuario, banca_id=banca.id, nota=9.0, data_referencia=date(2026, 12, 20))

        assert banca.nota_final_banca == 9.0
