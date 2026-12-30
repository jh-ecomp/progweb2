# REQUIREMENTS.md — Sistema de Gestão de Projetos Extensionistas

## 1. Contexto e Visão Geral
Aplicação web monolítica modular para gestão acadêmica de **Projetos Extensionistas** (IFPI), cobrindo cadastro de alunos e professores, turmas, formação e liderança de projetos, atividades com questões e anexos, repositório de modelos de atividades, repositório histórico de notas e bancas de defesa.

- **Localização do código:** `projeto_final/`
- **Stack obrigatória:** Python `3.12.10`, Django, HTML, CSS, JavaScript (vanilla), SQLite e Docker.
- **Arquitetura:** Monolito modular com Arquitetura Limpa / em camadas (`domain`, `services`, `infrastructure`, `presentation`), mantendo entidades e regras de negócio desacopladas do framework Django.
- **Diretrizes aplicadas:** `ponytail` (modo `ultra` — escopo mínimo sem abstrações especulativas) e `frontend-design` (identidade visual intencional e acessível).

---

## 2. Requisitos Funcionais e Critérios de Aceite

### RF01 — Autenticação, Perfis e Segurança Mínima
- **RF01.1:** Login unificado na mesma página para Alunos e Professores.
- **RF01.2:** Cadastro de Aluno com `matricula`, `nome`, `curso`, `email` e senha.
- **RF01.3:** Cadastro de Professor com `siap`, `nome`, `email` e senha.
- **RF01.4:** Edição de dados pessoais na página pessoal do usuário autenticado.
- **RF01.5:** Senhas armazenadas com hash seguro (Django Auth), rotas protegidas por autenticação e autorização por perfil, e páginas de erro personalizadas (`403`, `404`, `500`).

**Critérios de Aceite:**
- Usuário não autenticado é redirecionado para `/login` ao tentar acessar rotas internas.
- Aluno não acessa ações exclusivas de Professor e vice-versa (retorna `403` personalizado).
- Cadastro rejeita `email`, `matricula` ou `siap` duplicados com mensagem clara.

---

### RF02 — Gestão de Turmas
- **RF02.1:** Professor cadastra turma com `codigo_disciplina`, `nome_disciplina`, `semestre`, `turno` e `professor_responsavel` (definido como o próprio criador).
- **RF02.2:** Aluno visualiza turmas disponíveis e pode estar matriculado em **no máximo 1 turma em andamento** por vez.
- **RF02.3:** Professor visualiza as turmas pelas quais é responsável.
- **RF02.4:** Professor responsável pode **encerrar uma turma**, liberando os alunos nela matriculados para se matricularem em novas turmas.

**Critérios de Aceite:**
- Toda turma criada possui exatamente 1 `professor_responsavel`.
- Aluno já matriculado em uma turma aberta não consegue se matricular em outra até que a turma atual seja encerrada pelo professor responsável.
- Turmas encerradas não aceitam novas matrículas, criação de projetos ou submissões.

---

### RF03 — Projetos, Inscrições e Sucessão de Liderança
- **RF03.1:** Aluno matriculado em uma turma pode criar um Projeto na turma (`nome`, `líder` = criador, `professor_orientador` opcional na criação).
- **RF03.2:** Aluno só pode solicitar inscrição ou ingressar em projetos pertencentes à **turma em que já está matriculado**; pode enviar várias solicitações nessa turma, mas **só pode estar inscrito em 1 projeto ativo por vez**.
- **RF03.3:** Ao ter uma inscrição aceita em um projeto, todas as suas demais solicitações pendentes **expiram automaticamente**.
- **RF03.4:** Aluno líder pode aceitar/recusar inscrições, desinscrever alunos e transferir a liderança para outro aluno inscrito no mesmo projeto.
- **RF03.5:** Aluno inscrito pode se desinscrever do projeto.
- **RF03.6:** Se o líder se desinscrever e houver outros membros, o **aluno mais antigo inscrito** no projeto assume a liderança automaticamente.
- **RF03.7:** Se o líder for o último inscrito e se desinscrever, o projeto fica **órfão** e vai para o **repositório de arquivados**; professores responsáveis por turmas podem delegar um novo aluno líder para reativar/assumir o projeto.

**Critérios de Aceite:**
- Invariante garantida: um aluno nunca possui vínculo ativo em mais de 1 projeto simultaneamente.
- Aceite de inscrição muda o status das demais solicitações pendentes desse aluno para `expirada`.
- Saída do líder sem outros membros move o projeto para estado `arquivado` (`órfão`); delegação por professor responsável restaura para `ativo` com o novo líder.

---

### RF04 — Orientação de Projetos
- **RF04.1:** Professor pode se inscrever como orientador em um projeto e visualizar projetos em que é orientador.
- **RF04.2:** **Restrição:** Professor responsável por uma turma **não pode** ser orientador de nenhum projeto daquela mesma turma.

**Critérios de Aceite:**
- Tentativa de vincular o `professor_responsavel` da turma como `professor_orientador` de um projeto da mesma turma é bloqueada com erro de validação claro.

---

