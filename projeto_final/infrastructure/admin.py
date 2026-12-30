from django.contrib import admin

from infrastructure.models import (
    Aluno,
    ArquivoExemploAtividade,
    Atividade,
    Banca,
    InscricaoProjeto,
    MatriculaTurma,
    Notificacao,
    Professor,
    Projeto,
    Questao,
    RegistroNota,
    RespostaQuestao,
    Submissao,
    Turma,
    Usuario,
)


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ("email", "nome", "papel", "is_active", "is_staff")
    list_filter = ("papel", "is_active", "is_staff")
    search_fields = ("email", "nome")


@admin.register(Aluno)
class AlunoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "matricula", "curso")
    list_filter = ("curso",)
    search_fields = ("matricula", "usuario__nome", "usuario__email")


@admin.register(Professor)
class ProfessorAdmin(admin.ModelAdmin):
    list_display = ("usuario", "siap")
    search_fields = ("siap", "usuario__nome", "usuario__email")


@admin.register(Turma)
class TurmaAdmin(admin.ModelAdmin):
    list_display = ("codigo_disciplina", "nome_disciplina", "semestre", "turno", "professor_responsavel", "encerrada")
    list_filter = ("turno", "semestre", "encerrada")
    search_fields = ("codigo_disciplina", "nome_disciplina")


@admin.register(Projeto)
class ProjetoAdmin(admin.ModelAdmin):
    list_display = ("nome", "turma", "lider", "orientador", "status")
    list_filter = ("status", "turma")
    search_fields = ("nome",)


@admin.register(Atividade)
class AtividadeAdmin(admin.ModelAdmin):
    list_display = ("nome", "turma", "data_lancamento", "data_limite_entrega", "nota_maxima", "eh_modelo")
    list_filter = ("eh_modelo", "turma")
    search_fields = ("nome",)


@admin.register(RegistroNota)
class RegistroNotaAdmin(admin.ModelAdmin):
    list_display = ("aluno", "atividade", "projeto", "nota", "registrado_em")
    list_filter = ("atividade__turma",)


@admin.register(Banca)
class BancaAdmin(admin.ModelAdmin):
    list_display = ("projeto", "data_defesa", "orientador", "convidado_1", "aceite_1", "convidado_2", "aceite_2")


admin.site.register(Notificacao)
admin.site.register(MatriculaTurma)
admin.site.register(InscricaoProjeto)
admin.site.register(ArquivoExemploAtividade)
admin.site.register(Questao)
admin.site.register(Submissao)
admin.site.register(RespostaQuestao)
