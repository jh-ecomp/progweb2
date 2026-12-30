import pytest

from domain.exceptions import PermissionDeniedError, ValidationError
from services import auth_service


@pytest.mark.django_db
class TestAuthService:
    def test_cadastro_e_autenticacao_aluno_com_hash_de_senha(self, rf):
        aluno = auth_service.cadastrar_aluno(
            matricula="2026001",
            nome="Ana Costa",
            curso="Análise e Desenvolvimento de Sistemas (ADS)",
            email="ANA@ifpi.edu.br",
            senha="senha_segura_123",
        )
        assert aluno.usuario.email == "ana@ifpi.edu.br"
        assert aluno.usuario.eh_aluno is True
        assert aluno.usuario.password != "senha_segura_123"
        assert aluno.usuario.check_password("senha_segura_123") is True

        req = rf.post("/login/")
        autenticado = auth_service.autenticar_usuario(req, email="ana@ifpi.edu.br", senha="senha_segura_123")
        assert autenticado.id == aluno.usuario_id

    def test_cadastro_professor_e_bloqueio_duplicidade(self):
        prof = auth_service.cadastrar_professor(
            siap="112233",
            nome="Prof. Carlos",
            email="carlos@ifpi.edu.br",
            senha="senha123",
        )
        assert prof.usuario.eh_professor is True

        with pytest.raises(ValidationError, match="curso válido"):
            auth_service.cadastrar_aluno(
                matricula="2026999",
                nome="Curso Inválido",
                curso="Curso Inexistente",
                email="invalido@ifpi.edu.br",
                senha="senha123",
            )

        with pytest.raises(ValidationError, match="e-mail já está cadastrado"):
            auth_service.cadastrar_aluno(
                matricula="2026002",
                nome="Outro",
                curso="Engenharia Civil",
                email="carlos@ifpi.edu.br",
                senha="senha123",
            )

        with pytest.raises(ValidationError, match="SIAPE já está cadastrado"):
            auth_service.cadastrar_professor(
                siap="112233",
                nome="Prof. Duplicado",
                email="outro@ifpi.edu.br",
                senha="senha123",
            )

    def test_atualizar_perfil_aluno_e_restricao_de_papel(self):
        aluno = auth_service.cadastrar_aluno(
            matricula="2026010",
            nome="João",
            curso="Análise e Desenvolvimento de Sistemas (ADS)",
            email="joao@ifpi.edu.br",
            senha="senha123",
        )
        atualizado = auth_service.atualizar_perfil_aluno(
            aluno.usuario,
            nome="João Silva",
            email="joao.silva@ifpi.edu.br",
            matricula="2026010",
            curso="Processos Gerenciais (PG)",
        )
        assert atualizado.usuario.nome == "João Silva"
        assert atualizado.curso == "Processos Gerenciais (PG)"

        with pytest.raises(PermissionDeniedError):
            auth_service.atualizar_perfil_professor(
                aluno.usuario,
                nome="X",
                email="joao.silva@ifpi.edu.br",
                siap="999",
            )
