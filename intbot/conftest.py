import json
from types import SimpleNamespace
from unittest import mock

import pytest
from django.conf import settings
from django.db import connections


@pytest.fixture(scope="session")
def github_data():
    """Pytest fixture with examples of webhooks from github"""
    base_path = settings.BASE_DIR / "tests" / "test_integrations" / "github"

    return {
        "project_v2_item.edited": json.load(
            open(base_path / "project_v2_item.edited.json"),
        ),
        "query_result": json.load(
            open(base_path / "query_result.json"),
        )["data"]["node"],
    }


# NOTE(artcz)
# The fixture below (fix_async_db) is copied from this issue
# https://github.com/pytest-dev/pytest-asyncio/issues/226
# it seems to fix the issue and also speed up the test from ~6s down to 1s.
# Thanks to (@gbdlin) for help with debugging.


@pytest.fixture(autouse=True)
def fix_async_db(request):
    """

    If you don't use this fixture for async tests that use the ORM/database
    you won't get proper teardown of the database.
    This is a bug somehwere in pytest-django, pytest-asyncio or django itself.

    Nobody knows how to solve it, or who should solve it.
    Workaround here: https://github.com/django/channels/issues/1091#issuecomment-701361358
    More info:
    https://github.com/pytest-dev/pytest-django/issues/580
    https://code.djangoproject.com/ticket/32409
    https://github.com/pytest-dev/pytest-asyncio/issues/226


    The actual implementation of this workaround constists on ensuring
    Django always returns the same database connection independently of the thread
    the code that requests a db connection is in.

    We replace the asgiref Local in which Django stores its connections with a plain
    namespace. It contains the default connection of the main thread (instead of the
    connection of the running thread).

    This only works because our tests only ever use the default connection, which is
    the only thing the namespace contains.

    We apologize in advance for the shitty implementation.
    """
    if (
        request.node.get_closest_marker("asyncio") is None
        or request.node.get_closest_marker("django_db") is None
    ):
        # Only run for async tests that use the database
        yield
        return

    for conn in connections.all():
        conn.inc_thread_sharing()

    default_conn = connections["default"]
    shared_connections = SimpleNamespace(default=default_conn)

    with (
        mock.patch.object(default_conn, "close"),
        mock.patch.object(connections, "_connections", shared_connections),
    ):
        yield
