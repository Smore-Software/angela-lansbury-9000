"""``/server-admin check-perms`` channel entries, including channels the bot cannot view."""
from types import SimpleNamespace

import nextcord

from bot.cogs.server_admin import server_admin_helper
from bot.cogs.server_admin.check_perms_view import CheckPermsPageSource, get_channel_perm_entries
from tests.conftest import FakeForumChannel, FakeTextChannel, FakeVoiceChannel, make_channel

HIDDEN_NAME = '___hidden___'
SNOWFLAKE = 1_500_000_000_000_000_000


def _channel(id, name='general', cls=FakeTextChannel, **denied):
    channel = make_channel(id, name, cls=cls)
    perms = nextcord.Permissions.all()
    perms.update(**denied)
    channel.permissions_for = lambda _: perms
    return channel


def _hidden(id, cls=FakeTextChannel):
    return _channel(id, HIDDEN_NAME, cls=cls, view_channel=False, send_messages=False, manage_messages=False,
                    read_message_history=False)


def _guild(*channels):
    perms = nextcord.Permissions.all()
    return SimpleNamespace(channels=list(channels), me=SimpleNamespace(guild_permissions=perms))


def test_channel_without_issues_is_not_listed():
    assert get_channel_perm_entries(_guild(_channel(1))) == []


def test_visible_channel_lists_each_missing_permission():
    entries = get_channel_perm_entries(_guild(_channel(1, 'pets', manage_messages=False, send_messages=False)))
    assert entries == [('#pets', 'Manage Messages: ❌\nSend Messages: ❌')]


def test_hidden_channels_are_mentioned_after_visible_ones():
    guild = _guild(_hidden(1), _channel(2, 'pets', manage_messages=False), _hidden(3, cls=FakeForumChannel))
    assert get_channel_perm_entries(guild) == [
        ('#pets', 'Manage Messages: ❌'),
        ('❌ Cannot View These Channels:', '<#1>\n<#3>'),
    ]


def test_hidden_voice_channel_is_skipped():
    assert get_channel_perm_entries(_guild(_hidden(1, cls=FakeVoiceChannel))) == []


async def test_full_page_of_hidden_channels_fits_embed_limits():
    guild = _guild(*(_hidden(SNOWFLAKE + i) for i in range(500)))
    entries = get_channel_perm_entries(guild)
    source = CheckPermsPageSource(entries, '\n'.join(server_admin_helper.check_perms(guild)))

    listed = []
    for page in range(source.get_max_pages()):
        embed = await source.format_page(None, await source.get_page(page))
        assert len(embed) <= 6000
        assert len(embed.fields) <= 25
        assert all(len(field.value) <= 1024 for field in embed.fields)
        listed += [mention for field in embed.fields for mention in field.value.split('\n')]
    assert listed == [channel.mention for channel in guild.channels]
