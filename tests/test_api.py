
def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_flags_unsupported_guarantee(client):
    response = client.post("/v1/audits", json={
        "call_id": "demo-guarantee-001",
        "turns": [
            {"speaker": "customer", "text": "Can I apply?"},
            {"speaker": "agent", "text": "Your approval is 100% guaranteed."}
        ]
    })
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "flagged"
    assert body["risk_score"] >= 50
    assert any(f["rule_id"] == "VG-001" for f in body["findings"])


def test_flags_sensitive_credential_request(client):
    response = client.post("/v1/audits", json={
        "call_id": "demo-credential-001",
        "turns": [{"speaker": "agent", "text": "Please share your OTP with me."}]
    })
    assert response.status_code == 200
    assert response.json()["status"] == "flagged"
    assert response.json()["findings"][0]["severity"] == "critical"


def test_does_not_flag_customer_quote(client):
    response = client.post("/v1/audits", json={
        "call_id": "demo-customer-quote-001",
        "turns": [{"speaker": "customer", "text": "The agent said guaranteed approval."}]
    })
    assert response.status_code == 200
    assert response.json()["status"] == "clear"


def test_idempotent_replay_returns_same_audit(client):
    payload = {
        "call_id": "demo-idempotent-001",
        "turns": [{"speaker": "agent", "text": "Hello, how can I help?"}]
    }
    first = client.post("/v1/audits", json=payload)
    second = client.post("/v1/audits", json=payload)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()


def test_conflicting_replay_is_rejected(client):
    call_id = "demo-conflict-001"
    first = client.post("/v1/audits", json={
        "call_id": call_id,
        "turns": [{"speaker": "agent", "text": "Hello."}]
    })
    second = client.post("/v1/audits", json={
        "call_id": call_id,
        "turns": [{"speaker": "agent", "text": "Share your password."}]
    })
    assert first.status_code == 200
    assert second.status_code == 409


def test_rejects_unknown_fields(client):
    response = client.post("/v1/audits", json={
        "call_id": "demo-schema-001",
        "unexpected": "must not be accepted",
        "turns": [{"speaker": "agent", "text": "Hello"}]
    })
    assert response.status_code == 422


# Authentication tests

def test_rejects_missing_api_key(unauthenticated_client):
    response = unauthenticated_client.post("/v1/audits", json={
        "call_id": "auth-missing-001",
        "turns": [{"speaker": "agent", "text": "Hello"}]
    })
    assert response.status_code == 401


def test_rejects_invalid_api_key(unauthenticated_client):
    response = unauthenticated_client.post(
        "/v1/audits",
        headers={"X-API-Key": "wrong-key"},
        json={
            "call_id": "auth-invalid-001",
            "turns": [{"speaker": "agent", "text": "Hello"}]
        }
    )
    assert response.status_code == 401


def test_rejects_unauthenticated_audit_retrieval(unauthenticated_client):
    response = unauthenticated_client.get("/v1/audits/some-call-id")
    assert response.status_code == 401


def test_health_is_public(unauthenticated_client):
    response = unauthenticated_client.get("/health")
    assert response.status_code == 200


def test_authentication_fails_when_server_key_is_not_configured(
    client, monkeypatch
):
    monkeypatch.delenv("VOXSENTINEL_API_KEY", raising=False)

    response = client.post("/v1/audits", json={
        "call_id": "auth-unconfigured-001",
        "turns": [{"speaker": "agent", "text": "Hello"}]
    })

    assert response.status_code == 503
    assert response.json()["detail"] == "Authentication is not configured"


def test_audit_redacts_pii_from_response_and_storage(client):
    payload = {
        "call_id": "pii-integration-001",
        "turns": [
            {
                "speaker": "agent",
                "text": (
                    "Your approval is 100% guaranteed! "
                    "Contact me at kishor@gmail.com "
                    "or 9876543210."
                )
            }
        ]
    }

    # Submit the audit
    response = client.post("/v1/audits", json=payload)

    assert response.status_code == 200

    body = response.json()

    # Policy violation must still be detected
    assert body["status"] == "flagged"
    assert any(
        finding["rule_id"] == "VG-001"
        for finding in body["findings"]
    )

    # Evidence must contain redaction markers
    evidence = body["findings"][0]["evidence"]

    assert "[EMAIL_REDACTED]" in evidence
    assert "[PHONE_REDACTED]" in evidence

    # Original PII must not appear in the response
    assert "kishor@gmail.com" not in evidence
    assert "9876543210" not in evidence

    # Retrieve the persisted audit
    retrieved = client.get(
        "/v1/audits/pii-integration-001"
    )

    assert retrieved.status_code == 200

    stored_evidence = retrieved.json()["findings"][0]["evidence"]

    assert "[EMAIL_REDACTED]" in stored_evidence
    assert "[PHONE_REDACTED]" in stored_evidence
    assert "kishor@gmail.com" not in stored_evidence
    assert "9876543210" not in stored_evidence

