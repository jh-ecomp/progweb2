import pytest


@pytest.fixture(autouse=True)
def _fast_password_hasher_in_tests(settings, request):
    if "test_cadastro_e_autenticacao_aluno_com_hash_de_senha" in request.node.name:
        return
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
