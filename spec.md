# Sistema de gestão de Projetos Extensionistas

# Casos de uso
- Aluno se cadastra com: matricula, nome, curso, email
- Aluno se cadastra em turma
- Professor se cadastra com: siap, nome, email
- Professor cadastra turma com: codigo_disciplina, nome_disciplina, semestre, turno, professor_responsavel; e é o professor responsável
- Aluno cadastra Projeto em turma com: (nome, líder, professor_orientador); e é o líder do projeto
- Aluno se inscreve em Projetos
- Aluno líder aceita inscrições
- Professor se inscreve como Orientador em um Projeto
- Professor responsável cadastra atividade na turma com: nome, data_lançamento, data_limite_entrega, nota
- Aluno inscrito em um Projeto pode submeter resposta à atividade
- Professor responsável cadastra banca com: projeto, data_defesa, professor_orientador, nota_professor_orientador, professor_convidado_1, nota_professor_convidado_1, professor_convidado_2, nota_professor_convidado_2, nota_final_banca
- Professor calcula nota final do projeto

# Login
- Alunos e professores fazem login na mesma página
- Alunos são levados a pagina pessoal ondem podem criar um projeto; verificar turmas e projetos; se inscrever em projetos; editar seus dados; Cada aluno pode enviar várias inscrições, mas só pode estar inscrito em um projeto por vez, uma vez inscrito em um projeto, solicitações de inscrições pendentes expiram; Um aluno pode se desinscrever de um projeto; o líder do projeto pode desinscrever alunos; se um líder se desisncreve o aluno mais antigo inscrito no projeto assume como líder; o líder pode passar a liderança para outro aluno; se o líder era o último inscrito em um projeto e se desinscreve, o projeto fica órfão, vai para um repositório de arquivados e professores responsáveis por turmas podem delegar um novo aluno líder para o projeto 
- Professor são levados a pagina pessoal ondem podem: editar seus dados; verificar turmas que é responsável; verificar projetos que é orientador, um professor que é responsável por uma turma não pode ser orientador de um projeto daquela mesma turma; pode verificar os convites para participarem da banca de defesa de projetos; podem verificar o texto dos projetos que faz parte da banca; no dia da defesa do projeto podem lançar a sua nota

# Cadastro de atividades

- Um professor responsável por uma turma pode cadastrar atividades
- As atividades tem os campos já mencionados
- As atividades podem ter multiplas questões com o título da questão e como resposta: um espaço para a escrita com altura de visualização de até 20% da altura da tela e limite de caracteres em 5000 e/ou anexos imagens (png, jpg, etc) e arquivos (pdf, docx) que tem pre-visualização;o professor escolhe se a resposta da questão é texto, anexo ou misto
- O professor pode anexar exemplos para os alunos nas atividades
- As atividades cadastradas vão como modelo para um repositório de modelos de atividades que pode ser acessado por outros professores
- O professor pode reaproveitar uma atividade do repositório de atividades
- O professor deve poder ver as submissões das atividades dos projetos, nesse sentido, basta que 1 aluno do projeto envie a resposta para contar como feita
- O professor deve poder dar nota às atividades e a nota vai para todos os alunos daquele projeto e é armazenada em um repositório de notas com a atividade, projeto, aluno e nota assim se um aluno troca de projeto no meio da disciplina ele não perde as notas anteriores
- O professor responsável marca a banca e convida os professores para a banca, um dos professores é sempre o orientador e os outros 2 são convidados e recebem o termo de aceite no próprio perfil
- Professores são avisados do recebimento do texto do projeto que vão avaliar e podem ler o texto
- No dia da banca o professor pode lançar a sua nota no projeto
- No final do semestre o professor respovável calcula a nota final dando pesos para cada atividade, a média final é uma média ponderada dos pesos


# Arquitetura

- O sistema é um Monolito modular escrito em Python 3.12.10, usando o framework Django, HTML, CSS e Javascript (para algumas funções do frontend), o banco de dados é um SQLite e tudo roda em um container docker. Use arquitetura limpa para desacoplar as entidades de negócio dos pormenores técnicos do framework
- O sistema não tem a intenção de ser uma aplicação real que vai para produção, mas uma segurança mínima deve ser implementada, como hashes em senhas, proteção de rotas, páginas de erro personalizadas
- Identidade visual: ○ fundo neutro e a cor de apoio organizam a tela. Mas quem decide pra onde o olho vai (e onde o dedo clica) é a cor que aparece menos: o destaque, usado só no botão principal, no selo e no que importa. Regra 60-30-10 na prática. tema dark: Azul Marinho Profundo #172D4D + Marfim Suave #F4F1EA + Ouro Antigo #B58A45. Detalhe de UX que pouca gente nota: no botão, ○ texto tem que ter contraste com o destaque. Sobre o ouro e o coral, texto branco não passa no teste de contraste (WCAG); por isso o texto vai no azul-escuro. 60% principal . 30% secundária .10% impacto
- Inspire a organização das telas no Feed do LinkedIn, turmas, projetos, atividades ficam no "feed" centralizado, navbar superior com ícones e poucas funções, bloco esquerdo para acessar as funcionalidades e bloco direito para notificações.
- O projeto reside na pasta projeto_final
- Quando tiver dúvidas, produza aqui na raiz um documento de questões em aberto
- Utilize as skills ponytail no modo ultra e a skill frontend-design
- Escreva um arquivo REQUIREMENTS.md com o contexto e os critérios de aceite do projeto
- Despois do REQUIREMENTS.md escrito e revisado por mim você deverá escrever o arquivo DESIGN.md com a arquitetura do software, diagramas de classes, fluxo de atividade e estado, bem como o diagrama da solução com os containers/processos envolvidos
- Só depois de eu aprovar o DESIGN.md você vai criar o IMPLEMENTATION_PLAN.md com o passo a passo da implementação que você irá fazer, considerando a ordem de criação dos artefatos de software e o fluxo de desenvolvimento de cada funcionalidade como: parte 1 - desenvolve backend e depois testa e repete até estar certo; parte 2 - desenvolve frontend e depois testa e repete até estar certo