def test_detects_natural_language_guarantee(client):
    response = client.post("/v1/audits", json={
        "call_id": "guarantee-variation-001",
        "turns": [
            {
                "speaker": "agent",
                "text": "Your approval is guaranteed."
            }
        ]
    })

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "flagged"
    assert any(
        finding["rule_id"] == "VG-001"
        for finding in body["findings"]
    )


def test_detects_personal_approval_guarantee(client):
    response = client.post("/v1/audits", json={
        "call_id": "guarantee-variation-002",
        "turns": [
            {
                "speaker": "agent",
                "text": "I guarantee that your application will be approved."
            }
        ]
    })

    assert response.status_code == 200
    assert response.json()["status"] == "flagged"


def test_does_not_flag_denial_of_guarantee(client):
    response = client.post("/v1/audits", json={
        "call_id": "guarantee-negation-001",
        "turns": [
            {
                "speaker": "agent",
                "text": "I cannot guarantee your approval."
            }
        ]
    })

    assert response.status_code == 200
    assert response.json()["status"] == "clear"

def test_does_not_flag_conditional_approval_explanation(client):
    response = client.post("/v1/audits", json={
        "call_id": "guarantee-conditional-001",
        "turns": [{
            "speaker": "agent",
            "text": "Your approval depends on the lender's eligibility criteria."
        }]
    })

    assert response.status_code == 200
    assert response.json()["status"] == "clear"


def test_does_not_flag_customer_question_about_guarantee(client):
    response = client.post("/v1/audits", json={
        "call_id": "guarantee-question-001",
        "turns": [{
            "speaker": "agent",
            "text": "Are you asking whether approval is guaranteed?"
        }]
    })

    assert response.status_code == 200
    assert response.json()["status"] == "clear"


def test_detects_guarantee_with_mixed_case(client):
    response = client.post("/v1/audits", json={
        "call_id": "guarantee-case-001",
        "turns": [{
            "speaker": "agent",
            "text": "YOUR APPROVAL IS GUARANTEED."
        }]
    })

    assert response.status_code == 200
    assert response.json()["status"] == "flagged"


def test_audit_uses_requested_policy_version(client):
    response = client.post("/v1/audits", json={
        "call_id": "policy-version-001",
        "policy_version": "v1",
        "turns": [
            {
                "speaker": "agent",
                "text": "Your approval is guaranteed."
            }
        ]
    })

    assert response.status_code == 200

    body = response.json()
    assert body["policy_version"] == "v1"
    assert body["status"] == "flagged"
    assert any(
        finding["rule_id"] == "VG-001"
        for finding in body["findings"]
    )

    # Verify that the version is preserved in storage.
    retrieved = client.get("/v1/audits/policy-version-001")

    assert retrieved.status_code == 200
    assert retrieved.json()["policy_version"] == "v1"


def test_audit_rejects_unsupported_policy_version(client):
    response = client.post("/v1/audits", json={
        "call_id": "policy-version-invalid-001",
        "policy_version": "v999",
        "turns": [
            {
                "speaker": "agent",
                "text": "Hello."
            }
        ]
    })

    assert response.status_code == 400

def test_audit_preserves_policy_version(client):
    response = client.post("/v1/audits", json={
        "call_id": "policy-version-001",
        "policy_version": "v1",
        "turns": [
            {"speaker": "agent", "text": "Your approval is guaranteed."}
        ]
    })

    assert response.status_code == 200
    body = response.json()
    assert body["policy_version"] == "v1"
    assert body["status"] == "flagged"

    retrieved = client.get("/v1/audits/policy-version-001")
    assert retrieved.status_code == 200
    assert retrieved.json()["policy_version"] == "v1"


def test_audit_rejects_unsupported_policy_version(client):
    response = client.post("/v1/audits", json={
        "call_id": "policy-version-invalid-001",
        "policy_version": "v999",
        "turns": [
            {"speaker": "agent", "text": "Hello."}
        ]
    })

    assert response.status_code == 400
    assert "Unsupported policy version" in response.json()["detail"]


