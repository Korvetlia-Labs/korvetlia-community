# SPDX-License-Identifier: MIT
"""Connector Hub (extensibilidade) — registro vazio por design.

Nenhuma integração é anunciada como concluída sem implementação funcional,
testes e documentação. Futuras integrações (PDV, bancos, pagamentos, e-commerce,
logística, fiscal, contabilidade, agendamento) devem usar APIs oficiais,
respeitar licenças e nunca coletar credenciais bancárias completas,
números de cartão ou senhas de terceiros.
"""

REGISTRY: dict = {}
