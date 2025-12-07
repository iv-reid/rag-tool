"""RBAC unit tests covering role-to-permission mappings."""

from __future__ import annotations

from libs.auth.rbac import Permission, Role, get_permissions_for_role, has_permission, has_role


def test_admin_has_all_permissions():
    assert has_role(Role.ADMIN.value, Role.ADMIN)
    assert has_permission(Role.ADMIN.value, Permission.ACCOUNT_CREATE)
    assert has_permission(Role.ADMIN.value, Permission.DELIVERABLE_APPROVE)


def test_sales_role_permissions():
    assert has_role("sales", Role.SALES)
    assert has_permission("sales", Permission.OPPORTUNITY_CREATE)
    assert has_permission("sales", Permission.PROPOSAL_SHARE)
    assert not has_permission("sales", Permission.DELIVERABLE_APPROVE)


def test_client_role_permissions():
    assert has_role("client", Role.CLIENT)
    assert has_permission("client", Permission.PROPOSAL_SIGN)
    assert has_permission("client", Permission.DELIVERABLE_APPROVE)
    assert not has_permission("client", Permission.PROPOSAL_CREATE)


def test_unknown_role_has_no_permissions():
    assert not has_role("unknown", Role.SALES)
    assert not has_permission("unknown", Permission.ACCOUNT_READ)


def test_get_permissions_for_role_returns_expected_set():
    perms = get_permissions_for_role(Role.FINANCE)
    assert Permission.INVOICE_RECORD_PAYMENT in perms
    assert Permission.PROJECT_READ in perms
    assert Permission.PROPOSAL_CREATE not in perms
