from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from domain import rules
from domain.entities import (
    CURSOS_DISPONIVEIS,
    PapelUsuario,
    StatusAceiteBanca,
    StatusInscricao,
    StatusProjeto,
    TipoRespostaQuestao,
    TurnoTurma,
)


class UsuarioManager(BaseUserManager):
    def create_user(
        self,
        email: str,
        nome: str,
        papel: str,
        password: str | None = None,
        **extra_fields,
    ):
        if not email:
            raise ValueError("O email é obrigatório.")
        email_norm = self.normalize_email(email).strip().lower()
        user = self.model(email=email_norm, nome=nome.strip(), papel=papel, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, nome: str = "Admin", password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email=email, nome=nome, papel=PapelUsuario.PROFESSOR, password=password, **extra_fields)


class Usuario(AbstractBaseUser, PermissionsMixin):
    PAPEL_CHOICES = [
        (PapelUsuario.ALUNO.value, "Aluno"),
        (PapelUsuario.PROFESSOR.value, "Professor"),
    ]

    email = models.EmailField(unique=True)
    nome = models.CharField(max_length=150)
    papel = models.CharField(max_length=20, choices=PAPEL_CHOICES)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    objects = UsuarioManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nome"]

    class Meta:
        db_table = "usuarios"

    def __str__(self) -> str:
        return f"{self.nome} ({self.papel})"

    @property
    def eh_aluno(self) -> bool:
        return self.papel == PapelUsuario.ALUNO.value

    @property
    def eh_professor(self) -> bool:
        return self.papel == PapelUsuario.PROFESSOR.value


class Aluno(models.Model):
    CURSO_CHOICES = [(c, c) for c in CURSOS_DISPONIVEIS]

    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name="aluno")
    matricula = models.CharField(max_length=40, unique=True)
    curso = models.CharField(max_length=120, choices=CURSO_CHOICES)

    class Meta:
        db_table = "alunos"

    def __str__(self) -> str:
        return f"{self.usuario.nome} - {self.matricula}"


class Professor(models.Model):
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name="professor")
    siap = models.CharField(max_length=40, unique=True)

    class Meta:
        db_table = "professores"

    def __str__(self) -> str:
        return f"{self.usuario.nome} - SIAP {self.siap}"


class Notificacao(models.Model):
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="notificacoes")
    mensagem = models.CharField(max_length=300)
    link = models.CharField(max_length=200, blank=True, default="")
    lida = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notificacoes"
        ordering = ["-criado_em", "-id"]

    def __str__(self) -> str:
        return f"[{self.usuario.email}] {self.mensagem}"


class Turma(models.Model):
    TURNO_CHOICES = [
        (TurnoTurma.MATUTINO.value, "Matutino"),
        (TurnoTurma.VESPERTINO.value, "Vespertino"),
        (TurnoTurma.NOTURNO.value, "Noturno"),
        (TurnoTurma.INTEGRAL.value, "Integral"),
    ]

    codigo_disciplina = models.CharField(max_length=40)
    nome_disciplina = models.CharField(max_length=150)
    semestre = models.CharField(max_length=20)
    turno = models.CharField(max_length=20, choices=TURNO_CHOICES)
    professor_responsavel = models.ForeignKey(
        Professor,
        on_delete=models.CASCADE,
        related_name="turmas_responsaveis",
    )
    peso_defesa = models.FloatField(default=1.0)
    encerrada = models.BooleanField(default=False)
    encerrada_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "turmas"
        ordering = ["-criado_em", "-id"]

    def __str__(self) -> str:
        return f"{self.codigo_disciplina} - {self.nome_disciplina} ({self.semestre})"


class MatriculaTurma(models.Model):
    turma = models.ForeignKey(Turma, on_delete=models.CASCADE, related_name="matriculas")
    aluno = models.ForeignKey(Aluno, on_delete=models.CASCADE, related_name="matriculas")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "matriculas_turma"
        constraints = [
            models.UniqueConstraint(fields=["turma", "aluno"], name="uniq_matricula_turma_aluno"),
        ]

    def __str__(self) -> str:
        return f"{self.aluno} em {self.turma}"


