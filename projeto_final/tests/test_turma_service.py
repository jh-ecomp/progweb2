import pytest

from domain.exceptions import PermissionDeniedError, ValidationError
from services import auth_service, turma_service


@pytest.mark.django_db
class TestTurmaService:
    def test_professor_cria_turma_e_aluno_se_matricula_uma_unica_vez(self):
        prof = auth_service.cadastrar_professor(
            siap="7001",
            nome="Profa. Helena",
            email="helena@ifpi.edu.br",
            senha="senha123",
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026201",
            nome="Lucas",
            curso="Análise e Desenvolvimento de Sistemas (ADS)",
            email="lucas@ifpi.edu.br",
            senha="senha123",
        )

        with pytest.raises(PermissionDeniedError):
            turma_service.criar_turma(
                aluno.usuario,
                codigo_disciplina="EXT01",
                nome_disciplina="Projeto Extensionista I",
                semestre="2026.2",
                turno="NOTURNO",
            )

        turma = turma_service.criar_turma(
            prof.usuario,
            codigo_disciplina="EXT01",
            nome_disciplina="Projeto Extensionista I",
            semestre="2026.2",
            turno="NOTURNO",
        )
        assert turma.professor_responsavel_id == prof.id

        matricula = turma_service.matricular_aluno(aluno.usuario, turma_id=turma.id)
        assert matricula.turma_id == turma.id

        with pytest.raises(ValidationError, match="já está matriculado"):
            turma_service.matricular_aluno(aluno.usuario, turma_id=turma.id)

    def test_aluno_bloqueado_em_segunda_turma_ate_professor_encerrar_a_primeira(self):
        prof = auth_service.cadastrar_professor(
            siap="7002",
            nome="Prof. Ricardo",
            email="ricardo@ifpi.edu.br",
            senha="senha123",
        )
        aluno = auth_service.cadastrar_aluno(
            matricula="2026202",
            nome="Mariana",
            curso="Engenharia Civil",
            email="mariana@ifpi.edu.br",
            senha="senha123",
        )
        t1 = turma_service.criar_turma(
            prof.usuario,
            codigo_disciplina="EXT01",
            nome_disciplina="Extensão I",
            semestre="2026.1",
            turno="MATUTINO",
        )
        t2 = turma_service.criar_turma(
            prof.usuario,
            codigo_disciplina="EXT02",
            nome_disciplina="Extensão II",
            semestre="2026.2",
            turno="VESPERTINO",
        )

        turma_service.matricular_aluno(aluno.usuario, turma_id=t1.id)

        # Não pode se matricular em mais de uma turma em andamento
        with pytest.raises(ValidationError, match="turma em andamento"):
            turma_service.matricular_aluno(aluno.usuario, turma_id=t2.id)

        # Professor encerra a turma 1 -> aluno fica livre para se matricular na turma 2
        turma_encerrada = turma_service.encerrar_turma(prof.usuario, turma_id=t1.id)
        assert turma_encerrada.encerrada is True

        # Não permite matrícula na turma encerrada
        outro_aluno = auth_service.cadastrar_aluno(
            matricula="2026203",
            nome="Pedro",
            curso="Licenciatura em Física",
            email="pedro@ifpi.edu.br",
            senha="senha123",
        )
        with pytest.raises(ValidationError, match="encerrada"):
            turma_service.matricular_aluno(outro_aluno.usuario, turma_id=t1.id)

        # Mariana agora consegue se matricular na turma 2 normalmente
        mat2 = turma_service.matricular_aluno(aluno.usuario, turma_id=t2.id)
        assert mat2.turma_id == t2.id
