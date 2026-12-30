from django.core.files.uploadedfile import SimpleUploadedFile
import pytest

from domain.exceptions import ValidationError
from services import atividade_service, auth_service, projeto_service, turma_service


@pytest.mark.django_db
class TestAtividadeService:
    def test_criar_clonar_modelo_e_submissao_unica_por_projeto(self):
        p1 = auth_service.cadastrar_professor(
            siap="4001", nome="Prof. 1", email="p1@ifpi.edu.br", senha="senha123"
        )
        p2 = auth_service.cadastrar_professor(
            siap="4002", nome="Prof. 2", email="p2@ifpi.edu.br", senha="senha123"
        )
        t1 = turma_service.criar_turma(
            p1.usuario, codigo_disciplina="E1", nome_disciplina="Ext 1", semestre="2026.2", turno="NOTURNO"
        )
        t2 = turma_service.criar_turma(
            p2.usuario, codigo_disciplina="E2", nome_disciplina="Ext 2", semestre="2026.2", turno="MATUTINO"
        )

        a1 = auth_service.cadastrar_aluno(
            matricula="2026401", nome="A1", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="a1@ifpi.edu.br", senha="senha123"
        )
        a2 = auth_service.cadastrar_aluno(
            matricula="2026402", nome="A2", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="a2@ifpi.edu.br", senha="senha123"
        )
        turma_service.matricular_aluno(a1.usuario, turma_id=t1.id)
        turma_service.matricular_aluno(a2.usuario, turma_id=t1.id)

        proj = projeto_service.criar_projeto(a1.usuario, turma_id=t1.id, nome="Projeto Solar")
        insc = projeto_service.solicitar_inscricao(a2.usuario, projeto_id=proj.id)
        projeto_service.aceitar_inscricao(a1.usuario, inscricao_id=insc.id)

        exemplo_pdf = SimpleUploadedFile("modelo_relatorio.pdf", b"%PDF-1.4 exemplo", content_type="application/pdf")
        ativ = atividade_service.criar_atividade(
            p1.usuario,
            turma_id=t1.id,
            nome="Relatório Parcial",
            instrucoes="Siga o modelo de relatório em anexo.",
            data_lancamento="2026-08-01",
            data_limite_entrega="2026-08-20",
            nota_maxima=10.0,
            questoes_dados=[
                {"titulo": "Descreva os resultados", "tipo_resposta": "TEXTO"},
                {"titulo": "Anexe evidência", "tipo_resposta": "ANEXO"},
            ],
            arquivos_exemplo=[exemplo_pdf],
        )
        assert ativ.eh_modelo is True
        assert ativ.instrucoes == "Siga o modelo de relatório em anexo."
        assert ativ.questoes.count() == 2

        # Todos os alunos matriculados na turma t1 recebem notificação da nova atividade
        from infrastructure.models import Notificacao
        assert Notificacao.objects.filter(usuario=a1.usuario, mensagem__icontains="Relatório Parcial").exists()
        assert Notificacao.objects.filter(usuario=a2.usuario, mensagem__icontains="Relatório Parcial").exists()

        # Prof. 2 reaproveita a atividade do repositório de modelos na turma t2
        clonada = atividade_service.reaproveitar_modelo_atividade(
            p2.usuario,
            modelo_id=ativ.id,
            turma_destino_id=t2.id,
            data_lancamento="2026-09-01",
            data_limite_entrega="2026-09-15",
        )
        assert clonada.turma_id == t2.id
        assert clonada.instrucoes == "Siga o modelo de relatório em anexo."
        assert clonada.eh_modelo is False
        assert clonada.questoes.count() == 2
        assert clonada.exemplos.count() == 1

        q_texto, q_anexo = list(ativ.questoes.all())

        # Rejeita texto > 5000 caracteres
        with pytest.raises(ValidationError, match="5000"):
            atividade_service.submeter_atividade(
                a2.usuario,
                atividade_id=ativ.id,
                respostas_por_questao={
                    q_texto.id: {"texto": "x" * 5001, "arquivo": None},
                    q_anexo.id: {
                        "texto": "",
                        "arquivo": SimpleUploadedFile("evidencia.png", b"img", content_type="image/png"),
                    },
                },
            )

        # Submissão válida por 1 membro (a2) conta para o projeto inteiro
        sub = atividade_service.submeter_atividade(
            a2.usuario,
            atividade_id=ativ.id,
            respostas_por_questao={
                q_texto.id: {"texto": "Resultados alcançados com 40 famílias.", "arquivo": None},
                q_anexo.id: {
                    "texto": "",
                    "arquivo": SimpleUploadedFile("evidencia.png", b"img", content_type="image/png"),
                },
            },
        )
        assert sub.projeto_id == proj.id
        assert ativ.submissoes.count() == 1
        notif_sub = Notificacao.objects.filter(
            usuario=p1.usuario,
            link=f"/atividades/{ativ.id}/#submissao-{sub.id}",
        ).first()
        assert notif_sub is not None
        assert "Projeto Solar" in notif_sub.mensagem
