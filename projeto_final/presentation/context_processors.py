MAPA_SECAO_ATIVA = {
    "turmas_lista": "turmas",
    "criar_turma": "turmas",
    "turma_detalhe": "turmas",
    "matricular_turma": "turmas",
    "encerrar_turma": "turmas",
    "criar_atividade_form": "turmas",
    "atividade_detalhe": "turmas",
    "submeter_atividade": "turmas",
    "avaliar_submissao": "turmas",
    "fechamento_turma": "turmas",
    "projetos_lista": "projetos",
    "criar_projeto": "projetos",
    "projeto_detalhe": "projetos",
    "solicitar_inscricao": "projetos",
    "aceitar_inscricao": "projetos",
    "recusar_inscricao": "projetos",
    "desinscrever_projeto": "projetos",
    "remover_membro": "projetos",
    "transferir_lideranca": "projetos",
    "inscrever_orientador": "projetos",
    "enviar_texto_projeto": "projetos",
    "projetos_arquivados": "arquivados",
    "delegar_lider": "arquivados",
    "modelos_lista": "modelos",
    "reaproveitar_modelo": "modelos",
    "meu_boletim": "boletim",
    "minhas_bancas": "bancas",
    "agendar_banca": "bancas",
    "responder_convite_banca": "bancas",
    "lancar_nota_banca": "bancas",
    "perfil": "perfil",
}


def layout_context(request) -> dict:
    match = getattr(request, "resolver_match", None)
    url_name = match.url_name if match else ""
    secao_ativa = MAPA_SECAO_ATIVA.get(url_name, "")
    nav_ativo = {secao_ativa: "is-active"} if secao_ativa else {}

    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {
            "notificacoes_recentes": [],
            "notificacoes_nao_lidas": 0,
            "secao_ativa": secao_ativa,
            "nav_ativo": nav_ativo,
        }
    qs = request.user.notificacoes.filter(lida=False)
    return {
        "notificacoes_recentes": list(qs[:10]),
        "notificacoes_nao_lidas": qs.count(),
        "secao_ativa": secao_ativa,
        "nav_ativo": nav_ativo,
    }
