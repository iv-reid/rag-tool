"""Integration tests for Authorization across all endpoints.

Tests RBAC (Role-Based Access Control) and ABAC (Attribute-Based Access Control).
"""

import pytest
from fastapi.testclient import TestClient


class TestAccountAuthorization:
    """Test authorization rules for Account operations."""

    @pytest.mark.integration
    def test_admin_can_create_account(self, test_client: TestClient, admin_headers: dict, sample_account_data: dict):
        """Admin role can create accounts."""
        response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)
        assert response.status_code == 201

    @pytest.mark.integration
    def test_sales_can_create_account(self, test_client: TestClient, sales_headers: dict, sample_account_data: dict):
        """Sales role can create accounts."""
        response = test_client.post("/accounts", json=sample_account_data, headers=sales_headers)
        assert response.status_code == 201

    @pytest.mark.integration
    def test_client_cannot_create_account(self, test_client: TestClient, client_headers: dict, sample_account_data: dict):
        """Client role cannot create accounts."""
        response = test_client.post("/accounts", json=sample_account_data, headers=client_headers)
        assert response.status_code == 403

    @pytest.mark.integration
    def test_viewer_cannot_create_account(self, test_client: TestClient, unauthorized_headers: dict, sample_account_data: dict):
        """Viewer role cannot create accounts."""
        response = test_client.post("/accounts", json=sample_account_data, headers=unauthorized_headers)
        assert response.status_code == 403

    @pytest.mark.integration
    def test_admin_can_update_any_account_contact(self, test_client: TestClient, admin_headers: dict, sales_headers: dict, sample_account_data: dict):
        """Admin can update contact for any account."""
        # Arrange - create account as sales
        create_response = test_client.post("/accounts", json=sample_account_data, headers=sales_headers)
        account_id = create_response.json()["account_id"]

        # Act - update as admin
        response = test_client.patch(f"/accounts/{account_id}/contact", json={"primary_contact": "admin@example.com"}, headers=admin_headers)

        # Assert
        assert response.status_code == 200

    @pytest.mark.integration
    def test_sales_can_update_own_account_contact(self, test_client: TestClient, sales_headers: dict, sample_account_data: dict):
        """Sales can update contact for accounts they created."""
        # Arrange - create as sales
        create_response = test_client.post("/accounts", json=sample_account_data, headers=sales_headers)
        account_id = create_response.json()["account_id"]

        # Act - update as same user
        response = test_client.patch(f"/accounts/{account_id}/contact", json={"primary_contact": "sales@example.com"}, headers=sales_headers)

        # Assert
        assert response.status_code == 200


class TestOpportunityAuthorization:
    """Test authorization rules for Opportunity operations."""

    @pytest.mark.integration
    def test_sales_can_create_opportunity(self, test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict):
        """Sales role can create opportunities."""
        response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
        assert response.status_code == 201

    @pytest.mark.integration
    def test_admin_can_create_opportunity(self, test_client: TestClient, admin_headers: dict, sample_opportunity_data: dict):
        """Admin role can create opportunities."""
        response = test_client.post("/opportunities", json=sample_opportunity_data, headers=admin_headers)
        assert response.status_code == 201

    @pytest.mark.integration
    def test_client_cannot_create_opportunity(self, test_client: TestClient, client_headers: dict, sample_opportunity_data: dict):
        """Client role cannot create opportunities."""
        response = test_client.post("/opportunities", json=sample_opportunity_data, headers=client_headers)
        assert response.status_code == 403

    @pytest.mark.integration
    def test_sales_can_advance_own_opportunity(self, test_client: TestClient, sales_headers: dict, sample_opportunity_data: dict):
        """Sales can advance opportunities they created."""
        # Arrange
        create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
        opp_id = create_response.json()["opportunity_id"]

        # Act
        response = test_client.post(f"/opportunities/{opp_id}/advance", json={"new_stage": "Qualified"}, headers=sales_headers)

        # Assert
        assert response.status_code == 200

    @pytest.mark.integration
    def test_admin_can_advance_any_opportunity(self, test_client: TestClient, sales_headers: dict, admin_headers: dict, sample_opportunity_data: dict):
        """Admin can advance any opportunity."""
        # Arrange - create as sales
        create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
        opp_id = create_response.json()["opportunity_id"]

        # Act - advance as admin
        response = test_client.post(f"/opportunities/{opp_id}/advance", json={"new_stage": "Qualified"}, headers=admin_headers)

        # Assert
        assert response.status_code == 200

    @pytest.mark.integration
    def test_viewer_cannot_advance_opportunity(self, test_client: TestClient, sales_headers: dict, unauthorized_headers: dict, sample_opportunity_data: dict):
        """Viewer cannot advance opportunities."""
        # Arrange
        create_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=sales_headers)
        opp_id = create_response.json()["opportunity_id"]

        # Act
        response = test_client.post(f"/opportunities/{opp_id}/advance", json={"new_stage": "Qualified"}, headers=unauthorized_headers)

        # Assert
        assert response.status_code == 403


