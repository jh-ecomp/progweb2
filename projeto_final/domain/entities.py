from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


CURSOS_DISPONIVEIS: tuple[str, ...] = (
    "Análise e Desenvolvimento de Sistemas (ADS)",
    "Processos Gerenciais (PG)",
    "Licenciatura em Física",
    "Licenciatura em Química",
    "Engenharia Civil",
)


class PapelUsuario(StrEnum):
    ALUNO = "ALUNO"
    PROFESSOR = "PROFESSOR"


class TurnoTurma(StrEnum):
    MATUTINO = "MATUTINO"
    VESPERTINO = "VESPERTINO"
    NOTURNO = "NOTURNO"
    INTEGRAL = "INTEGRAL"


class StatusProjeto(StrEnum):
    ATIVO = "ATIVO"
    ARQUIVADO = "ARQUIVADO"


class StatusInscricao(StrEnum):
    PENDENTE = "PENDENTE"
    ACEITA = "ACEITA"
    RECUSADA = "RECUSADA"
    EXPIRADA = "EXPIRADA"
    DESINSCRITO = "DESINSCRITO"


class TipoRespostaQuestao(StrEnum):
    TEXTO = "TEXTO"
    ANEXO = "ANEXO"
    MISTO = "MISTO"


class StatusAceiteBanca(StrEnum):
    PENDENTE = "PENDENTE"
    ACEITO = "ACEITO"
    RECUSADO = "RECUSADO"


@dataclass(frozen=True)
class MembroInscrito:
    aluno_id: int
    criado_em: datetime


@dataclass(frozen=True)
class ItemNotaPeso:
    nota: float
    peso: float
