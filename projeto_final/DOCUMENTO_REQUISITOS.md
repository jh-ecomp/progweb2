# Documento de Requisitos: Sistema de Gestão de Projetos Extensionistas

Este documento consolida os casos de uso, os requisitos, as regras de negócio e a priorização do Sistema de Gestão de Projetos Extensionistas do IFPI.

## 1. Contexto e escopo

A aplicação apoia o acompanhamento acadêmico de disciplinas de extensão. Professores abrem turmas, publicam atividades, avaliam entregas e organizam bancas de defesa. Alunos se matriculam, formam equipes, enviam atividades e acompanham suas notas.

O projeto roda como um monolito modular em Python 3.12.10, Django, SQLite (modo WAL), HTML, CSS e JavaScript puro, empacotado em um container Docker com recarregamento automático (`hot-reload`) para desenvolvimento. O código se divide em quatro camadas: `domain` (regras e validações), `services` (casos de uso e transações), `infrastructure` (modelos ORM, admin e armazenamento de mídia) e `presentation` (views, templates, rotas, CSS e JS).

## 2. Atores

- **Aluno:** realiza cadastro com matrícula, curso, nome e e-mail; matricula-se em uma turma por vez; cria ou integra um projeto ativo; envia respostas às atividades e consulta suas notas.
- **Professor:** realiza cadastro com SIAPE, nome e e-mail; cria turmas (atuando como responsável nelas) e pode orientar projetos de outras turmas.
- **Professor responsável pela turma:** gerencia atividades, avalia submissões, fecha a média ponderada, agenda bancas, delega novo líder para projetos arquivados e encerra a turma.
- **Professor orientador:** acompanha o projeto orientado, recebe o texto final e compõe a banca examinadora.
- **Professor convidado da banca:** recebe o convite no perfil e na área de bancas, aceita ou recusa o termo de participação, lê o texto do projeto e lança sua nota no dia da defesa.
- **Administrador:** acessa exclusivamente o painel `/admin/` do Django para manutenção direta dos registros.

## 3. Casos de uso

| Código | Caso de uso | Ator principal | Resumo do fluxo |
| :--- | :--- | :--- | :--- |
| UC01 | Cadastrar conta | Aluno, Professor | O usuário informa dados pessoais, credenciais e, no caso do aluno, escolhe um dos cinco cursos oficiais. |
| UC02 | Fazer login e ir para a página inicial | Aluno, Professor | A tela `/login/` autentica os dois perfis. Professor vai para `/turmas/`. Aluno com projeto ativo vai para a página do projeto; com turma ativa e sem projeto vai para a página da turma; sem turma vai para `/turmas/`. |
| UC03 | Acessar painel administrativo | Administrador | Login exclusivo em `/admin/login/`. Contas de superusuário recebem "Usuário não cadastrado." se tentarem entrar em `/login/`. |
| UC04 | Editar dados pessoais | Aluno, Professor | Usuário autenticado atualiza nome, e-mail, matrícula/curso ou SIAPE na tela `/perfil/`. |
| UC05 | Cadastrar turma | Professor | Professor cria turma informando código, nome da disciplina, semestre e turno, assumindo como responsável. |
| UC06 | Encerrar turma | Professor responsável | Encerra a turma, expira solicitações pendentes nela, notifica os matriculados e libera os alunos para nova matrícula. |
| UC07 | Matricular-se em turma | Aluno | Aluno escolhe uma turma aberta caso não possua matrícula ativa em outra turma. |
| UC08 | Criar projeto na turma | Aluno matriculado | Aluno sem projeto ativo cria um projeto na turma, tornando-se líder. O orientador pode ficar em aberto na criação. |
| UC09 | Solicitar inscrição em projeto | Aluno matriculado | Aluno sem projeto ativo envia solicitações para projetos da própria turma. |
| UC10 | Gerenciar equipe e liderança | Aluno líder | Líder aceita ou recusa inscrições, remove membros ou transfere a liderança para outro integrante. |
| UC11 | Desinscrever-se de projeto | Aluno membro | Aluno deixa o projeto. Se for o líder e restarem membros, o mais antigo assume; se for o último, o projeto vai para arquivados. |
| UC12 | Delegar líder em projeto arquivado | Professor responsável | Professor responsável por turma escolhe um aluno matriculado na turma do projeto órfão e sem projeto ativo para reativá-lo. |
| UC13 | Assumir orientação de projeto | Professor | Professor que não seja o responsável daquela turma se vincula como orientador de um projeto em aberto. |
| UC14 | Cadastrar atividade e instruções | Professor responsável | Publica atividade com datas, nota máxima, instruções, anexos de exemplo e questões (`texto`, `anexo` ou `misto`). A atividade entra no repositório de modelos e notifica os alunos da turma. |
| UC15 | Reaproveitar modelo de atividade | Professor responsável | Clona atividade do repositório de modelos (incluindo instruções, questões e exemplos) para uma turma própria e notifica os alunos. |
| UC16 | Submeter resposta à atividade | Aluno membro | Qualquer integrante do projeto envia texto (até 5000 caracteres) e/ou anexo. Uma entrega vale para todo o projeto e notifica o professor responsável. |
| UC17 | Avaliar submissão | Professor responsável | Atribui nota à entrega do projeto. O valor é copiado para os integrantes atuais no repositório histórico de notas. |
| UC18 | Consultar boletim | Aluno | Visualiza o histórico individual de notas por atividade e projeto, mesmo após trocar de equipe. |
| UC19 | Fechar médias ponderadas | Professor responsável | Define pesos das atividades e da defesa, calculando a média ponderada final de cada aluno matriculado. |
| UC20 | Enviar texto do projeto | Aluno líder | Envia texto escrito ou arquivo PDF/DOCX. Notifica o professor responsável, o orientador e os professores convidados da banca. |
| UC21 | Agendar banca de defesa | Professor responsável | Define data da defesa com o orientador e dois convidados distintos, notificando professores e alunos do projeto. |
| UC22 | Aceitar termo e lançar nota da banca | Professores da banca | Convidados aceitam ou recusam o convite no perfil ou em `/bancas/`. A partir da data da defesa, os três avaliadores lançam suas notas. |
| UC23 | Gerenciar notificações | Aluno, Professor | Avisos não lidos aparecem na coluna direita. Clicar em "Abrir" marca o item como lido, remove-o da lista e redireciona para a página correspondente. |

