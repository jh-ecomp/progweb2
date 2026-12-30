import pytest

from infrastructure.models import Banca, RegistroNota
from services import atividade_service, auth_service, nota_service, projeto_service, turma_service


@pytest.mark.django_db
class TestNotaService:
    def test_preservacao_de_notas_ao_trocar_de_projeto_e_media_ponderada_com_banca(self):
        prof_resp = auth_service.cadastrar_professor(
            siap="2101", nome="Prof. Resp", email="resp_n@ifpi.edu.br", senha="senha123"
        )
        prof_ori = auth_service.cadastrar_professor(
            siap="2102", nome="Prof. Ori", email="ori_n@ifpi.edu.br", senha="senha123"
        )
        prof_c1 = auth_service.cadastrar_professor(
            siap="2103", nome="Prof. C1", email="c1_n@ifpi.edu.br", senha="senha123"
        )
        prof_c2 = auth_service.cadastrar_professor(
            siap="2104", nome="Prof. C2", email="c2_n@ifpi.edu.br", senha="senha123"
        )

        turma = turma_service.criar_turma(
            prof_resp.usuario, codigo_disciplina="EN1", nome_disciplina="Ext Notas", semestre="2026.2", turno="NOTURNO"
        )

        a1 = auth_service.cadastrar_aluno(
            matricula="2026701", nome="Líder A", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="la@ifpi.edu.br", senha="senha123"
        )
        a2 = auth_service.cadastrar_aluno(
            matricula="2026702", nome="Viajante", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="viaj@ifpi.edu.br", senha="senha123"
        )
        a3 = auth_service.cadastrar_aluno(
            matricula="2026703", nome="Líder B", curso="Análise e Desenvolvimento de Sistemas (ADS)", email="lb@ifpi.edu.br", senha="senha123"
        )
        for al in (a1, a2, a3):
            turma_service.matricular_aluno(al.usuario, turma_id=turma.id)

        proj_a = projeto_service.criar_projeto(a1.usuario, turma_id=turma.id, nome="Projeto A", orientador_id=prof_ori.id)
        proj_b = projeto_service.criar_projeto(a3.usuario, turma_id=turma.id, nome="Projeto B", orientador_id=prof_ori.id)

        # Viajante entra no Projeto A
        insc_a = projeto_service.solicitar_inscricao(a2.usuario, projeto_id=proj_a.id)
        projeto_service.aceitar_inscricao(a1.usuario, inscricao_id=insc_a.id)

        ativ1 = atividade_service.criar_atividade(
            prof_resp.usuario,
            turma_id=turma.id,
            nome="Atividade 1",
            data_lancamento="2026-08-01",
            data_limite_entrega="2026-08-10",
            nota_maxima=10.0,
            questoes_dados=[{"titulo": "Q1", "tipo_resposta": "TEXTO"}],
        )
        ativ2 = atividade_service.criar_atividade(
            prof_resp.usuario,
            turma_id=turma.id,
            nome="Atividade 2",
            data_lancamento="2026-09-01",
            data_limite_entrega="2026-09-10",
            nota_maxima=10.0,
            questoes_dados=[{"titulo": "Q2", "tipo_resposta": "TEXTO"}],
        )

        q1 = ativ1.questoes.first()
        sub_a1 = atividade_service.submeter_atividade(
            a1.usuario, atividade_id=ativ1.id, respostas_por_questao={q1.id: {"texto": "Resp A1"}}
        )
        sub_b1 = atividade_service.submeter_atividade(
            a3.usuario, atividade_id=ativ1.id, respostas_por_questao={q1.id: {"texto": "Resp B1"}}
        )

        # Projeto A tira 8.0 na Atividade 1; Projeto B tira 5.0 na Atividade 1
        nota_service.avaliar_submissao(prof_resp.usuario, submissao_id=sub_a1.id, nota=8.0)
        nota_service.avaliar_submissao(prof_resp.usuario, submissao_id=sub_b1.id, nota=5.0)

        # Viajante sai do Projeto A e entra no Projeto B no meio do semestre
        projeto_service.desinscrever_do_projeto(a2.usuario, projeto_id=proj_a.id)
        insc_b = projeto_service.solicitar_inscricao(a2.usuario, projeto_id=proj_b.id)
        projeto_service.aceitar_inscricao(a3.usuario, inscricao_id=insc_b.id)

        # Mesmo que Prof. reavalie Projeto B na Atividade 1 para 6.0, Viajante preserva seu 8.0 do Projeto A!
        nota_service.avaliar_submissao(prof_resp.usuario, submissao_id=sub_b1.id, nota=6.0)
        notas_viaj_ativ1 = list(RegistroNota.objects.filter(aluno=a2, atividade=ativ1))
        assert len(notas_viaj_ativ1) == 1
        assert notas_viaj_ativ1[0].nota == 8.0
        assert notas_viaj_ativ1[0].projeto_id == proj_a.id

        # Agora na Atividade 2, Projeto B tira 10.0 -> Viajante recebe 10.0 pelo Projeto B
        q2 = ativ2.questoes.first()
        sub_b2 = atividade_service.submeter_atividade(
            a3.usuario, atividade_id=ativ2.id, respostas_por_questao={q2.id: {"texto": "Resp B2"}}
        )
        nota_service.avaliar_submissao(prof_resp.usuario, submissao_id=sub_b2.id, nota=10.0)

        # Banca do Projeto B recebe notas 9, 9, 9 -> média 9.0
        Banca.objects.create(
            projeto=proj_b,
            data_defesa="2026-12-10",
            orientador=prof_ori,
            convidado_1=prof_c1,
            convidado_2=prof_c2,
            nota_orientador=9.0,
            nota_convidado_1=9.0,
            nota_convidado_2=9.0,
        )

        # Pesos: Ativ1 = 2, Ativ2 = 3, Defesa = 5 -> para Viajante: (8*2 + 10*3 + 9*5) / 10 = 91 / 10 = 9.1
        quadro = nota_service.atualizar_pesos_e_calcular_medias(
            prof_resp.usuario,
            turma_id=turma.id,
            pesos_atividades={ativ1.id: 2.0, ativ2.id: 3.0},
            peso_defesa=5.0,
        )
        linha_viajante = next(item for item in quadro if item["aluno"].id == a2.id)
        assert linha_viajante["media_final"] == 9.1
