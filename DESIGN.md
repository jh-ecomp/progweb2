# DESIGN.md — Arquitetura e Design da Solução

Este documento define a arquitetura técnica, os modelos de domínio, os fluxos de estado/atividade e o plano de interface do **Sistema de Gestão de Projetos Extensionistas**, seguindo [REQUIREMENTS.md](file:///c:/Users/jaohe/OneDrive/Documentos/IFPI/progweb2/REQUIREMENTS.md), `ponytail` (`ultra`) e `frontend-design`.

---

## 1. Visão Arquitetural (`ponytail ultra` + Arquitetura Limpa)

O sistema é um **monolito modular** em **Python 3.12.10 + Django + SQLite**, empacotado em um único container Docker (sem Redis, Celery, SPA ou pipeline de build Node).

### Organização em Camadas (`projeto_final/`)
```text
projeto_final/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── manage.py
├── config/                  # Settings, URLs raiz, WSGI
├── domain/                  # Regras de negócio puras (zero import de django)
│   ├── entities.py          # Dataclasses e enums de estado
│   ├── exceptions.py        # Erros de domínio previsíveis
│   └── rules.py             # Sucessão de líder, restrição orientador/turma, média ponderada
├── services/                # Casos de uso e orquestração transacional
│   ├── auth_service.py
│   ├── turma_service.py
│   ├── projeto_service.py
│   ├── atividade_service.py
│   └── banca_service.py
├── infrastructure/          # Persistência Django ORM, storage de mídia e notificações
│   ├── models.py
│   ├── repositories.py
│   └── migrations/
├── presentation/            # Views, Forms, URLs, Templates HTML, CSS e JS vanilla
│   ├── views/
│   ├── forms.py
│   ├── urls.py
│   ├── templates/
│   └── static/
└── tests/                   # Suíte pytest (domain/, services/, presentation/)
```

---

## 2. Diagrama da Solução (Containers e Processos)

```mermaid
flowchart LR
    U["Navegador do Usuário (HTML/CSS/JS Vanilla)"] -->|HTTP / Form / Multipart| W["Container App (Python 3.12.10 + Gunicorn + Django)"]
    subgraph Docker["Docker Compose (projeto_final)"]
        W -->|ORM / Transações| DB[("Volume: db.sqlite3")]
        W -->|Leitura / Escrita| FS[("Volume: media/ (Anexos e Textos)")]
    end
```

- **Processo único WSGI** (`gunicorn` em produção Docker, `runserver` em dev local) servindo HTML renderizado no servidor e arquivos estáticos (`whitenoise` ou Django static).
- **Persistência**: SQLite em modo WAL para evitar locks simples em concorrência local; arquivos enviados (exemplos, respostas, `texto_projeto`) gravados em `media/`.

---

## 3. Diagrama de Classes (Domínio)

```mermaid
classDiagram
    class Usuario {
        +int id
        +str nome
        +str email
        +str papel
    }
    class Aluno {
        +str matricula
        +str curso
    }
    class Professor {
        +str siap
    }
    class Turma {
        +int id
        +str codigo_disciplina
        +str nome_disciplina
        +str semestre
        +str turno
        +int professor_responsavel_id
    }
    class Projeto {
        +int id
        +str nome
        +int turma_id
        +int lider_id
        +int orientador_id
        +str status
        +str texto_projeto
        +pode_orientar(professor_id, turma) bool
    }
    class InscricaoProjeto {
        +int id
        +int projeto_id
        +int aluno_id
        +str status
        +datetime criado_em
    }
    class Atividade {
        +int id
        +int turma_id
        +str nome
        +date data_lancamento
        +date data_limite_entrega
        +float nota_maxima
        +bool eh_modelo
    }
    class Questao {
        +int id
        +int atividade_id
        +str titulo
        +str tipo_resposta
    }
    class Submissao {
        +int id
        +int atividade_id
        +int projeto_id
        +int autor_aluno_id
        +datetime enviado_em
    }
    class RegistroNota {
        +int id
        +int atividade_id
        +int projeto_id
        +int aluno_id
        +float nota
    }
    class Banca {
        +int id
        +int projeto_id
        +date data_defesa
        +int orientador_id
        +int convidado_1_id
        +int convidado_2_id
        +str aceite_1
        +str aceite_2
        +float nota_orientador
        +float nota_convidado_1
        +float nota_convidado_2
        +nota_final_banca() float
    }
    class Notificacao {
        +int id
        +int usuario_id
        +str mensagem
        +bool lida
        +datetime criado_em
    }

    Usuario <|-- Aluno
    Usuario <|-- Professor
    Professor "1" --> "0..*" Turma : responsavel
    Turma "1" --> "0..*" Projeto : contem
    Aluno "1" --> "0..*" InscricaoProjeto : solicita
    Projeto "1" --> "0..*" InscricaoProjeto : recebe
    Turma "1" --> "0..*" Atividade : possui
    Atividade "1" --> "1..*" Questao : compoe
    Atividade "1" --> "0..*" Submissao : recebe
    Projeto "1" --> "0..*" Submissao : envia
    Atividade "1" --> "0..*" RegistroNota : gera
    Projeto "1" --> "0..1" Banca : avaliada_por
    Usuario "1" --> "0..*" Notificacao : recebe
```

---

## 4. Diagramas de Estado e Fluxo de Atividade

### 4.1 Estado do Projeto e Sucessão de Liderança
```mermaid
stateDiagram-v2
    [*] --> Ativo : Aluno cria projeto (torna-se líder)
    Ativo --> Ativo : Líder transfere liderança para membro
    Ativo --> Ativo : Líder sai e há membros (mais antigo vira líder)
    Ativo --> Arquivado : Último membro (líder) se desinscreve
    Arquivado --> Ativo : Professor responsável delega novo aluno líder
```

### 4.2 Estado da Inscrição de Aluno em Projeto
```mermaid
stateDiagram-v2
    [*] --> Pendente : Aluno solicita inscrição
    Pendente --> Aceita : Líder aceita (expira outras pendentes do aluno)
    Pendente --> Recusada : Líder recusa
    Pendente --> Expirada : Aluno é aceito em outro projeto
    Aceita --> Desinscrito : Aluno sai ou líder remove
```

### 4.3 Fluxo Principal: Atividade, Avaliação, Banca e Média Final
```mermaid
flowchart TD
    A["Professor cria Atividade na Turma"] --> B["Atividade entra no Repositório de Modelos"]
    A --> C["1 membro do Projeto submete respostas"]
    C --> D["Professor atribui nota à submissão do Projeto"]
    D --> E["Nota replicada no RegistroNota para todos os membros atuais"]
    F["Líder envia texto_projeto"] --> G["Notificação enviada aos 3 membros da Banca"]
    G --> H["Convidados aceitam termo no perfil"]
    H --> I["Na data da defesa, os 3 lançam suas notas"]
    I --> J["Calcula nota_final_banca (média aritmética)"]
    E --> K["Professor define pesos (atividades + defesa) e fecha média ponderada"]
    J --> K
```

---

## 5. Plano de Design de Interface (`frontend-design`)

### 5.1 Paleta 60-30-10 (Tema Dark)
- `--bg-canvas: #172D4D` (**60% Principal** — Azul Marinho Profundo: fundo da página).
- `--bg-surface: #1E3A63` (elevação de cartões, barra superior e painéis laterais).
- `--border-subtle: #2C4D7D` (bordas finas e separadores estruturais).
- `--text-primary: #F4F1EA` (**30% Secundária** — Marfim Suave: textos, títulos e ícones).
- `--text-muted: #C8C3B8` (metadados secundários com contraste AA sobre `#1E3A63`).
- `--accent-gold: #B58A45` (**10% Impacto** — Ouro Antigo: botão principal, selo de líder/status e foco de teclado).
- `--text-on-gold: #0F1F38` (azul-escuro obrigatório sobre `#B58A45` para contraste WCAG).

### 5.2 Tipografia e Comportamento
- **Família:** `Inter` / `system-ui, sans-serif` para interface limpa; `max-width: 72ch` em descrições e textos de resposta.
- **Regras de sobriedade:** sem `ALL-CAPS` em rótulos, sem gradientes decorativos, sem animações de entrada em cada cartão; apenas transições discretas de resposta à ação do usuário (`prefers-reduced-motion` respeitado).
- **Controles críticos:**
  - Resposta de questão `texto`: `<textarea maxlength="5000">` com `max-height: 20vh` e contador de caracteres em JS vanilla.
  - Anexo: pré-visualização inline via `URL.createObjectURL` para imagens (`<img>`) e PDF (`<iframe>`), e cartão de metadados + link de download para `.docx`.

### 5.3 Layout (Estilo Feed do LinkedIn)
```text
+-----------------------------------------------------------------------+
| [Logo IFPI Extensão]      [Feed] [Turmas] [Modelos] [Perfil]   [Sair] |
+------------------+-----------------------------------+----------------+
| PERFIL           | FEED CENTRAL                      | NOTIFICAÇÕES   |
| Nome / Papel     |                                   | • Convite banca|
| Matrícula/SIAPE  | [Ações rápidas / Filtros]         | • Texto enviado|
|                  |                                   | • Inscrição    |
| ATALHOS          | +-------------------------------+ |   aceita       |
| • Minhas Turmas  | | Card de Turma / Projeto /     | |                |
| • Meu Projeto    | | Atividade                     | |                |
| • Modelos        | | [Ação Principal (#B58A45)]    | |                |
| • Arquivados     | +-------------------------------+ |                |
+------------------+-----------------------------------+----------------+
```
- **Responsividade:** em telas `< 960px`, o grid colapsa para 1 coluna (barra superior compacta + feed central + acesso a notificações/atalhos).
