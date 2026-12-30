import pytest

from domain.entities import StatusInscricao, StatusProjeto
from domain.exceptions import ValidationError
from services import auth_service, projeto_service, turma_service


@pytest.mark.django_db
class TestProjetoService:
    def _setup_cenario(self):
        prof_resp = auth_service.cadastrar_professor(
            siap="9001", nome="Prof. Resp", email="resp@ifpi.edu.br", senha="senha123"
        )
        prof_orient = auth_service.cadastrar_professor(
            siap="9002", nome="Prof. Orient", email="orient@ifpi.edu.br", senha="senha123"
        )
        turma = turma_service.criar_turma(
            prof_resp.usuario,
            codigo_disciplina="EXT1",
            nome_disciplina="Extensão I",
            semestre="2026.2",
            turno="NOTURNO",
        )
        alunos = []
        for i in range(1, 5):
            a = auth_service.cadastrar_aluno(
                matricula=f"202690{i}",
                nome=f"Aluno {i}",
                curso="Análise e Desenvolvimento de Sistemas (ADS)",
                email=f"aluno{i}@ifpi.edu.br",
                senha="senha123",
            )
            turma_service.matricular_aluno(a.usuario, turma_id=turma.id)
            alunos.append(a)
        return prof_resp, prof_orient, turma, alunos

    def test_expiracao_automatica_ao_aceitar_inscricao_e_limite_1_projeto(self):
        _, _, turma, (a1, a2, a3, _) = self._setup_cenario()
        p1 = projeto_service.criar_projeto(a1.usuario, turma_id=turma.id, nome="Projeto Alfa")
        p2 = projeto_service.criar_projeto(a2.usuario, turma_id=turma.id, nome="Projeto Beta")

        # a3 solicita inscrição nos dois projetos
        insc_p1 = projeto_service.solicitar_inscricao(a3.usuario, projeto_id=p1.id)
        insc_p2 = projeto_service.solicitar_inscricao(a3.usuario, projeto_id=p2.id)

        # a1 aceita a3 no Projeto Alfa -> solicitação para Beta expira automaticamente
        projeto_service.aceitar_inscricao(a1.usuario, inscricao_id=insc_p1.id)
        insc_p2.refresh_from_db()
        assert insc_p2.status == StatusInscricao.EXPIRADA.value

        # a3 não pode criar nem entrar em outro projeto enquanto ativo
        with pytest.raises(ValidationError, match="já está inscrito"):
            projeto_service.solicitar_inscricao(a3.usuario, projeto_id=p2.id)

    def test_sucessao_por_antiguidade_arquivamento_orfao_e_delegacao(self):
        prof_resp, _, turma, (a1, a2, a3, a4) = self._setup_cenario()
        proj = projeto_service.criar_projeto(a1.usuario, turma_id=turma.id, nome="Projeto Gama")

        i2 = projeto_service.solicitar_inscricao(a2.usuario, projeto_id=proj.id)
        projeto_service.aceitar_inscricao(a1.usuario, inscricao_id=i2.id)

        i3 = projeto_service.solicitar_inscricao(a3.usuario, projeto_id=proj.id)
        projeto_service.aceitar_inscricao(a1.usuario, inscricao_id=i3.id)

        # Líder a1 sai -> a2 (mais antigo) assume liderança
        proj = projeto_service.desinscrever_do_projeto(a1.usuario, projeto_id=proj.id)
        assert proj.status == StatusProjeto.ATIVO.value
        assert proj.lider_id == a2.id

        # a2 transfere liderança para a3
        proj = projeto_service.transferir_lideranca(
            a2.usuario, projeto_id=proj.id, novo_lider_aluno_id=a3.id
        )
        assert proj.lider_id == a3.id

        # a3 remove a2 e depois se desinscreve (último membro) -> projeto fica órfão/arquivado
        projeto_service.remover_membro(a3.usuario, projeto_id=proj.id, aluno_alvo_id=a2.id)
        proj = projeto_service.desinscrever_do_projeto(a3.usuario, projeto_id=proj.id)
        assert proj.status == StatusProjeto.ARQUIVADO.value
        assert proj.lider_id is None

        # Professor responsável delega a4 como novo líder -> projeto volta a ATIVO
        proj = projeto_service.delegar_lider_projeto_arquivado(
            prof_resp.usuario, projeto_id=proj.id, novo_lider_aluno_id=a4.id
        )
        assert proj.status == StatusProjeto.ATIVO.value
        assert proj.lider_id == a4.id

    def test_restricao_professor_responsavel_nao_pode_orientar_na_mesma_turma(self):
        prof_resp, prof_orient, turma, (a1, *_) = self._setup_cenario()
        proj = projeto_service.criar_projeto(a1.usuario, turma_id=turma.id, nome="Projeto Delta")

        with pytest.raises(ValidationError, match="não pode ser orientador"):
            projeto_service.inscrever_orientador(prof_resp.usuario, projeto_id=proj.id)

        proj = projeto_service.inscrever_orientador(prof_orient.usuario, projeto_id=proj.id)
        assert proj.orientador_id == prof_orient.id

    def test_aluno_so_ingressa_em_projeto_da_sua_turma_e_libera_apos_encerramento(self):
        prof_resp, _, t1, (a1, *_) = self._setup_cenario()
        t2 = turma_service.criar_turma(
            prof_resp.usuario,
            codigo_disciplina="EXT2",
            nome_disciplina="Extensão II",
            semestre="2027.1",
            turno="MATUTINO",
        )
        aluno_fora = auth_service.cadastrar_aluno(
            matricula="2026999",
            nome="Aluno Outra Turma",
            curso="Licenciatura em Química",
            email="fora@ifpi.edu.br",
            senha="senha123",
        )
        turma_service.matricular_aluno(aluno_fora.usuario, turma_id=t2.id)

        proj_t1 = projeto_service.criar_projeto(a1.usuario, turma_id=t1.id, nome="Projeto T1")

        # Aluno matriculado em t2 não pode solicitar inscrição em projeto de t1
        with pytest.raises(ValidationError, match="matriculado na turma"):
            projeto_service.solicitar_inscricao(aluno_fora.usuario, projeto_id=proj_t1.id)

        # Quando t1 é encerrada, a1 pode se matricular em t2 e criar/entrar em novo projeto
        turma_service.encerrar_turma(prof_resp.usuario, turma_id=t1.id)
        turma_service.matricular_aluno(a1.usuario, turma_id=t2.id)
        proj_t2 = projeto_service.criar_projeto(a1.usuario, turma_id=t2.id, nome="Projeto T2")
        assert proj_t2.turma_id == t2.id
