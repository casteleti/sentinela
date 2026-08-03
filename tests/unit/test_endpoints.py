"""Teste de regressao do bug #6 (Docs/19 secao 3): `FIELDS_ACCOUNT` pedia o campo
`business`, que exige a permissao `business_management` -- o token do MVP so tem
`ads_read` por escolha deliberada (doc 07 §7.2, "testar sem business_management
primeiro"). Isso fazia `get_account_overview` falhar sempre, com qualquer token
que respeitasse o escopo minimo do projeto. Confirmado ao vivo contra a API real
em 2026-08-01 (erro #100 da Graph API); o campo nunca foi consumido em lugar
nenhum de normalize.py/analysis, entao a remocao nao perde nada.
"""
from meta.endpoints import FIELDS_ACCOUNT


def test_fields_account_never_requests_business_management_only_fields():
    # 'business' exige business_management -- nunca deve voltar para FIELDS_ACCOUNT
    # enquanto o projeto continuar com o principio de menor privilegio (doc 07 §7.2)
    campos = FIELDS_ACCOUNT.split(",")
    assert "business" not in campos


def test_fields_account_still_has_the_fields_actually_used():
    # a remocao do bug #6 nao deveria ter tirado nada que o codigo realmente usa
    # (ver src/mcp_server/tools_read.py::get_account_overview, e os checks BUD-04
    # em src/analysis/anomalies.py::check_bud04_pacing, que consomem spend_cap/amount_spent)
    campos = set(FIELDS_ACCOUNT.split(","))
    assert {"name", "account_status", "currency", "timezone_name", "spend_cap", "amount_spent"} <= campos
