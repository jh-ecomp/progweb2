from django.http import HttpResponse
from django.urls import path

from presentation.views import (
    atividade_views,
    auth_views,
    banca_views,
    nota_views,
    projeto_views,
    turma_views,
)


def healthcheck(request):
    return HttpResponse("ok")


urlpatterns = [
    path("health/", healthcheck, name="healthcheck"),
    path("", auth_views.home_view, name="home"),
    path("login/", auth_views.login_view, name="login"),
    path("logout/", auth_views.logout_view, name="logout"),
    path("cadastro/aluno/", auth_views.cadastro_aluno_view, name="cadastro_aluno"),
    path("cadastro/professor/", auth_views.cadastro_professor_view, name="cadastro_professor"),
    path("perfil/", auth_views.perfil_view, name="perfil"),
    path("notificacoes/ler/", auth_views.ler_notificacoes_view, name="ler_notificacoes"),
    path("notificacoes/<int:notificacao_id>/abrir/", auth_views.abrir_notificacao_view, name="abrir_notificacao"),
    # Turmas
    path("turmas/", turma_views.turmas_lista_view, name="turmas_lista"),
    path("turmas/nova/", turma_views.criar_turma_view, name="criar_turma"),
    path("turmas/<int:turma_id>/", turma_views.turma_detalhe_view, name="turma_detalhe"),
    path("turmas/<int:turma_id>/matricular/", turma_views.matricular_turma_view, name="matricular_turma"),
    path("turmas/<int:turma_id>/encerrar/", turma_views.encerrar_turma_view, name="encerrar_turma"),
    # Projetos
    path("turmas/<int:turma_id>/projetos/novo/", projeto_views.criar_projeto_view, name="criar_projeto"),
    path("projetos/", projeto_views.projetos_lista_view, name="projetos_lista"),
    path("projetos/arquivados/", projeto_views.projetos_arquivados_view, name="projetos_arquivados"),
    path("projetos/<int:projeto_id>/", projeto_views.projeto_detalhe_view, name="projeto_detalhe"),
    path("projetos/<int:projeto_id>/inscrever/", projeto_views.solicitar_inscricao_view, name="solicitar_inscricao"),
    path("projetos/inscricoes/<int:inscricao_id>/aceitar/", projeto_views.aceitar_inscricao_view, name="aceitar_inscricao"),
    path("projetos/inscricoes/<int:inscricao_id>/recusar/", projeto_views.recusar_inscricao_view, name="recusar_inscricao"),
    path("projetos/<int:projeto_id>/sair/", projeto_views.desinscrever_projeto_view, name="desinscrever_projeto"),
    path("projetos/<int:projeto_id>/remover/<int:aluno_id>/", projeto_views.remover_membro_view, name="remover_membro"),
    path("projetos/<int:projeto_id>/transferir-lideranca/", projeto_views.transferir_lideranca_view, name="transferir_lideranca"),
    path("projetos/<int:projeto_id>/orientar/", projeto_views.inscrever_orientador_view, name="inscrever_orientador"),
    path("projetos/<int:projeto_id>/delegar-lider/", projeto_views.delegar_lider_view, name="delegar_lider"),
    # Atividades e Modelos
    path("turmas/<int:turma_id>/atividades/nova/", atividade_views.criar_atividade_form_view, name="criar_atividade_form"),
    path("atividades/modelos/", atividade_views.modelos_lista_view, name="modelos_lista"),
    path("atividades/modelos/<int:modelo_id>/reaproveitar/", atividade_views.reaproveitar_modelo_view, name="reaproveitar_modelo"),
    path("atividades/<int:atividade_id>/", atividade_views.atividade_detalhe_view, name="atividade_detalhe"),
    path("atividades/<int:atividade_id>/submeter/", atividade_views.submeter_atividade_view, name="submeter_atividade"),
    # Notas e Fechamento
    path("submissoes/<int:submissao_id>/avaliar/", nota_views.avaliar_submissao_view, name="avaliar_submissao"),
    path("turmas/<int:turma_id>/fechamento/", nota_views.fechamento_turma_view, name="fechamento_turma"),
    path("notas/meu-boletim/", nota_views.meu_boletim_view, name="meu_boletim"),
    # Bancas de Defesa
    path("projetos/<int:projeto_id>/texto/", banca_views.enviar_texto_projeto_view, name="enviar_texto_projeto"),
    path("projetos/<int:projeto_id>/banca/agendar/", banca_views.agendar_banca_view, name="agendar_banca"),
    path("bancas/", banca_views.minhas_bancas_view, name="minhas_bancas"),
    path("bancas/<int:banca_id>/responder/", banca_views.responder_convite_banca_view, name="responder_convite_banca"),
    path("bancas/<int:banca_id>/nota/", banca_views.lancar_nota_banca_view, name="lancar_nota_banca"),
]