class Projeto(models.Model):
    STATUS_CHOICES = [
        (StatusProjeto.ATIVO.value, "Ativo"),
        (StatusProjeto.ARQUIVADO.value, "Arquivado (Órfão)"),
    ]

    nome = models.CharField(max_length=160)
    turma = models.ForeignKey(Turma, on_delete=models.CASCADE, related_name="projetos")
    lider = models.ForeignKey(
        Aluno,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="projetos_liderados",
    )
    orientador = models.ForeignKey(
        Professor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="projetos_orientados",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=StatusProjeto.ATIVO.value,
    )
    texto_projeto = models.TextField(blank=True, default="")
    arquivo_texto_projeto = models.FileField(
        upload_to="projetos_textos/",
        null=True,
        blank=True,
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "projetos"
        ordering = ["-criado_em", "-id"]

    def __str__(self) -> str:
        return f"{self.nome} ({self.status})"


class InscricaoProjeto(models.Model):
    STATUS_CHOICES = [
        (StatusInscricao.PENDENTE.value, "Pendente"),
        (StatusInscricao.ACEITA.value, "Aceita"),
        (StatusInscricao.RECUSADA.value, "Recusada"),
        (StatusInscricao.EXPIRADA.value, "Expirada"),
        (StatusInscricao.DESINSCRITO.value, "Desinscrito"),
    ]

    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="inscricoes")
    aluno = models.ForeignKey(Aluno, on_delete=models.CASCADE, related_name="inscricoes_projeto")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=StatusInscricao.PENDENTE.value,
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inscricoes_projeto"
        ordering = ["criado_em", "id"]
        constraints = [
            models.UniqueConstraint(fields=["projeto", "aluno"], name="uniq_inscricao_projeto_aluno"),
        ]

    def __str__(self) -> str:
        return f"{self.aluno} -> {self.projeto} [{self.status}]"


class Atividade(models.Model):
    turma = models.ForeignKey(Turma, on_delete=models.CASCADE, related_name="atividades")
    criado_por = models.ForeignKey(
        Professor,
        on_delete=models.CASCADE,
        related_name="atividades_criadas",
    )
    nome = models.CharField(max_length=160)
    instrucoes = models.TextField(blank=True, default="")
    data_lancamento = models.DateField()
    data_limite_entrega = models.DateField()
    nota_maxima = models.FloatField(default=10.0)
    peso = models.FloatField(default=1.0)
    eh_modelo = models.BooleanField(default=True)
    modelo_origem = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="copias",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "atividades"
        ordering = ["data_limite_entrega", "id"]

    def __str__(self) -> str:
        return f"{self.nome} ({self.turma.codigo_disciplina})"


class ArquivoExemploAtividade(models.Model):
    atividade = models.ForeignKey(Atividade, on_delete=models.CASCADE, related_name="exemplos")
    nome_original = models.CharField(max_length=200)
    arquivo = models.FileField(upload_to="atividades_exemplos/")

    class Meta:
        db_table = "arquivos_exemplo_atividade"


class Questao(models.Model):
    TIPO_CHOICES = [
        (TipoRespostaQuestao.TEXTO.value, "Texto"),
        (TipoRespostaQuestao.ANEXO.value, "Anexo"),
        (TipoRespostaQuestao.MISTO.value, "Misto (Texto e Anexo)"),
    ]

    atividade = models.ForeignKey(Atividade, on_delete=models.CASCADE, related_name="questoes")
    ordem = models.PositiveIntegerField(default=1)
    titulo = models.CharField(max_length=500)
    tipo_resposta = models.CharField(
        max_length=20,
        choices=TIPO_CHOICES,
        default=TipoRespostaQuestao.TEXTO.value,
    )

    class Meta:
        db_table = "questoes"
        ordering = ["ordem", "id"]

    def __str__(self) -> str:
        return f"Q{self.ordem}: {self.titulo}"