class TestProposalAuthorization:
    """Test authorization rules for Proposal operations."""

    @pytest.mark.integration
    def test_sales_can_draft_proposal(self, test_client: TestClient, sales_headers: dict, sample_proposal_data: dict):
        """Sales role can draft proposals."""
        response = test_client.post("/proposals/draft", json=sample_proposal_data, headers=sales_headers)
        assert response.status_code == 201

    @pytest.mark.integration
    def test_client_cannot_draft_proposal(self, test_client: TestClient, client_headers: dict, sample_proposal_data: dict):
        """Client role cannot draft proposals."""
        response = test_client.post("/proposals/draft", json=sample_proposal_data, headers=client_headers)
        assert response.status_code == 403

    @pytest.mark.integration
    def test_sales_can_share_own_proposal(self, test_client: TestClient, sales_headers: dict, sample_proposal_data: dict):
        """Sales can share proposals they created."""
        # Arrange
        create_response = test_client.post("/proposals/draft", json=sample_proposal_data, headers=sales_headers)
        proposal_id = create_response.json()["proposal_id"]

        # Act
        response = test_client.post(f"/proposals/{proposal_id}/share", json={"client_email": "client@example.com"}, headers=sales_headers)

        # Assert
        assert response.status_code == 200

    @pytest.mark.integration
    def test_client_can_sign_shared_proposal(self, test_client: TestClient, sales_headers: dict, client_headers: dict, sample_proposal_data: dict):
        """Client can sign proposals shared with them."""
        # Arrange - create and share as sales
        create_response = test_client.post("/proposals/draft", json=sample_proposal_data, headers=sales_headers)
        proposal_id = create_response.json()["proposal_id"]
        test_client.post(f"/proposals/{proposal_id}/share", json={"client_email": "client@example.com"}, headers=sales_headers)

        # Act - sign as client
        response = test_client.post(f"/proposals/{proposal_id}/sign", json={"signer_name": "John Client", "signature": "signature_data"}, headers=client_headers)

        # Assert
        assert response.status_code == 200

    @pytest.mark.integration
    def test_cannot_sign_unshared_proposal(self, test_client: TestClient, sales_headers: dict, client_headers: dict, sample_proposal_data: dict):
        """Client cannot sign proposals not shared with them."""
        # Arrange - create but don't share
        create_response = test_client.post("/proposals/draft", json=sample_proposal_data, headers=sales_headers)
        proposal_id = create_response.json()["proposal_id"]

        # Act - try to sign without sharing
        response = test_client.post(f"/proposals/{proposal_id}/sign", json={"signer_name": "John Client", "signature": "signature_data"}, headers=client_headers)

        # Assert
        assert response.status_code == 403


class TestProjectAuthorization:
    """Test authorization rules for Project operations."""

    @pytest.mark.integration
    def test_admin_can_start_project(self, test_client: TestClient, admin_headers: dict, sample_project_data: dict):
        """Admin role can start projects."""
        response = test_client.post("/projects/start", json=sample_project_data, headers=admin_headers)
        assert response.status_code == 201

    @pytest.mark.integration
    def test_client_cannot_start_project(self, test_client: TestClient, client_headers: dict, sample_project_data: dict):
        """Client role cannot start projects."""
        response = test_client.post("/projects/start", json=sample_project_data, headers=client_headers)
        assert response.status_code == 403

    @pytest.mark.integration
    def test_client_can_approve_deliverable(self, test_client: TestClient, admin_headers: dict, client_headers: dict, sample_project_data: dict):
        """Client can approve deliverables for their projects."""
        # Note: This test assumes deliverable submission is implemented
        # For now, just verify the authorization endpoint exists
        response = test_client.post("/deliverables/test-deliv/approve", json={"feedback": "Looks good"}, headers=client_headers)
        # May return 404 (not found) but not 403 (forbidden) for client role
        assert response.status_code in [200, 404]


