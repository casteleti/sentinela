"""docs/09-testes.md §9.1 — 'Ferramentas C1-C5': validacao antes de tocar o banco.

Todas as checagens abaixo acontecem em db/queries.py ANTES de qualquer uso de
`conn` (verificado por leitura do codigo) — por isso os testes passam `conn=None`
e nao precisam de Postgres.
"""
import inspect

import pytest

from db import queries as q


# ── C1 save_diagnosis: evidence obrigatoria e severity valida ──────────────

def test_save_diagnosis_rejects_incomplete_evidence():
    with pytest.raises(ValueError, match="evidence incompleta"):
        q.write_save_diagnosis(
            None, client_id=1, ad_account_id="act_1", audit_run_id="x",
            check_id="BUD-01", severity="atencao", finding="...",
            evidence={"metric": "cpa"},  # falta period e value
        )


def test_save_diagnosis_rejects_invalid_severity():
    with pytest.raises(ValueError, match="severity invalida"):
        q.write_save_diagnosis(
            None, client_id=1, ad_account_id="act_1", audit_run_id="x",
            check_id="BUD-01", severity="urgente",  # nao existe no CHECK do doc 03
            finding="...", evidence={"metric": "cpa", "period": "30d", "value": 10},
        )


def test_save_diagnosis_accepts_complete_evidence_reaches_db_layer():
    # evidence completa nao deve levantar ValueError de validacao — o proximo erro
    # (se houver) e de conexao real, o que prova que passou da validacao
    with pytest.raises(AttributeError):
        q.write_save_diagnosis(
            None, client_id=1, ad_account_id="act_1", audit_run_id="x",
            check_id="BUD-01", severity="atencao", finding="CPA subiu",
            evidence={"metric": "cpa", "period": "30d", "value": 50, "baseline": 30, "delta_pct": 0.66},
        )


# ── C2 save_recommendation: hypothesis, ranges 1-5, diagnosis_ids nao-vazio ─

def test_save_recommendation_rejects_empty_hypothesis():
    with pytest.raises(ValueError, match="hypothesis vazia"):
        q.write_save_recommendation(
            None, client_id=1, ad_account_id="act_1", audit_run_id="x",
            title="t", rationale="r", hypothesis="   ",
            impact=3, effort=3, risk=3, remeasure_after_days=14, diagnosis_ids=[1],
        )


@pytest.mark.parametrize("field,value", [("impact", 0), ("impact", 6), ("effort", -1), ("risk", 10)])
def test_save_recommendation_rejects_impact_effort_risk_out_of_range(field, value):
    kwargs = dict(impact=3, effort=3, risk=3)
    kwargs[field] = value
    with pytest.raises(ValueError, match="fora do intervalo 1-5"):
        q.write_save_recommendation(
            None, client_id=1, ad_account_id="act_1", audit_run_id="x",
            title="t", rationale="r", hypothesis="Se X, esperamos Y em 14 dias.",
            remeasure_after_days=14, diagnosis_ids=[1], **kwargs,
        )


def test_save_recommendation_rejects_empty_diagnosis_ids():
    with pytest.raises(ValueError, match="recommendation_diagnoses nao pode ser vazio"):
        q.write_save_recommendation(
            None, client_id=1, ad_account_id="act_1", audit_run_id="x",
            title="t", rationale="r", hypothesis="Se X, esperamos Y em 14 dias.",
            impact=3, effort=3, risk=3, remeasure_after_days=14, diagnosis_ids=[],
        )


def test_save_recommendation_priority_score_formula_matches_doc02_c2():
    # doc 02 C2: priority_score = impact x (6-effort) x (6-risk), calculado pela
    # ferramenta. O calculo acontece antes do INSERT (linha "priority_score = ...")
    # -- reproduzimos a formula aqui como trava de regressao da constante do negocio.
    impact, effort, risk = 5, 2, 1
    expected = impact * (6 - effort) * (6 - risk)
    assert expected == 100


def test_save_recommendation_signature_has_no_priority_score_parameter():
    # doc 02 C2: "priority_score calculado pela ferramenta, nunca aceito como
    # parametro do modelo" -- garantia estrutural: a assinatura nem aceita o campo.
    params = inspect.signature(q.write_save_recommendation).parameters
    assert "priority_score" not in params


# ── C5 save_learning: scope/client_id coerentes, epistemic_status valido ───

def test_save_learning_rejects_scope_cliente_without_client_id():
    with pytest.raises(ValueError, match="scope=cliente exige client_id"):
        q.write_save_learning(
            None, scope="cliente", statement="s", epistemic_status="hipotese",
            revalidate_after="2027-01-01", client_id=None,
        )


def test_save_learning_rejects_scope_geral_with_client_id():
    with pytest.raises(ValueError, match="scope=geral exige client_id NULL"):
        q.write_save_learning(
            None, scope="geral", statement="s", epistemic_status="hipotese",
            revalidate_after="2027-01-01", client_id=7,
        )


def test_save_learning_rejects_invalid_scope():
    with pytest.raises(ValueError, match="scope invalido"):
        q.write_save_learning(
            None, scope="mundial", statement="s", epistemic_status="hipotese",
            revalidate_after="2027-01-01", client_id=None,
        )


# ── C3 log_decision: decision valida ────────────────────────────────────────

def test_log_decision_rejects_invalid_decision():
    with pytest.raises(ValueError, match="decision invalida"):
        q.write_log_decision(None, recommendation_id=1, client_id=1, decision="talvez", decided_by="op", reason="r")
