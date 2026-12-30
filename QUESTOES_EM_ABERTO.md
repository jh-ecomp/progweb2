# QUESTOES_EM_ABERTO.md — Dúvidas e Pontos de Decisão

Para manter o escopo enxuto (`ponytail ultra`) e evitar retrabalho antes do `DESIGN.md`, seguem os pontos da `spec.md` que possuem ambiguidade, acompanhados da **opção padrão sugerida**:

1. **Orientador obrigatório na criação do Projeto:**
   - A `spec.md` cita: *"Aluno cadastra Projeto em turma com: (nome, líder, professor_orientador)"* e também *"Professor se inscreve como Orientador em um Projeto"*.
   - **Dúvida:** O `professor_orientador` é opcional na criação (ficando em aberto para um professor se inscrever depois) ou já pode ser escolhido no cadastro?
   - **Padrão sugerido:** `professor_orientador` opcional na criação do projeto; enquanto vazio, professores elegíveis (não responsáveis pela turma) podem se inscrever como orientadores.
   R. O padrão sugerido é o correto.

2. **Composição da Nota Final do Projeto (`nota_final_banca` vs. atividades):**
   - A `spec.md` cita `nota_final_banca` (banca com 3 professores) e também *"calcula a nota final dando pesos para cada atividade, a média final é uma média ponderada dos pesos"*.
   - **Dúvida:** A `nota_final_banca` é a média aritmética das 3 notas dos professores da banca? E a nota final da disciplina considera apenas as atividades ponderadas ou combina atividades + banca?
   - **Padrão sugerido:** `nota_final_banca` = média aritmética das 3 notas da banca; na tela de fechamento da turma, o professor responsável atribui pesos para cada atividade e, opcionalmente, um peso para a banca (ou mantém notas separadas).
   R. `nota_final_banca` = média aritmética das 3 notas da banca, ao fechar a disciplina a defesa conta como atividade e também precisa de um peso associado para compor a nota final junto com as demais atividades.

3. **Texto do projeto para a banca:**
   - A `spec.md` cita *"podem verificar o texto dos projetos que faz parte da banca"* e *"avisados do recebimento do texto do projeto"*.
   - **Dúvida:** O "texto do projeto" é um envio específico (documento PDF/DOCX ou campo de texto) submetido pelo projeto antes da defesa?
   - **Padrão sugerido:** Campo/submissão dedicada no projeto (`texto_projeto`: arquivo PDF/DOCX ou texto) que, ao ser enviado/atualizado pelo líder, dispara a notificação para os membros da banca.
   R. O padrão sugerido está correto.

4. **Pré-visualização de arquivos `.docx`:**
   - Navegadores não renderizam `.docx` nativamente como fazem com imagens (`png/jpg`) e `pdf`.
   - **Dúvida:** Para `.docx`, basta exibir nome/tamanho + botão de download/abertura, ou há necessidade de extração de texto/conversão?
   - **Padrão sugerido (`ponytail ultra`):** Pré-visualização nativa no navegador para imagens (`<img>`) e PDF (`<iframe>`/`<embed>`), e cartão de arquivo com metadados + download direto para `.docx` (evita dependências pesadas como LibreOffice/pandoc no container).
   R. O padrão sugerido está correto.

5. **Escopo do Repositório de Notas quando um aluno troca de projeto:**
   - A `spec.md` diz que a nota vai para todos os alunos do projeto e fica no repositório `(atividade, projeto, aluno, nota)`.
   - **Dúvida:** Se um aluno sai do Projeto A e entra no Projeto B depois que o Projeto B já teve uma atividade avaliada anteriormente, ele herda a nota antiga do Projeto B ou mantém apenas as notas das atividades que ele cursou/estava inscrito no momento da avaliação?
   - **Padrão sugerido:** Mantém as notas já registradas para ele no momento da avaliação de cada atividade (evita sobrescrever notas que ele já conquistou no Projeto A).
   R. O padrão sugerido está correto.