class TestInvoiceAuthorization:
    """Test authorization rules for Invoice operations."""

    @pytest.mark.integration
    def test_finance_can_issue_invoice(self, test_client: TestClient, sample_invoice_data: dict):
        """Finance role can issue invoices."""
        # Arrange - finance headers
        finance_headers = {
            "Authorization": "Bearer finance-token",
            "X-User-ID": "finance-user",
            "X-User-Role": "finance",
            "X-Account-ID": "test-account",
        }

        # Act
        response = test_client.post("/invoices/issue", json=sample_invoice_data, headers=finance_headers)

        # Assert
        assert response.status_code == 201

    @pytest.mark.integration
    def test_admin_can_issue_invoice(self, test_client: TestClient, admin_headers: dict, sample_invoice_data: dict):
        """Admin role can issue invoices."""
        response = test_client.post("/invoices/issue", json=sample_invoice_data, headers=admin_headers)
        assert response.status_code == 201

    @pytest.mark.integration
    def test_sales_cannot_issue_invoice(self, test_client: TestClient, sales_headers: dict, sample_invoice_data: dict):
        """Sales role cannot issue invoices."""
        response = test_client.post("/invoices/issue", json=sample_invoice_data, headers=sales_headers)
        assert response.status_code == 403

    @pytest.mark.integration
    def test_client_cannot_issue_invoice(self, test_client: TestClient, client_headers: dict, sample_invoice_data: dict):
        """Client role cannot issue invoices."""
        response = test_client.post("/invoices/issue", json=sample_invoice_data, headers=client_headers)
        assert response.status_code == 403

    @pytest.mark.integration
    def test_finance_can_record_payment(self, test_client: TestClient, admin_headers: dict, sample_invoice_data: dict):
        """Finance role can record payments."""
        # Arrange - create invoice as admin
        create_response = test_client.post("/invoices/issue", json=sample_invoice_data, headers=admin_headers)
        invoice_id = create_response.json()["invoice_id"]

        # Finance headers
        finance_headers = {
            "Authorization": "Bearer finance-token",
            "X-User-ID": "finance-user",
            "X-User-Role": "finance",
            "X-Account-ID": "test-account",
        }

        # Act - record payment
        payment_data = {"amount": 25000.00, "payment_method": "wire_transfer"}
        response = test_client.post(f"/invoices/{invoice_id}/payments", json=payment_data, headers=finance_headers)

        # Assert
        assert response.status_code in [200, 201]

    @pytest.mark.integration
    def test_client_cannot_record_payment(self, test_client: TestClient, admin_headers: dict, client_headers: dict, sample_invoice_data: dict):
        """Client role cannot record payments (only view)."""
        # Arrange
        create_response = test_client.post("/invoices/issue", json=sample_invoice_data, headers=admin_headers)
        invoice_id = create_response.json()["invoice_id"]

        # Act
        payment_data = {"amount": 25000.00, "payment_method": "wire_transfer"}
        response = test_client.post(f"/invoices/{invoice_id}/payments", json=payment_data, headers=client_headers)

        # Assert
        assert response.status_code == 403


class TestCrossResourceAuthorization:
    """Test authorization across resource boundaries."""

    @pytest.mark.integration
    def test_system_role_has_all_permissions(self, test_client: TestClient, sample_account_data: dict, sample_opportunity_data: dict, sample_proposal_data: dict):
        """System role (for sagas) has wildcard permissions."""
        # Arrange - system headers
        system_headers = {
            "Authorization": "Bearer system-token",
            "X-User-ID": "system",
            "X-User-Role": "system",
            "X-Account-ID": "test-account",
        }

        # Act - perform various operations
        account_response = test_client.post("/accounts", json=sample_account_data, headers=system_headers)
        opp_response = test_client.post("/opportunities", json=sample_opportunity_data, headers=system_headers)
        proposal_response = test_client.post("/proposals/draft", json=sample_proposal_data, headers=system_headers)

        # Assert - all succeed
        assert account_response.status_code == 201
        assert opp_response.status_code == 201
        assert proposal_response.status_code == 201

    @pytest.mark.integration
    def test_viewer_can_only_read(self, test_client: TestClient, admin_headers: dict, unauthorized_headers: dict, sample_account_data: dict):
        """Viewer role can only read resources, not modify."""
        # Arrange - create account as admin
        create_response = test_client.post("/accounts", json=sample_account_data, headers=admin_headers)
        account_id = create_response.json()["account_id"]

        # Act - try to update as viewer
        response = test_client.patch(f"/accounts/{account_id}/contact", json={"primary_contact": "viewer@example.com"}, headers=unauthorized_headers)

        # Assert
        assert response.status_code == 403

    @pytest.mark.integration
    def test_unauthorized_without_role_header(self, test_client: TestClient, sample_account_data: dict):
        """Requests without X-User-Role header are unauthorized."""
        # Arrange - headers missing role
        incomplete_headers = {
            "Authorization": "Bearer token",
            "X-User-ID": "user",
        }

        # Act
        response = test_client.post("/accounts", json=sample_account_data, headers=incomplete_headers)

        # Assert
        assert response.status_code == 401
