from django.db import transaction

from domain import rules
from domain.entities import ItemNotaPeso, StatusInscricao, StatusProjeto
from domain.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from infrastructure import repositories
from infrastructure.models import (
    Atividade,
    InscricaoProjeto,
    MatriculaTurma,
    RegistroNota,
    Submissao,
    Turma,
    Usuario,
)


@transaction.atomic
def avaliar_submissao(
    usuario: Usuario,
    *,
    submissao_id: int,
    nota: float | str,
) -> Submissao:
    """
    RF06.1 / RF06.2 / RF06.3: Professor responsável avalia a submissão do projeto.
    A nota vai para todos os alunos atualmente inscritos naquele projeto e fica
    gravada no repositório de notas (atividade, projeto, aluno, nota), sem
    sobrescrever notas anteriores conquistadas em outro projeto.
    """
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem avaliar submissões.")

    submissao = (
        Submissao.objects.select_related("atividade__turma", "projeto")
        .filter(id=submissao_id)
        .first()
    )
    if submissao is None:
        raise NotFoundError("Submissão não encontrada.")

    atividade = submissao.atividade
    if atividade.turma.professor_responsavel_id != usuario.professor.id:
        raise PermissionDeniedError("Apenas o professor responsável pela turma pode atribuir notas.")

    try:
        nota_float = float(nota)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Informe um valor numérico válido para a nota.") from exc

    nota_validada = rules.validar_nota(nota_float, maximo=atividade.nota_maxima)
    submissao.nota_atribuida = nota_validada
    submissao.save(update_fields=["nota_atribuida"])

    membros_atuais = list(
        InscricaoProjeto.objects.select_related("aluno__usuario").filter(
            projeto=submissao.projeto,
            status=StatusInscricao.ACEITA.value,
        )
    )

    for vinculo in membros_atuais:
        ja_tem_em_outro_projeto = (
            RegistroNota.objects.filter(atividade=atividade, aluno=vinculo.aluno)
            .exclude(projeto=submissao.projeto)
            .exists()
        )
        if ja_tem_em_outro_projeto:
            continue

        RegistroNota.objects.update_or_create(
            atividade=atividade,
            projeto=submissao.projeto,
            aluno=vinculo.aluno,
            defaults={"nota": nota_validada},
        )
        repositories.registrar_notificacao(
            vinculo.aluno.usuario_id,
            f"Nota {nota_validada} lançada na atividade '{atividade.nome}' ({submissao.projeto.nome}).",
            link="/notas/meu-boletim/",
        )

    return submissao


@transaction.atomic
def atualizar_pesos_e_calcular_medias(
    usuario: Usuario,
    *,
    turma_id: int,
    pesos_atividades: dict[int, float | str],
    peso_defesa: float | str,
) -> list[dict]:
    """
    RF06.4: Professor responsável define pesos das atividades e da defesa (banca)
    e calcula a média ponderada final de cada aluno da turma.
    """
    if not usuario.eh_professor:
        raise PermissionDeniedError("Apenas professores podem calcular a média final.")

    turma = Turma.objects.filter(id=turma_id).first()
    if turma is None:
        raise NotFoundError("Turma não encontrada.")
    if turma.professor_responsavel_id != usuario.professor.id:
        raise PermissionDeniedError("Apenas o professor responsável pela turma pode fechar as médias.")

    try:
        peso_defesa_val = float(peso_defesa)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Peso da defesa inválido.") from exc
    if peso_defesa_val <= 0:
        raise ValidationError("Todos os pesos devem ser maiores que zero.")

    atividades = list(Atividade.objects.filter(turma=turma).order_by("data_limite_entrega", "id"))
    for ativ in atividades:
        bruto = pesos_atividades.get(ativ.id, ativ.peso)
        try:
            p_val = float(bruto)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"Peso inválido para a atividade '{ativ.nome}'.") from exc
        if p_val <= 0:
            raise ValidationError("Todos os pesos devem ser maiores que zero.")
        if ativ.peso != p_val:
            ativ.peso = p_val
            ativ.save(update_fields=["peso"])

    if turma.peso_defesa != peso_defesa_val:
        turma.peso_defesa = peso_defesa_val
        turma.save(update_fields=["peso_defesa"])

    return consultar_quadro_notas_turma(turma)


def consultar_quadro_notas_turma(turma: Turma) -> list[dict]:
    atividades = list(Atividade.objects.filter(turma=turma).order_by("data_limite_entrega", "id"))
    matriculas = list(
        MatriculaTurma.objects.filter(turma=turma)
        .select_related("aluno__usuario")
        .order_by("aluno__usuario__nome")
    )

    registros = list(
        RegistroNota.objects.filter(atividade__turma=turma).order_by("registrado_em", "id")
    )
    mapa_notas: dict[tuple[int, int], float] = {}
    for reg in registros:
        mapa_notas.setdefault((reg.aluno_id, reg.atividade_id), reg.nota)

    vinculos_ativos = list(
        InscricaoProjeto.objects.filter(
            projeto__turma=turma,
            projeto__status=StatusProjeto.ATIVO.value,
            status=StatusInscricao.ACEITA.value,
        ).select_related("projeto__banca")
    )
    projeto_por_aluno = {v.aluno_id: v.projeto for v in vinculos_ativos}

    quadro = []
    for mat in matriculas:
        aluno = mat.aluno
        proj = projeto_por_aluno.get(aluno.id)
        banca = getattr(proj, "banca", None) if proj else None
        nota_banca = banca.nota_final_banca if (banca and banca.nota_final_banca is not None) else 0.0

        itens_peso = []
        notas_atividades = []
        for ativ in atividades:
            n = mapa_notas.get((aluno.id, ativ.id), 0.0)
            notas_atividades.append({"atividade": ativ, "nota": n})
            itens_peso.append(ItemNotaPeso(nota=n, peso=ativ.peso))

        itens_peso.append(ItemNotaPeso(nota=nota_banca, peso=turma.peso_defesa))
        media_final = rules.calcular_media_ponderada(itens_peso)

        quadro.append(
            {
                "aluno": aluno,
                "projeto_atual": proj,
                "notas_atividades": notas_atividades,
                "nota_banca": nota_banca,
                "media_final": media_final,
            }
        )
    return quadro
