"""``/image-prompts configure`` channel list: which missing permissions it names."""
from types import SimpleNamespace

import nextcord
import pytest

from bot.cogs.image_message_delete.views import configure_prompts_view as cpv
from tests.conftest import FAKE_GUILD_ID, make_channel

SNOWFLAKE = 1_500_000_000_000_000_000


def _channel(id, **denied):
    channel = make_channel(id)
    perms = nextcord.Permissions.all()
    perms.update(**denied)
    channel.permissions_for = lambda _: perms
    return channel


@pytest.fixture
def build_view(monkeypatch):
    def build(*channels, delete_after=0):
        configs = [SimpleNamespace(channel_id=c.id, delete_after=delete_after) for c in channels]
        monkeypatch.setattr(cpv.user_settings_helper, 'get_user_settings',
                            lambda *_: SimpleNamespace(image_deletion_prompts_enabled=True))
        monkeypatch.setattr(cpv.image_message_helper, 'get_all', lambda *_: configs)
        return cpv.ConfigurePromptsView(FAKE_GUILD_ID, SimpleNamespace(id=77), list(channels),
                                        SimpleNamespace(id=1), SimpleNamespace())
    return build


async def test_permitted_channel_has_no_warning(build_view):
    view = build_view(_channel(1))
    assert view.config_displays == ['- <#1>: (**Keep**)']
    assert '⚠️' not in view.current_page_content


async def test_names_each_missing_permission(build_view):
    view = build_view(_channel(1, manage_messages=False, send_messages=False), _channel(2))
    assert view.config_displays == [
        '- ~~<#1>: (**Keep**)~~ ⚠️\n-# Missing: Manage Messages, Send Messages',
        '- <#2>: (**Keep**)',
    ]
    assert 'permissions listed as missing' in view.current_page_content


async def test_hidden_channel_names_only_view_channel(build_view):
    view = build_view(_channel(1, view_channel=False, manage_messages=False, read_message_history=False,
                               send_messages=False))
    assert view.config_displays == ['- ~~<#1>: (**Keep**)~~ ⚠️\n-# Missing: View Channel']


async def test_full_page_of_warnings_fits_message_limit(build_view):
    channels = [_channel(SNOWFLAKE + i, manage_messages=False, read_message_history=False, send_messages=False)
                for i in range(25)]
    view = build_view(*channels, delete_after=30)
    assert len(view.current_page_content) <= 2000


@pytest.mark.parametrize('config_count, pages', [(0, 1), (1, 1), (10, 1), (11, 2), (20, 2), (21, 3)])
async def test_page_count_has_no_blank_last_page(build_view, config_count, pages):
    view = build_view(*(_channel(i + 1) for i in range(config_count)))
    assert view.page_count == pages
    assert (view.next_page in view.children) == (pages > 1)