class Submissao(models.Model):
    atividade = models.ForeignKey(Atividade, on_delete=models.CASCADE, related_name="submissoes")
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="submissoes")
    autor_aluno = models.ForeignKey(
        Aluno,
        on_delete=models.SET_NULL,
        null=True,
        related_name="submissoes_enviadas",
    )
    nota_atribuida = models.FloatField(null=True, blank=True)
    enviado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "submissoes"
        constraints = [
            models.UniqueConstraint(fields=["atividade", "projeto"], name="uniq_submissao_atividade_projeto"),
        ]

    def __str__(self) -> str:
        return f"Submissão {self.projeto.nome} -> {self.atividade.nome}"


class RespostaQuestao(models.Model):
    submissao = models.ForeignKey(Submissao, on_delete=models.CASCADE, related_name="respostas")
    questao = models.ForeignKey(Questao, on_delete=models.CASCADE, related_name="respostas")
    texto = models.TextField(blank=True, default="")
    arquivo = models.FileField(upload_to="respostas_anexos/", null=True, blank=True)
    nome_arquivo_original = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        db_table = "respostas_questao"
        constraints = [
            models.UniqueConstraint(fields=["submissao", "questao"], name="uniq_resposta_submissao_questao"),
        ]

    @property
    def extensao(self) -> str:
        nome = self.nome_arquivo_original or (self.arquivo.name if self.arquivo else "")
        return nome.rsplit(".", 1)[-1].lower() if "." in nome else ""

    @property
    def eh_imagem(self) -> bool:
        return self.extensao in {"png", "jpg", "jpeg", "gif", "webp"}

    @property
    def eh_pdf(self) -> bool:
        return self.extensao == "pdf"


class RegistroNota(models.Model):
    atividade = models.ForeignKey(Atividade, on_delete=models.CASCADE, related_name="registros_notas")
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, related_name="registros_notas")
    aluno = models.ForeignKey(Aluno, on_delete=models.CASCADE, related_name="registros_notas")
    nota = models.FloatField()
    registrado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "repositorio_notas"
        ordering = ["-registrado_em", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["atividade", "projeto", "aluno"],
                name="uniq_nota_atividade_projeto_aluno",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.aluno} | {self.atividade.nome} ({self.projeto.nome}): {self.nota}"


class Banca(models.Model):
    ACEITE_CHOICES = [
        (StatusAceiteBanca.PENDENTE.value, "Pendente"),
        (StatusAceiteBanca.ACEITO.value, "Aceito"),
        (StatusAceiteBanca.RECUSADO.value, "Recusado"),
    ]

    projeto = models.OneToOneField(Projeto, on_delete=models.CASCADE, related_name="banca")
    data_defesa = models.DateField()
    orientador = models.ForeignKey(
        Professor,
        on_delete=models.CASCADE,
        related_name="bancas_como_orientador",
    )
    convidado_1 = models.ForeignKey(
        Professor,
        on_delete=models.CASCADE,
        related_name="bancas_como_convidado_1",
    )
    convidado_2 = models.ForeignKey(
        Professor,
        on_delete=models.CASCADE,
        related_name="bancas_como_convidado_2",
    )
    aceite_1 = models.CharField(
        max_length=20,
        choices=ACEITE_CHOICES,
        default=StatusAceiteBanca.PENDENTE.value,
    )
    aceite_2 = models.CharField(
        max_length=20,
        choices=ACEITE_CHOICES,
        default=StatusAceiteBanca.PENDENTE.value,
    )
    nota_orientador = models.FloatField(null=True, blank=True)
    nota_convidado_1 = models.FloatField(null=True, blank=True)
    nota_convidado_2 = models.FloatField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "bancas"

    @property
    def nota_final_banca(self) -> float | None:
        return rules.calcular_nota_final_banca(
            self.nota_orientador,
            self.nota_convidado_1,
            self.nota_convidado_2,
        )