### RF05 — Atividades, Questões, Repositório de Modelos e Submissões
- **RF05.1:** Professor responsável pela turma cadastra atividades com `nome`, `data_lancamento`, `data_limite_entrega`, `nota` (valor máximo) e arquivos de exemplo opcionais.
- **RF05.2:** Cada atividade possui múltiplas questões com `titulo` e tipo de resposta: `texto`, `anexo` ou `misto`.
  - Campo de texto: altura máxima de visualização de `20vh` e limite de `5000` caracteres.
  - Campo de anexo: aceita imagens (`png`, `jpg`, etc.) e documentos (`pdf`, `docx`). Imagens (`<img>`) e PDFs (`<iframe>`/`<embed>`) possuem pré-visualização nativa no navegador; arquivos `.docx` exibem cartão com metadados e download direto.
- **RF05.3:** Ao ser cadastrada, a atividade também é disponibilizada como modelo no **repositório de modelos de atividades**, podendo ser reaproveitada (clonada) por outros professores em suas turmas.
- **RF05.4:** Qualquer aluno inscrito no projeto pode submeter a resposta da atividade; basta **1 submissão do projeto** para contar a atividade como entregue pelo projeto.
- **RF05.5:** Professor responsável visualiza todas as submissões dos projetos da turma.

**Critérios de Aceite:**
- Questão `texto` rejeita mais de `5000` caracteres no backend e no frontend.
- Questão `anexo` valida extensões permitidas e exibe pré-visualização nativa para imagens/PDF ou cartão com metadados e download direto para `.docx`.
- Reaproveitar um modelo cria uma nova atividade independente na turma destino sem alterar o modelo original.

---

### RF06 — Avaliação, Repositório de Notas e Média Final
- **RF06.1:** Professor responsável atribui nota à submissão do projeto em uma atividade.
- **RF06.2:** A nota é replicada para todos os alunos atualmente inscritos naquele projeto e persistida no **repositório de notas** com `(atividade, projeto, aluno, nota)`.
- **RF06.3:** Caso um aluno troque de projeto durante o semestre, suas notas já registradas no repositório são preservadas; o aluno mantém apenas as notas registradas no momento em que estava inscrito em cada avaliação (não herda notas passadas de outro projeto em que entre posteriormente).
- **RF06.4:** No encerramento do semestre, a **defesa/banca conta como uma atividade** com peso associado, e o professor responsável define pesos para cada atividade (incluindo a banca) para calcular a média ponderada final.

**Critérios de Aceite:**
- Troca de projeto de um aluno não apaga nem sobrescreve registros anteriores no repositório de notas.
- Cálculo da média ponderada valida pesos positivos e soma coerente, produzindo resultado determinístico.

---

### RF07 — Banca de Defesa e Notificações
- **RF07.1:** Professor responsável agenda a banca de um projeto informando `projeto`, `data_defesa`, `professor_orientador` (obrigatório na banca), `professor_convidado_1` e `professor_convidado_2`.
- **RF07.2:** Os dois professores convidados recebem o termo de aceite em seu próprio perfil (podendo aceitar ou recusar).
- **RF07.3:** O projeto possui envio dedicado de `texto_projeto` (arquivo PDF/DOCX); ao ser enviado ou atualizado pelo líder, os professores da banca recebem notificação e podem ler/baixar o texto.
- **RF07.4:** Na data da defesa (ou a partir dela), cada professor da banca lança sua nota (`nota_professor_orientador`, `nota_professor_convidado_1`, `nota_professor_convidado_2`), consolidando `nota_final_banca` como a média aritmética das 3 notas.

**Critérios de Aceite:**
- Banca exige orientador + 2 convidados distintos.
- Apenas membros da banca (com aceite quando aplicável) lançam suas respectivas notas.
- Notificações aparecem no bloco direito da interface do usuário.

---

## 3. Requisitos Não-Funcionais e Identidade Visual

### RNF01 — Arquitetura e Manutenibilidade
- Separação explícita entre:
  - `domain/`: entidades, regras de negócio puras, exceções de domínio e validadores (sem importar `django`).
  - `services/`: casos de uso orquestrando repositórios e regras de domínio.
  - `infrastructure/`: modelos Django ORM, repositórios concretos, storage de arquivos e containerização Docker.
  - `presentation/`: views, forms, templates e URLs Django.
- Cobertura de testes automatizados com `pytest` para domínio, serviços e fluxos críticos.

### RNF02 — Interface e Identidade Visual (`frontend-design`)
- **Estrutura de tela (estilo Feed do LinkedIn):**
  - Barra superior fixa/limpa com ícones e poucas ações essenciais.
  - Coluna esquerda: perfil e acesso rápido às funcionalidades.
  - Feed centralizado: turmas, projetos e atividades.
  - Coluna direita: notificações (convites de banca, disponibilidade de texto de projeto, status de inscrições).
- **Paleta 60-30-10 (Tema Dark):**
  - **60% Principal (fundo/base):** Azul Marinho Profundo `#172D4D` (e variações sutis de superfície).
  - **30% Secundária (texto/contraste):** Marfim Suave `#F4F1EA`.
  - **10% Impacto (CTA principal, selos, destaques):** Ouro Antigo `#B58A45`.
  - **Acessibilidade (WCAG):** texto sobre `#B58A45` deve usar azul-escuro (`#172D4D` ou `#0E1C33`), nunca branco.
- Responsivo para mobile, foco de teclado visível e suporte a `prefers-reduced-motion`.
