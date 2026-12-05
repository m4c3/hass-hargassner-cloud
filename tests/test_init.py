from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import update_coordinator

from custom_components.hargassner_cloud import (
    _create_client_credentials_issue,
    async_remove_entry,
    async_setup_entry,
)
from custom_components.hargassner_cloud.api import HargassnerMaintenanceError


def test_maintenance_uses_unreachable_error_when_available() -> None:
    entry = MagicMock()
    entry.data = {"username": "test", "password": "test", "installation": "test"}
    entry.options = {}
    error = HargassnerMaintenanceError("Scheduled maintenance")

    async def first_refresh() -> None:
        await coordinator.call_args.kwargs["update_method"]()

    with (
        patch("custom_components.hargassner_cloud.HargassnerHub") as hub,
        patch(
            "custom_components.hargassner_cloud.DataUpdateCoordinator"
        ) as coordinator,
        patch("custom_components.hargassner_cloud.ir.async_create_issue") as issue,
    ):
        hub.return_value.async_fetch = AsyncMock(side_effect=error)
        coordinator.return_value.async_config_entry_first_refresh = first_refresh
        expected = getattr(
            update_coordinator,
            "UpdateFailedUnreachable",
            update_coordinator.UpdateFailed,
        )
        with pytest.raises(expected) as raised:
            asyncio.run(async_setup_entry(MagicMock(), entry))
    assert type(raised.value) is expected
    assert raised.value.__cause__ is error
    issue.assert_not_called()


@pytest.mark.parametrize("entry_id", ["entry-1", "entry-2"])
def test_removing_entry_cleans_up_legacy_credential_issue(entry_id: str) -> None:
    hass = MagicMock()
    entry = cast(ConfigEntry, SimpleNamespace(entry_id=entry_id))
    with patch(
        "custom_components.hargassner_cloud.ir.async_delete_issue"
    ) as delete_issue:
        asyncio.run(async_remove_entry(hass, entry))
    delete_issue.assert_called_once_with(
        hass, "hargassner_cloud", f"client_credentials_{entry_id}"
    )


def test_client_credentials_issue_is_linked_when_supported() -> None:
    hass = MagicMock()
    entry = cast(ConfigEntry, SimpleNamespace(entry_id="entry-1"))
    signature = SimpleNamespace(parameters={"config_entry_id": object()})

    with (
        patch(
            "custom_components.hargassner_cloud.inspect.signature",
            return_value=signature,
        ),
        patch(
            "custom_components.hargassner_cloud.ir.async_create_issue"
        ) as create_issue,
    ):
        _create_client_credentials_issue(hass, entry)

    assert create_issue.call_args.kwargs["config_entry_id"] == "entry-1"


def test_client_credentials_issue_stays_compatible_without_linking_support() -> None:
    hass = MagicMock()
    entry = cast(ConfigEntry, SimpleNamespace(entry_id="entry-1"))
    signature = SimpleNamespace(parameters={})

    with (
        patch(
            "custom_components.hargassner_cloud.inspect.signature",
            return_value=signature,
        ),
        patch(
            "custom_components.hargassner_cloud.ir.async_create_issue"
        ) as create_issue,
    ):
        _create_client_credentials_issue(hass, entry)

    assert "config_entry_id" not in create_issue.call_args.kwargs
