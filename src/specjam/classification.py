"""Deterministic proportional effort classification."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Classification:
    level: str
    flow: str
    reason: str

    def to_dict(self) -> dict[str, str]:
        return {"level": self.level, "flow": self.flow, "reason": self.reason}


def classify_request(text: str, *, ambiguous: bool = False, critical: bool = False) -> Classification:
    """Classify depth, not permission to modify a repository."""
    import re
    normalized = text.strip().lower()
    if not normalized:
        return Classification("L3", "discovery", "empty requests require discovery")
    risk = r"\b(security|payment|migration|breaking|production|segurança|pagamentos?|migração|produção)\b"
    if ambiguous or critical or re.search(risk, normalized):
        return Classification("L3", "discovery", "ambiguous or critical work requires discovery before delivery")
    mutation = r"\b(add|change|fix|rename|update|implement|remove|delete|create|refactor|modify|replace|edit|write|build|deploy|corrigir|corrija|correção|alterar|altere|adicionar|adicione|atualizar|atualize|implementar|implemente|remover|remova|criar|crie|refatorar|editar|ajustar|ajuste|renomear|renomeie|excluir|publicar|faça|faz|fazer|modificar)\b"
    lookup = r"^(what is|what are|how does|how do i|how to|lookup|look up|explain|compare|quantos|qual é|quais são|o que é|como funciona|explique|compare)\b"
    if re.match(lookup, normalized) and not re.search(mutation, normalized):
        return Classification("L0", "daily", "read-only lookup or explanation; no implementation")
    small = r"\b(rename|typo|readme|format|small|minor|documentation|documentação|pequen[oa]|ortografia|renomear|renomeie)\b"
    if re.search(small, normalized):
        return Classification("L1", "delivery", "bounded change uses the same Delivery gates with proportional depth")
    return Classification("L2", "delivery", "implementation or uncertain intent uses Delivery gates")
