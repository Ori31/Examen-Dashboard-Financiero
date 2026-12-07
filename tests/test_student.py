"""Pruebas adicionales implementadas por el estudiante para validar
invariantes financieras, seguridad entre empresas e idempotencia.
"""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.store import store

from .conftest import graphql


SERIES_QUERY = """
query Series($accountId: ID!, $fromDate: Date!, $toDate: Date!) {
  accountFinancialSeries(
    accountId: $accountId
    fromDate: $fromDate
    toDate: $toDate
  ) {
    openingBalance
    closingBalance
    points {
      date
      totalIncome
      totalExpense
      net
      balance
    }
  }
}
"""

CREATE_MUTATION = """
mutation Create($input: CreateTransactionInput!) {
  createTransaction(input: $input) {
    id
    accountId
    transactionDate
    transactionType
    amount
    idempotencyKey
  }
}
"""


def test_single_day_period_aggregates_multiple_transactions_and_ignores_future_dates(
    client: TestClient,
) -> None:
    """Un período de un solo día suma múltiples movimientos con decimales exactos
    y excluye movimientos posteriores a toDate.
    """
    graphql(
        client,
        "admin-empresa-a",
        CREATE_MUTATION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-02",
                "transactionType": "INCOME",
                "amount": "75.50",
                "idempotencyKey": "student-fin-income",
            }
        },
    )
    graphql(
        client,
        "admin-empresa-a",
        CREATE_MUTATION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-02",
                "transactionType": "EXPENSE",
                "amount": "25.25",
                "idempotencyKey": "student-fin-expense",
            }
        },
    )
    graphql(
        client,
        "admin-empresa-a",
        CREATE_MUTATION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-03",
                "transactionType": "INCOME",
                "amount": "500.00",
                "idempotencyKey": "student-fin-future",
            }
        },
    )

    payload = graphql(
        client,
        "admin-empresa-a",
        SERIES_QUERY,
        {
            "accountId": "account-a-bank",
            "fromDate": "2026-11-02",
            "toDate": "2026-11-02",
        },
    )
    assert "errors" not in payload
    series = payload["data"]["accountFinancialSeries"]

    # Saldo base (1000.00) + tx-prior (200.00) + tx-1 (300.00) = 1500.00
    assert series["openingBalance"] == "1500.00"
    assert series["closingBalance"] == "1450.25"
    assert series["points"] == [
        {
            "date": "2026-11-02",
            "totalIncome": "75.50",
            "totalExpense": "125.25",
            "net": "-49.75",
            "balance": "1450.25",
        }
    ]

    invalid_period = graphql(
        client,
        "admin-empresa-a",
        SERIES_QUERY,
        {
            "accountId": "account-a-bank",
            "fromDate": "2026-11-07",
            "toDate": "2026-11-01",
        },
    )
    assert invalid_period["data"] is None
    assert invalid_period["errors"][0]["message"] == "El período no es válido"


def test_cross_company_mutation_and_token_without_permissions_are_blocked(
    client: TestClient,
) -> None:
    """Una mutación hacia la cuenta de otra empresa se oculta sin crear filas,
    un usuario sin permisos recibe Permiso insuficiente y un token inválido recibe No autorizado.
    """
    initial_count = len(store.transactions)

    cross_company = graphql(
        client,
        "admin-empresa-a",
        CREATE_MUTATION,
        {
            "input": {
                "accountId": "account-b-private",
                "transactionDate": "2026-11-05",
                "transactionType": "INCOME",
                "amount": "10.00",
                "idempotencyKey": "student-sec-cross-company",
            }
        },
    )
    raw = json.dumps(cross_company, ensure_ascii=False)
    assert cross_company["data"] is None
    assert cross_company["errors"][0]["message"] == "Cuenta no disponible"
    for secret in ("Cuenta privada", "5000.00", "company-b", "account-b-private"):
        assert secret not in raw
    assert len(store.transactions) == initial_count

    without_permissions = graphql(
        client,
        "sin-lectura-empresa-a",
        SERIES_QUERY,
        {
            "accountId": "account-a-bank",
            "fromDate": "2026-11-01",
            "toDate": "2026-11-07",
        },
    )
    assert without_permissions["data"] is None
    assert without_permissions["errors"][0]["message"] == "Permiso insuficiente"

    invalid_token = graphql(
        client,
        "token-invalido",
        SERIES_QUERY,
        {
            "accountId": "account-a-bank",
            "fromDate": "2026-11-01",
            "toDate": "2026-11-07",
        },
    )
    assert invalid_token["data"] is None
    assert invalid_token["errors"][0]["message"] == "No autorizado"


def test_normalized_amount_reuses_id_and_distinct_keys_allow_identical_transactions(
    client: TestClient,
) -> None:
    """Importes equivalentes como Decimal ('40' y '40.00') con la misma llave
    devuelven el mismo identificador, llaves distintas crean filas independientes
    y cambiar el tipo de movimiento con la misma llave es rechazado.
    """
    first = graphql(
        client,
        "admin-empresa-a",
        CREATE_MUTATION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-07",
                "transactionType": "income",
                "amount": "40",
                "idempotencyKey": "student-idem-norm",
            }
        },
    )
    repeated_normalized = graphql(
        client,
        "admin-empresa-a",
        CREATE_MUTATION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-07",
                "transactionType": "INCOME",
                "amount": "40.00",
                "idempotencyKey": "student-idem-norm",
            }
        },
    )
    distinct_key = graphql(
        client,
        "admin-empresa-a",
        CREATE_MUTATION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-07",
                "transactionType": "INCOME",
                "amount": "40.00",
                "idempotencyKey": "student-idem-second",
            }
        },
    )
    conflicting_type = graphql(
        client,
        "admin-empresa-a",
        CREATE_MUTATION,
        {
            "input": {
                "accountId": "account-a-bank",
                "transactionDate": "2026-11-07",
                "transactionType": "EXPENSE",
                "amount": "40.00",
                "idempotencyKey": "student-idem-norm",
            }
        },
    )

    assert "errors" not in first
    assert "errors" not in repeated_normalized
    assert "errors" not in distinct_key
    assert (
        first["data"]["createTransaction"]["id"]
        == repeated_normalized["data"]["createTransaction"]["id"]
    )
    assert (
        first["data"]["createTransaction"]["id"]
        != distinct_key["data"]["createTransaction"]["id"]
    )
    assert conflicting_type["data"] is None
    assert "otros datos" in conflicting_type["errors"][0]["message"].lower()
    assert sum(tx.idempotency_key == "student-idem-norm" for tx in store.transactions) == 1
    assert sum(tx.idempotency_key == "student-idem-second" for tx in store.transactions) == 1
