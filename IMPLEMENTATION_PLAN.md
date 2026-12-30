# IMPLEMENTATION_PLAN.md — Plano de Implementação

Plano passo a passo para construir o sistema em `projeto_final/`, seguindo [REQUIREMENTS.md](file:///c:/Users/jaohe/OneDrive/Documentos/IFPI/progweb2/REQUIREMENTS.md), [DESIGN.md](file:///c:/Users/jaohe/OneDrive/Documentos/IFPI/progweb2/DESIGN.md), `ponytail` (`ultra`) e `AGENTS.md`.

Cada funcionalidade segue obrigatoriamente o ciclo:
1. **Parte 1 — Backend + Testes (`pytest`)**: implementar `domain/` → `infrastructure/` → `services/`, executar `pytest` e corrigir até 100% de aprovação.
2. **Parte 2 — Frontend + Testes (`pytest`)**: implementar `presentation/` (forms, views, URLs, templates HTML, CSS 60-30-10 e JS vanilla mínimo), executar testes de views/integração com `pytest` e corrigir até 100% de aprovação.

---

## Fase 0 — Bootstrap do Projeto e Ambiente (`projeto_final/`)
1. Criar estrutura base em `projeto_final/`:
   - `requirements.txt` (`django`, `pytest`, `pytest-django`, `gunicorn`, `whitenoise`, `pillow` apenas se necessário para validação de imagem — verificar se stdlib/extensão basta primeiro).
   - `config/settings.py` (Python 3.12.10, SQLite com WAL, `MEDIA_ROOT`, `AUTH_USER_MODEL` ou perfil vinculado, templates e static).
   - `config/urls.py`, `config/wsgi.py`, `manage.py`, `pytest.ini`.
   - `Dockerfile` e `docker-compose.yml` com volumes para `db.sqlite3` e `media/`.
2. **Validação:** `python manage.py check` e `pytest` executam sem erros.

---

## Fase 1 — Autenticação, Perfis e Layout Base (`RF01`, `RNF02`)
### Parte 1 — Backend + Testes
1. `domain/entities.py` e `domain/exceptions.py`: entidades e erros de usuário/perfil (`Aluno`, `Professor`, `Notificacao`).
2. `infrastructure/models.py` e `repositories.py`: modelos `Usuario`, `Aluno` (`matricula`, `curso`), `Professor` (`siap`), `Notificacao`.
3. `services/auth_service.py`: cadastro com validação de unicidade (`email`, `matricula`, `siap`), hash de senha Django e atualização de perfil.
4. `tests/test_auth_service.py`: testar cadastro válido, duplicidade e edição de dados; rodar `pytest` até passar.

### Parte 2 — Frontend + Testes
1. `presentation/static/css/app.css`: tokens 60-30-10 (`#172D4D`, `#F4F1EA`, `#B58A45`, `#0F1F38`), grid 3 colunas estilo LinkedIn e responsividade.
2. `presentation/templates/base.html` e páginas `403.html`, `404.html`, `500.html`.
3. `presentation/views/auth_views.py` e templates de `/login` (unificado), `/cadastro/aluno`, `/cadastro/professor`, `/perfil`.
4. `tests/test_auth_views.py`: testar redirecionamento anônimo, login, logout e proteção `403` por papel; rodar `pytest` até passar.

---

## Fase 2 — Turmas e Matrículas (`RF02`)
### Parte 1 — Backend + Testes
1. `infrastructure/models.py`: `Turma` (`codigo_disciplina`, `nome_disciplina`, `semestre`, `turno`, `professor_responsavel`) e `MatriculaTurma`.
2. `services/turma_service.py`: criar turma (apenas professor), listar turmas do responsável, matricular aluno (idempotente/sem duplicidade).
3. `tests/test_turma_service.py`: testar criação por professor, bloqueio por aluno e matrícula única; rodar `pytest` até passar.

### Parte 2 — Frontend + Testes
1. `presentation/views/turma_views.py` + templates no feed central e atalho esquerdo.
2. `tests/test_turma_views.py`: testar fluxo HTTP completo de criar turma e matricular aluno; rodar `pytest` até passar.

---

## Fase 3 — Projetos, Inscrições, Orientação e Sucessão (`RF03`, `RF04`)
### Parte 1 — Backend + Testes
1. `domain/rules.py`: funções puras para:
   - Validar que aluno só participa de 1 projeto ativo por vez.
   - Expirar outras solicitações `Pendente` ao aceitar uma inscrição.
   - Sucessão de liderança (transferência manual, saída do líder -> membro mais antigo assume, saída do último membro -> `Arquivado`).
   - Delegação de novo líder em projeto arquivado por professor responsável.
   - Bloqueio de `professor_responsavel` da turma como `orientador` de projeto da mesma turma.
2. `infrastructure/models.py`: `Projeto` (`orientador` opcional na criação, `status`, `texto_projeto`) e `InscricaoProjeto`.
3. `services/projeto_service.py`: orquestrar todos os casos de uso em transações atômicas (`transaction.atomic`).
4. `tests/test_projeto_rules.py` e `tests/test_projeto_service.py`: cobrir cada regra e caso de borda; rodar `pytest` até passar.

### Parte 2 — Frontend + Testes
1. `presentation/views/projeto_views.py` + templates (criar projeto, feed de projetos, gerenciar membros/solicitações, arquivados e delegação, vincular orientador).
2. `tests/test_projeto_views.py`: testar ações de líder, aluno e professor via HTTP; rodar `pytest` até passar.

---

## Fase 4 — Atividades, Questões, Modelos e Submissões (`RF05`)
### Parte 1 — Backend + Testes
1. `domain/rules.py`: validar limite de `5000` caracteres em texto e extensões permitidas em anexos (`png`, `jpg`, `jpeg`, `webp`, `pdf`, `docx`).
2. `infrastructure/models.py`: `Atividade` (`eh_modelo`), `Questao` (`texto`, `anexo`, `misto`), `ArquivoExemplo`, `Submissao`, `RespostaQuestao`.
3. `services/atividade_service.py`: criar atividade (marcando como modelo reutilizável), clonar modelo para outra turma, submeter resposta (basta 1 membro do projeto).
4. `tests/test_atividade_service.py`: testar criação, clonagem de modelo, limites de texto/anexo e submissão única por projeto; rodar `pytest` até passar.

### Parte 2 — Frontend + Testes
1. `presentation/static/js/app.js`: apenas JS vanilla para adicionar questões no formulário, contador `<= 5000` chars em `<textarea>` (`max-height: 20vh`) e pré-visualização inline de imagem/PDF (com cartão + download para `.docx`).
2. `presentation/views/atividade_views.py` + templates (criar atividade, repositório de modelos, responder atividade, visualizar submissões).
3. `tests/test_atividade_views.py`: testar upload multipart, rejeição de texto > 5000 chars e reaproveitamento de modelo; rodar `pytest` até passar.

---

## Fase 5 — Avaliação, Repositório de Notas e Média Final (`RF06`)
### Parte 1 — Backend + Testes
1. `infrastructure/models.py`: `RegistroNota` `(atividade, projeto, aluno, nota)` e `PesoAtividade`.
2. `domain/rules.py`: cálculo determinístico da média ponderada final (atividades + defesa).
3. `services/nota_service.py`: lançar nota da submissão replicando para todos os membros atuais no `RegistroNota` (preservando notas anteriores em caso de troca de projeto) e calcular média final da turma.
4. `tests/test_nota_service.py`: testar replicação de notas, troca de projeto sem perda/herança indevida e média ponderada; rodar `pytest` até passar.

### Parte 2 — Frontend + Testes
1. `presentation/views/nota_views.py` + templates (lançar nota na submissão, boletim do aluno, tela de fechamento com pesos).
2. `tests/test_nota_views.py`: validar lançamento e exibição das médias; rodar `pytest` até passar.

---

## Fase 6 — Banca de Defesa e Notificações (`RF07`)
### Parte 1 — Backend + Testes
1. `infrastructure/models.py`: `Banca` (`projeto`, `data_defesa`, `orientador`, `convidado_1`, `convidado_2`, `aceite_1`, `aceite_2`, notas individuais).
2. `services/banca_service.py`: agendar banca (validando 3 professores distintos com orientador obrigatório), responder termo de aceite, enviar `texto_projeto` gerando notificações, lançar notas e calcular `nota_final_banca` (média aritmética das 3 notas).
3. `tests/test_banca_service.py`: cobrir regras de composição, aceite, notificação e cálculo da média da banca; rodar `pytest` até passar.

### Parte 2 — Frontend + Testes
1. `presentation/views/banca_views.py` + painel de notificações na coluna direita do layout + tela de leitura/download do `texto_projeto` + lançamento de notas da banca.
2. `tests/test_banca_views.py`: testar fluxo completo da banca via HTTP; rodar `pytest` até passar.

---

## Fase 7 — Validação Final e Empacotamento Docker
1. Executar `pytest` completo em `projeto_final/` e confirmar 100% de aprovação.
2. Construir e subir container via `docker compose build` e `docker compose up -d`, verificando acesso às páginas principais, migrações e persistência em SQLite/media.