## 4. Requisitos funcionais

### RF01. Autenticação, perfis e segurança mínima
- Login único para alunos e professores em `/login/`, com senha armazenada por hash seguro (PBKDF2 do Django) e proteção das rotas internas.
- Cadastro de aluno restrito à lista oficial de cursos: Análise e Desenvolvimento de Sistemas (ADS), Processos Gerenciais (PG), Licenciatura em Física, Licenciatura em Química e Engenharia Civil.
- Bloqueio de acesso a contas de administrador na tela pública de login, exibindo a mensagem "Usuário não cadastrado.".
- Painel `/admin/` habilitado com modelos registrados e carregamento correto de arquivos estáticos próprios.
- Páginas personalizadas para erros `403`, `404` e `500`.

### RF02. Turmas e navegação inicial
- Não existe tela de feed geral.
- Na listagem `/turmas/`, o professor vê primeiro as turmas pelas quais é responsável; o aluno vê primeiro a turma em que está matriculado.
- A página da turma mantém o cabeçalho no topo e organiza o conteúdo em um bloco único com três abas posicionadas acima do cartão: **Atividades** (mais recentes primeiro), **Projetos** e **Alunos matriculados**.
- Na aba de atividades, o aluno vê a contagem `entregues/total` e identifica entregas concluídas pelo fundo em marfim; o professor vê o total de atividades e, em cada item, a contagem `submissões/total de projetos`.
- O botão "Criar projeto nesta turma" desaparece para o aluno que já integra um projeto ativo.

### RF03. Projetos, permissões e sucessão
- Em `/projetos/`, o professor vê primeiro os projetos das turmas que coordena e depois os projetos que orienta; o aluno vê primeiro seu projeto atual e depois os projetos da própria turma.
- O acesso à página de detalhes de um projeto é negado (`403`) a professores que não sejam responsável da turma ou orientador, e a alunos que não integrem o projeto.
- Ações rápidas de "Solicitar inscrição" (para alunos sem projeto na mesma turma) e "Inscrever-se como Orientador" (para professores elegíveis em projetos abertos) ficam disponíveis diretamente na listagem.

### RF04. Atividades, questões e submissões
- O formulário de criação de atividade apresenta o campo **Instruções** logo abaixo das datas e da nota máxima, e acima dos anexos de exemplo.
- Questões de texto respeitam o limite de 5000 caracteres e área de visualização de até `20vh`.
- Imagens (`png`, `jpg`, `jpeg`, `gif`, `webp`) e documentos `pdf` têm pré-visualização no navegador; arquivos `docx` exibem nome e link de download.
- Na tela de correção, submissões sem nota aparecem primeiro e abertas; submissões avaliadas ficam recolhidas com botão **Detalhes** / **Fechar**.

