# Sistema de Gestão de Projetos Extensionistas

Aplicação web monolítica modular desenvolvida em **Python 3.12.10** e **Django** para gerenciar projetos de extensão acadêmica do IFPI. O sistema organiza o fluxo completo entre alunos e professores: oferta de turmas, formação e liderança de equipes, atividades avaliativas com banco de modelos reutilizáveis, repositório histórico de notas e bancas de defesa.

## O que o projeto faz

- **Acesso unificado e perfis:** cadastro e login na mesma página para **Alunos** (`matrícula`, `nome`, `curso`, `e-mail`) e **Professores** (`SIAPE`, `nome`, `e-mail`), com hash de senha (`PBKDF2`), proteção de rotas por papel e páginas personalizadas para erros `403`, `404` e `500`.
- **Turmas:** professores cadastram turmas como responsáveis; alunos consultam as disciplinas ofertadas e realizam matrícula.
- **Projetos e sucessão de liderança:**
  - Alunos matriculados criam projetos (assumindo a liderança) ou enviam solicitações de inscrição.
  - Cada aluno só pode integrar **1 projeto ativo por vez**; ao ser aceito em um projeto, suas solicitações pendentes nos demais expiram automaticamente.
  - Se o líder sair e houver outros integrantes, o **membro mais antigo** assume a liderança. Se o último integrante sair, o projeto vai para o **repositório de arquivados (órfãos)**, onde professores responsáveis por turmas podem delegar um novo aluno líder.
  - Professores podem assumir a orientação de projetos, respeitando a trava de que o professor responsável pela turma não pode orientar projetos daquela mesma turma.
- **Atividades e repositório de modelos:**
  - Professores responsáveis criam atividades com múltiplas questões (`texto` até 5000 caracteres com área limitada a `20vh`, `anexo` ou `misto`) e materiais de exemplo.
  - Imagens e arquivos PDF contam com pré-visualização no navegador; documentos `.docx` exibem metadados e link de download direto.
  - Toda atividade criada entra no **repositório de modelos**, permitindo que outros professores a reaproveitem em suas turmas.
  - Basta que **1 integrante** do projeto envie a resposta para registrar a entrega da equipe.
- **Repositório de notas e fechamento ponderado:**
  - A nota atribuída ao projeto é replicada para todos os membros ativos no momento da avaliação em `(atividade, projeto, aluno, nota)`, preservando notas conquistadas caso o aluno mude de equipe durante o semestre.
  - No fechamento da turma, o professor define os pesos de cada atividade e o peso da banca de defesa para calcular a média ponderada final.
- **Banca de defesa e notificações:**
  - Agendamento de banca com o professor orientador e 2 professores convidados, que recebem o **termo de aceite** no próprio perfil e na área de bancas.
  - Envio do texto final do projeto pelo aluno líder com disparo automático de notificações aos avaliadores.
  - Lançamento individual das 3 notas a partir da data da defesa, consolidando a média aritmética em `nota_final_banca`.

## Arquitetura

O código segue arquitetura limpa em camadas dentro de `projeto_final/`:

- `domain/`: entidades, enums, exceções e regras de negócio puras (sem dependência do Django).
- `services/`: casos de uso e orquestração transacional.
- `infrastructure/`: modelos Django ORM, banco SQLite (modo WAL) e armazenamento de arquivos enviados (`media/`).
- `presentation/`: views, rotas, templates HTML, CSS (tema escuro 60-30-10: `#172D4D`, `#F4F1EA` e `#B58A45` com texto `#0F1F38` para contraste WCAG) e JavaScript vanilla.
- `tests/`: suíte automatizada com `pytest` e `pytest-django`.

## Dependências

- **Com Docker:** Docker e Docker Compose.
- **Execução local (sem Docker):**
  - Python `3.12+` (container homologado em `Python 3.12.10`)
  - `Django>=5.1,<7.0`
  - `gunicorn>=22.0,<24.0`
  - `pytest>=8.0,<10.0` e `pytest-django>=4.8,<5.0`

## Como instalar e executar

### Opção 1 — Via Docker (recomendado)

Na pasta `projeto_final/`:

```bash
cd projeto_final
docker compose up --build -d
```

A aplicação ficará disponível em `http://localhost:8000`. O código local é montado em hot-reload (`.:/app` com `--reload`), então alterações em arquivos `.py`, `.html`, `.css` e `.js` refletem automaticamente sem precisar refazer o build (o `--build` só é necessário se alterar `requirements.txt` ou `Dockerfile`). Os dados do SQLite e os anexos enviados persistem nos volumes `sqlite_data` e `media_data`.

Para encerrar:

```bash
docker compose down
```

### Opção 2 — Execução local com ambiente virtual

```powershell
# A partir da raiz do repositório (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r projeto_final\requirements.txt

cd projeto_final
python manage.py migrate
python manage.py runserver
```

Acesse `http://127.0.0.1:8000` no navegador.

## Como usar (fluxo sugerido)

1. **Criar contas:** na tela `/login/`, clique em **Criar conta de Professor** para cadastrar o docente responsável pela disciplina ( e outros docentes para orientação/banca) e em **Criar conta de Aluno** para cadastrar os estudantes.
2. **Abrir turma:** autenticado como professor, acesse **Turmas → Cadastrar nova turma**.
3. **Matrícula e criação de projeto:** autenticado como aluno, acesse **Turmas → Matricular-se na turma**, abra a turma e clique em **Criar projeto nesta turma**. Outros alunos podem abrir o projeto e clicar em **Solicitar inscrição**, cabendo ao líder aceitar no painel do projeto.
4. **Orientação:** autenticado como outro professor (não responsável pela mesma turma), abra o projeto e clique em **Inscrever-se como Orientador**.
5. **Atividades e modelos:** como professor responsável, abra a turma e clique em **Nova atividade** (ou **Reaproveitar modelo**). Após um integrante do projeto responder a atividade, atribua a nota na própria página da atividade.
6. **Texto, banca e fechamento:** o líder envia o texto final na página do projeto; o professor responsável agenda a banca; os convidados aceitam o termo em **Perfil** ou **Bancas** e lançam suas notas na data da defesa. Por fim, o professor responsável acessa **Calcular média final** na página da turma para definir os pesos e consolidar as médias.

## Como rodar os testes

Dentro da pasta `projeto_final/` (com o ambiente virtual ativo):

```powershell
pytest
```