### RF05. Notas, banca e notificações
- Repositório individual `(atividade, projeto, aluno, nota)` que mantém notas anteriores em caso de troca de projeto.
- A média final da turma inclui a `nota_final_banca` (média aritmética das três notas da banca) como item com peso próprio.
- Notificações cobrem publicação de atividade, submissão de entrega, pedido de inscrição, agendamento de banca (incluindo os alunos do projeto) e envio ou atualização do texto do projeto (notificando responsável, orientador e convidados).
- Notificações lidas saem imediatamente da lista. O link "Abrir" leva à página exata (para o professor convidado, o aviso do texto aponta direto para `/bancas/#banca-<id>`) e já marca o aviso como lido.

## 5. Requisitos não funcionais e interface

- **Arquitetura em camadas:** separação entre `domain`, `services`, `infrastructure` e `presentation`, sem importações do Django dentro de `domain`.
- **Paleta 60-30-10 e contraste:** fundo geral, barra superior e cartões centrais em Azul Marinho Profundo (`#172D4D` e `#1E385F`); painéis laterais esquerdo e direito em Marfim Suave (`#F4F1EA`) com conteúdo azul; Ouro Antigo (`#B58A45`) em botões principais, divisórias do menu, aba selecionada e foco de teclado, sempre com texto azul-escuro (`#0F1F38`) sobre o ouro.
- **Organização e navegação:** logo do IFPI na barra superior, marcação da funcionalidade ativa no menu lateral (fundo azul e texto marfim), divisórias douradas entre os links do menu e duas setas grandes centralizadas na base da coluna esquerda para voltar e avançar no histórico.
- **Limpeza visual e formulários:** sem etiquetas redundantes de papel ou contagem no topo dos cards, sem travessões longos e sem a palavra "opcional". Campos obrigatórios terminam com `*`, formulários trazem a legenda "* Preenchimento obrigatório." ao final e erros de preenchimento destacam o campo com mensagem explicativa abaixo dele.
- **Abas e responsividade:** abas inativas em marfim e aba ativa em ouro antigo, posicionadas acima do cartão de conteúdo. O layout se adapta a telas menores (`< 960px`), respeita foco visível de teclado e `prefers-reduced-motion`.
- **Testes automatizados:** suíte `pytest` cobrindo regras de domínio, serviços e views principais.

## 6. Regras de negócio

1. **RN01:** `email`, `matricula` e `siap` devem ser únicos no sistema.
2. **RN02:** O curso do aluno deve pertencer obrigatoriamente à lista de cinco cursos oficiais do IFPI.
3. **RN03:** Contas de superusuário acessam somente `/admin/login/`; em `/login/` recebem "Usuário não cadastrado.".
4. **RN04:** Um aluno pode estar matriculado em no máximo uma turma em andamento por vez.
5. **RN05:** Quando o professor responsável encerra uma turma, os alunos nela matriculados ficam liberados para nova matrícula, e a turma deixa de aceitar novas matrículas, projetos ou submissões.
6. **RN06:** Um aluno só pode solicitar inscrição, entrar ou ser designado líder em projeto da turma em que já está matriculado.
7. **RN07:** Um aluno só pode integrar um projeto ativo por vez. Ao ter uma inscrição aceita, suas demais solicitações pendentes expiram automaticamente.
8. **RN08:** Se o líder sair do projeto e houver outros integrantes, o aluno inscrito há mais tempo assume a liderança. Se ele for o último integrante, o projeto é arquivado como órfão.
9. **RN09:** Apenas professores responsáveis por turma podem delegar novo líder para um projeto arquivado, escolhendo um aluno matriculado na turma daquele projeto e sem projeto ativo.
10. **RN10:** O professor responsável por uma turma não pode orientar nenhum projeto dessa mesma turma.
11. **RN11:** Apenas o professor responsável pela turma pode cadastrar atividades, reaproveitar modelos para ela, avaliar submissões, fechar médias, agendar bancas e encerrar a turma.
12. **RN12:** A data limite de entrega de uma atividade não pode ser anterior à data de lançamento; a nota máxima deve ser maior que zero.
13. **RN13:** Uma submissão enviada por qualquer membro do projeto conta como entrega para toda a equipe. Questões de texto aceitam no máximo 5000 caracteres e anexos aceitam apenas `png`, `jpg`, `jpeg`, `gif`, `webp`, `pdf` e `docx`.
14. **RN14:** Ao avaliar uma submissão, a nota vai para todos os integrantes atuais do projeto no repositório `(atividade, projeto, aluno, nota)`. Notas já conquistadas em outro projeto para a mesma atividade não são sobrescritas.
15. **RN15:** A banca exige orientador já definido no projeto e dois professores convidados distintos dele e entre si.
16. **RN16:** Convidados só podem lançar nota após aceitar o termo de participação, e nenhum membro da banca lança nota antes da data da defesa.
17. **RN17:** A `nota_final_banca` é a média aritmética das três notas lançadas na banca. No fechamento da turma, todos os pesos (atividades e defesa) devem ser maiores que zero.
18. **RN18:** Notificações lidas deixam de aparecer na lista lateral, inclusive quando abertas diretamente pelo link "Abrir".

## 7. Priorização: essencial, importante e desejável

A classificação abaixo avalia o que sustenta o funcionamento básico da disciplina (**Essencial**), o que melhora o controle acadêmico e a experiência de uso (**Importante**) e o que pode ser tratado como complemento ou evolução (**Desejável**).

### Essencial
Sem estes itens o sistema não cumpre a finalidade básica de gerir turmas, projetos e notas com segurança mínima.

- Cadastro, login unificado, hash de senha, proteção de rotas por papel e bloqueio do admin em `/login/` (RN01, RN03).
- Cadastro de aluno com lista fechada de cursos (RN02).
- Criação e encerramento de turmas pelo professor, com limite de uma turma aberta por aluno (RN04, RN05).
- Criação de projetos na própria turma, regra de um projeto ativo por aluno, expiração automática de solicitações pendentes e restrição de orientador da mesma turma (RN06, RN07, RN10).
- Controle de acesso aos detalhes de projeto (`403` para quem não tem vínculo).
- Cadastro de atividades com questões (`texto`, `anexo`, `misto`), instruções, limite de 5000 caracteres e submissão única por projeto (RN11, RN12, RN13).
- Avaliação de submissões com preservação histórica de notas em caso de troca de projeto (RN14).
- Agendamento de banca, termo de aceite dos convidados, envio do texto do projeto, lançamento das notas da banca e média ponderada final incluindo a defesa (RN15, RN16, RN17).
- Redirecionamento inicial conforme o perfil e vínculo do usuário (sem feed geral).
- Empacotamento em Docker com SQLite persistido e suíte de testes automatizados.

### Importante
Itens que tornam o fluxo diário mais claro, evitam erros de operação e ajudam alunos e professores a priorizar o trabalho.

- Sucessão automática de liderança pelo membro mais antigo, arquivamento de projeto órfão e delegação de novo líder pelo professor (RN08, RN09).
- Repositório de modelos de atividades reaproveitáveis entre turmas e professores.
- Notificações com redirecionamento específico por evento (incluindo alunos ao agendar banca, professor responsável nas submissões e link direto da banca para convidados no envio do texto) e remoção imediata ao ler ou abrir (RN18).
- Página da turma organizada em três abas acima do cartão (Atividades mais recentes primeiro com contadores e destaque marfim para entregues, Projetos e Matriculados).
- Ordenação inteligente em `/turmas/` e `/projetos/` priorizando vínculos do usuário.
- Ordenação de submissões (sem nota primeiro) e recolhimento das entregas já avaliadas com botão Detalhes / Fechar.
- Validação explicativa nos formulários com `*` nos campos obrigatórios, aviso final e destaque visual do campo inválido.
- Pré-visualização nativa de imagens e PDFs, com download direto para arquivos `.docx`.
- Painel `/admin/` habilitado com estáticos funcionando e páginas personalizadas de erro `403`, `404` e `500`.

### Desejável
Recursos de acabamento, conveniência e evoluções futuras que não impedem o uso completo da plataforma se precisarem ser ajustados ou expandidos depois.

- Setas de voltar e avançar integradas na base da coluna esquerda (o navegador já oferece a mesma ação).
- Identidade visual refinada 60-30-10 com blocos laterais marfim, logo institucional do IFPI e destaque visual da página atual no menu.
- Hot-reload em Docker via bind mount para agilizar desenvolvimento local.
- Evoluções futuras fora do escopo atual: paginação em listas muito grandes, filtros de busca por semestre/status, exportação de boletim em PDF/CSV e envio de e-mail externo para convites de banca.
