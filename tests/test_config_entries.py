"""Tests for config entry types, the storage-only setup_data field and dependency gating."""

from collections.abc import Callable
from enum import IntEnum, StrEnum
from typing import Any, cast

import pytest

from music_assistant_models.config_entries import (
    UI_ONLY,
    ConfigEntry,
    ConfigEntryTypeMap,
    ConfigValueOption,
    ConfigValueType,
    PlayerConfig,
    ProviderConfig,
)
from music_assistant_models.enums import ConfigEntryType, ProviderType
from music_assistant_models.errors import InvalidConfigValueError


class _Size(StrEnum):
    SMALL = "small"
    LARGE = "large"


class _Level(IntEnum):
    LOW = 1


def _provider_raw(**overrides: Any) -> dict[str, Any]:
    """Minimal raw ProviderConfig dict as stored in settings.json."""
    return {
        "values": {},
        "type": ProviderType.MUSIC.value,
        "domain": "demo",
        "instance_id": "demo--1",
        **overrides,
    }


def _player_raw(**overrides: Any) -> dict[str, Any]:
    """Minimal raw PlayerConfig dict as stored in settings.json."""
    return {
        "values": {},
        "provider": "demo",
        "player_id": "demo--player-1",
        **overrides,
    }


def test_config_entry_type_unknown_fallback() -> None:
    """Known ConfigEntryType members resolve; an unknown value falls back to UNKNOWN."""
    assert ConfigEntryType("image") is ConfigEntryType.IMAGE
    assert ConfigEntryType("pairing_code") is ConfigEntryType.PAIRING_CODE
    assert ConfigEntryType("does-not-exist") is ConfigEntryType.UNKNOWN


def test_image_entry_is_ui_only_and_not_required() -> None:
    """An IMAGE entry is presentational: maps to str, is UI-only and never required."""
    assert ConfigEntryType.IMAGE in UI_ONLY
    assert ConfigEntryTypeMap[ConfigEntryType.IMAGE] is str
    entry = ConfigEntry(
        key="qr",
        type=ConfigEntryType.IMAGE,
        default_value="data:image/png;base64,AAAA",
        required=True,
    )
    # __post_init__ forces required False for UI-only entries, even when constructed required
    assert entry.required is False


def test_image_entry_excluded_from_to_raw_values() -> None:
    """A UI-only IMAGE entry is never persisted in Config.to_raw values."""
    entries = [
        ConfigEntry(
            key="qr", type=ConfigEntryType.IMAGE, default_value="data:image/png;base64,AAAA"
        ),
        ConfigEntry(key="server_url", type=ConfigEntryType.STRING),
    ]
    conf = ProviderConfig.parse(entries, _provider_raw(values={"server_url": "abc"}))
    raw = conf.to_raw()
    assert "qr" not in raw["values"]
    assert raw["values"]["server_url"] == "abc"


def test_url_entry_is_ui_only_and_not_required() -> None:
    """A URL entry is one-shot presentational: maps to str, is UI-only and never required."""
    assert ConfigEntryType("url") is ConfigEntryType.URL
    assert ConfigEntryType.URL in UI_ONLY
    assert ConfigEntryTypeMap[ConfigEntryType.URL] is str
    entry = ConfigEntry(
        key="connect_wizard_url",
        type=ConfigEntryType.URL,
        value="https://example.com/connect",
        required=True,
    )
    assert entry.required is False


def test_url_entry_excluded_from_to_raw_values() -> None:
    """A UI-only URL entry is never persisted in Config.to_raw values."""
    entries = [
        ConfigEntry(key="wizard", type=ConfigEntryType.URL, value="https://example.com/x"),
        ConfigEntry(key="server_url", type=ConfigEntryType.STRING),
    ]
    conf = ProviderConfig.parse(entries, _provider_raw(values={"server_url": "abc"}))
    raw = conf.to_raw()
    assert "wizard" not in raw["values"]
    assert raw["values"]["server_url"] == "abc"


def test_provider_setup_data_parses_roundtrips_and_drops_on_api() -> None:
    """ProviderConfig.setup_data is parsed, persisted via to_raw, but dropped from to_dict."""
    conf = ProviderConfig.parse([], _provider_raw(setup_data={"token": "enc:secret"}))
    assert conf.setup_data == {"token": "enc:secret"}
    # persisted (to_raw) keeps it
    assert conf.to_raw()["setup_data"] == {"token": "enc:secret"}
    # api payload (to_dict) never exposes it
    assert "setup_data" not in conf.to_dict()


def test_provider_legacy_raw_without_setup_data_parses() -> None:
    """A legacy ProviderConfig store without setup_data parses to an empty dict."""
    conf = ProviderConfig.parse([], _provider_raw())
    assert conf.setup_data == {}
    assert conf.to_raw()["setup_data"] == {}
    assert "setup_data" not in conf.to_dict()


def test_player_setup_data_parses_roundtrips_and_drops_on_api() -> None:
    """PlayerConfig.setup_data is parsed, persisted via to_raw, but dropped from to_dict."""
    conf = PlayerConfig.parse([], _player_raw(setup_data={"paired": "enc:key"}))
    assert conf.setup_data == {"paired": "enc:key"}
    assert conf.to_raw()["setup_data"] == {"paired": "enc:key"}
    assert "setup_data" not in conf.to_dict()


def test_player_legacy_raw_without_setup_data_parses() -> None:
    """A legacy PlayerConfig store without setup_data parses to an empty dict."""
    conf = PlayerConfig.parse([], _player_raw())
    assert conf.setup_data == {}
    assert conf.to_raw()["setup_data"] == {}
    assert "setup_data" not in conf.to_dict()


def _gated(**overrides: Any) -> ConfigEntry:
    """Build a required STRING entry with no default, gated on the `use_proxy` entry."""
    return ConfigEntry(
        key="proxy_url",
        type=ConfigEntryType.STRING,
        required=True,
        depends_on="use_proxy",
        **overrides,
    )


def _switch(*, on: bool) -> ConfigEntry:
    """Build the BOOLEAN entry the gated entry depends on, as it looks once parsed."""
    return ConfigEntry(
        key="use_proxy",
        type=ConfigEntryType.BOOLEAN,
        required=False,
        default_value=on,
        value=on,
    )


def _dependency(value: Any) -> ConfigEntry:
    """Build the dependency as a STRING entry already holding `value`."""
    return ConfigEntry(key="use_proxy", type=ConfigEntryType.STRING, value=value)


def _recording(seen: list[ConfigValueType]) -> Callable[[ConfigValueType], bool]:
    """Build a validation callback that accepts anything and records what it was handed."""

    def _validate(value: ConfigValueType) -> bool:
        seen.append(value)
        return True

    return _validate


def test_dependency_met_without_depends_on() -> None:
    """Report an entry that names no dependency as satisfied."""
    entry = ConfigEntry(key="token", type=ConfigEntryType.STRING)
    assert entry.dependency_met([entry]) is True


def test_dependency_met_follows_the_dependency_value() -> None:
    """Treat any truthy value on the dependency as satisfying it when no bound is given."""
    assert _gated().dependency_met([_switch(on=True), _gated()]) is True
    assert _gated().dependency_met([_switch(on=False), _gated()]) is False


def test_dependency_met_honours_the_value_bounds() -> None:
    """Demand the exact depends_on_value, and forbid the depends_on_value_not."""
    exact = _gated(depends_on_value="ha")
    assert exact.dependency_met([_dependency("ha")]) is True
    assert exact.dependency_met([_dependency("other")]) is False

    inverted = _gated(depends_on_value_not="off")
    assert inverted.dependency_met([_dependency("off")]) is False
    assert inverted.dependency_met([_dependency("ha")]) is True


def test_dependency_met_is_false_for_an_unresolved_key() -> None:
    """Count a dependency key that is not among the entries as unmet."""
    assert _gated().dependency_met([]) is False


def test_validate_skips_a_required_entry_behind_an_unmet_dependency() -> None:
    """Accept a config whose required entry the user has no way to fill in."""
    conf = ProviderConfig.parse([_switch(on=False), _gated()], _provider_raw())

    conf.validate()


def test_validate_enforces_a_required_entry_once_its_dependency_is_met() -> None:
    """Demand the same entry again as soon as its dependency is satisfied."""
    conf = ProviderConfig.parse([_switch(on=True), _gated()], _provider_raw())

    with pytest.raises(ValueError, match="proxy_url is required"):
        conf.validate()


def test_validate_still_enforces_a_required_entry_without_a_dependency() -> None:
    """Reject an ordinary required entry that holds no value."""
    conf = ProviderConfig.parse(
        [ConfigEntry(key="token", type=ConfigEntryType.STRING, required=True)],
        _provider_raw(),
    )

    with pytest.raises(ValueError, match="token is required"):
        conf.validate()


def test_an_entry_without_a_value_never_reaches_its_own_callback() -> None:
    """Keep an entry's validation callback out of the way while it holds no value."""
    seen: list[ConfigValueType] = []
    entries = [
        _switch(on=False),
        # gated and disabled, so the user cannot fill it in
        _gated(validate=_recording(seen)),
        # not gated, but optional and left empty
        ConfigEntry(
            key="chime_url",
            type=ConfigEntryType.STRING,
            required=False,
            validate=_recording(seen),
        ),
    ]

    ProviderConfig.parse(entries, _provider_raw()).validate()

    assert seen == []


def test_validate_accepts_a_gated_entry_whose_callback_assumes_a_value() -> None:
    """Accept a config holding a disabled entry whose callback would choke on an empty value."""
    conf = ProviderConfig.parse(
        [_switch(on=False), _gated(validate=lambda value: cast("str", value).isascii())],
        _provider_raw(),
    )

    conf.validate()

    assert conf.values["proxy_url"].value is None


def test_validate_accepts_a_gated_multi_value_entry() -> None:
    """Accept a disabled entry that expects a list, rather than demanding one."""
    conf = ProviderConfig.parse([_switch(on=False), _gated(multi_value=True)], _provider_raw())

    conf.validate()

    assert conf.values["proxy_url"].value is None


def test_validate_demands_a_gated_multi_value_entry_once_its_dependency_is_met() -> None:
    """Report the same list entry as required as soon as the user can fill it in."""
    conf = ProviderConfig.parse([_switch(on=True), _gated(multi_value=True)], _provider_raw())

    with pytest.raises(ValueError, match="proxy_url is required"):
        conf.validate()


def test_a_supplied_value_is_still_run_through_the_callback() -> None:
    """Keep validating a value the user did give."""
    entry = _gated(validate=lambda value: value == "http://proxy")

    assert entry.parse_value("http://proxy") == "http://proxy"

    with pytest.raises(ValueError, match="is not a valid value for proxy_url"):
        entry.parse_value("http://elsewhere")


def test_a_supplied_value_still_has_to_match_the_entry_shape() -> None:
    """Keep rejecting a value whose shape does not match the entry."""
    with pytest.raises(ValueError, match="value for proxy_url must be a list"):
        _gated(multi_value=True).parse_value("http://proxy")

    with pytest.raises(ValueError, match="proxy_url must be a single value"):
        _gated().parse_value(["http://proxy", "http://elsewhere"])


def test_a_value_that_does_not_convert_to_the_entry_type_is_rejected() -> None:
    """Reject a value the entry type can not hold, or fall back to the default when parsing."""
    port = ConfigEntry(key="port", type=ConfigEntryType.INTEGER, default_value=8095)
    ports = ConfigEntry(
        key="ports", type=ConfigEntryType.INTEGER, multi_value=True, default_value=[8095]
    )

    assert port.parse_value("8096") == 8096
    with pytest.raises(InvalidConfigValueError, match=r"8095\.5 is not a valid value for port"):
        port.parse_value("8095.5")
    with pytest.raises(InvalidConfigValueError, match="is not a valid value for ports"):
        ports.parse_value(["8096", "x"])
    assert port.parse_value("abc", raise_on_error=False) == 8095


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("true", True),
        ("1", True),
        ("on", True),
        ("yes", True),
        ("false", False),
        ("0", False),
        ("off", False),
        ("no", False),
        (" False ", False),
        ("TRUE", True),
        (0, False),
        (1, True),
    ],
)
def test_a_boolean_string_is_parsed_by_its_meaning(raw: ConfigValueType, expected: bool) -> None:
    """Parse a stringified boolean by what it says."""
    entry = ConfigEntry(key="enabled", type=ConfigEntryType.BOOLEAN, default_value=True)

    assert entry.parse_value(raw) is expected


def test_an_unknown_boolean_string_is_rejected() -> None:
    """Reject a string that is no boolean, or fall back to the default when parsing."""
    entry = ConfigEntry(key="enabled", type=ConfigEntryType.BOOLEAN, default_value=False)

    with pytest.raises(InvalidConfigValueError, match="maybe is not a valid value for enabled"):
        entry.parse_value("maybe")
    assert entry.parse_value("maybe", raise_on_error=False) is False


def test_a_value_of_the_wrong_shape_does_not_reach_the_callback() -> None:
    """Keep the callback out of the way when a value of the wrong shape is dropped."""
    seen: list[ConfigValueType] = []
    entry = ConfigEntry(
        key="proxy_url", type=ConfigEntryType.STRING, required=False, validate=_recording(seen)
    )

    assert entry.parse_value(["http://proxy"], raise_on_error=False) is None
    assert seen == []


def test_a_falsy_value_still_counts_as_a_value() -> None:
    """Treat False and an empty string as values the user gave, not as an empty entry."""
    seen: list[ConfigValueType] = []
    switch = ConfigEntry(
        key="use_proxy", type=ConfigEntryType.BOOLEAN, required=True, validate=_recording(seen)
    )

    assert switch.parse_value(value=False, allow_none=False) is False
    assert seen == [False]

    assert _gated().parse_value("", allow_none=False) == ""


def test_folder_entry_type_registered() -> None:
    """FOLDER resolves, maps to str, is not UI-only and keeps its value."""
    assert ConfigEntryType("folder") is ConfigEntryType.FOLDER
    assert ConfigEntryTypeMap[ConfigEntryType.FOLDER] is str
    assert ConfigEntryType.FOLDER not in UI_ONLY
    entry = ConfigEntry(key="path", type=ConfigEntryType.FOLDER, required=True)
    assert entry.parse_value("/media/music") == "/media/music"
    restored = ConfigEntry.from_dict(entry.to_dict())
    assert restored.type is ConfigEntryType.FOLDER
    assert restored.value == "/media/music"


def _pairing_entry(**overrides: Any) -> ConfigEntry:
    """Build a PAIRING_CODE entry, with no format unless overridden."""
    return ConfigEntry(key="pin", type=ConfigEntryType.PAIRING_CODE, **overrides)


def test_pairing_code_entry_type_registered() -> None:
    """PAIRING_CODE resolves, maps to str, is not UI-only, and a required entry stays required."""
    assert ConfigEntryType("pairing_code") is ConfigEntryType.PAIRING_CODE
    assert ConfigEntryTypeMap[ConfigEntryType.PAIRING_CODE] is str
    assert ConfigEntryType.PAIRING_CODE not in UI_ONLY
    entry = _pairing_entry(required=True)
    assert entry.required is True


def test_pairing_code_strips_separators_and_whitespace() -> None:
    """Strip the format's rendered separators and any incidental whitespace."""
    entry = _pairing_entry(format="###-###")
    assert entry.parse_value("123-456") == "123456"
    assert entry.parse_value(" 123 456 ") == "123456"


def test_pairing_code_strips_without_a_format() -> None:
    """Strip separators/whitespace even when no format is set to validate against."""
    entry = _pairing_entry()
    assert entry.parse_value("123-456") == "123456"
    assert entry.parse_value(" 123 456 ") == "123456"


def test_pairing_code_length_mismatch() -> None:
    """Reject a code whose length does not match the format's slot count."""
    entry = _pairing_entry(format="###-###", default_value="000000")

    with pytest.raises(ValueError, match="pin must be 6 characters"):
        entry.parse_value("12345")

    assert entry.parse_value("12345", raise_on_error=False) == "000000"


def test_pairing_code_digit_slot_enforcement() -> None:
    """Reject a non-digit character in a '#' slot."""
    with pytest.raises(ValueError, match="pin must contain only digits"):
        _pairing_entry(format="####").parse_value("12a4")


def test_pairing_code_alnum_slots_are_uppercased() -> None:
    """Uppercase alphanumeric 'X' slots while separators are stripped."""
    entry = _pairing_entry(format="XXXX-XXXX")
    assert entry.parse_value("ab12-cd34") == "AB12CD34"


def test_pairing_code_coerces_a_scalar_value() -> None:
    """Coerce a non-string scalar (e.g. an int read back from storage) before validating it."""
    entry = _pairing_entry(format="####")
    assert entry.parse_value(1234) == "1234"


def test_pairing_code_format_treats_unknown_characters_as_separators() -> None:
    """Accept any non-slot character in the format as a rendered separator."""
    entry = _pairing_entry(format="##:##")
    assert entry.parse_value("12:34") == "1234"
    assert entry.parse_value("1234") == "1234"


def test_pairing_code_format_requires_at_least_one_slot() -> None:
    """Reject a format without a single '#'/'X' slot."""
    for bogus in ("--", "?!"):
        with pytest.raises(ValueError, match="pin has an invalid pairing code format"):
            _pairing_entry(format=bogus)


def test_pairing_code_rejects_non_ascii_digits() -> None:
    """Reject non-ASCII digits in a '#' slot; devices expect plain 0-9."""
    with pytest.raises(ValueError, match="pin must contain only digits"):
        _pairing_entry(format="####").parse_value("١٢٣٤")


def test_pairing_code_is_normalized_before_the_validate_callback() -> None:
    """Hand the validate callback the stripped and uppercased code, not the raw input."""
    seen: list[ConfigValueType] = []
    entry = _pairing_entry(format="XX-XX", validate=_recording(seen))

    assert entry.parse_value("ab-cd") == "ABCD"
    assert seen == ["ABCD"]


def test_pairing_code_fallback_without_a_default_returns_none() -> None:
    """Fall back to None for an invalid code when no default is set and raising is off."""
    assert _pairing_entry(format="####").parse_value("123", raise_on_error=False) is None


def test_pairing_code_format_roundtrips() -> None:
    """Round-trip the `format` field through to_dict/from_dict."""
    entry = _pairing_entry(format="###-###")

    restored = ConfigEntry.from_dict(entry.to_dict())

    assert restored.format == "###-###"


def test_destructive_roundtrips() -> None:
    """Round-trip the `destructive` flag of an action through to_dict/from_dict."""
    entry = ConfigEntry(key="reset", type=ConfigEntryType.ACTION, destructive=True)

    restored = ConfigEntry.from_dict(entry.to_dict())

    assert restored.destructive is True
    assert ConfigEntry(key="other", type=ConfigEntryType.ACTION).destructive is False


def test_step_roundtrips() -> None:
    """Round-trip the slider `step` of a ranged entry through to_dict/from_dict."""
    entry = ConfigEntry(key="score", type=ConfigEntryType.FLOAT, range=(0, 1), step=0.01)

    restored = ConfigEntry.from_dict(entry.to_dict())

    assert restored.step == 0.01
    assert ConfigEntry(key="other", type=ConfigEntryType.FLOAT).step is None


def _volume_control_config(stored: str | None = None) -> PlayerConfig:
    """Build a player config with a volume control entry that offers native and none."""
    entry = ConfigEntry(
        key="volume_control",
        type=ConfigEntryType.STRING,
        default_value="native",
        options=[
            ConfigValueOption("native"),
            ConfigValueOption("dlna--1", disabled=True),
            ConfigValueOption("none"),
        ],
    )
    values = {"volume_control": stored} if stored is not None else {}
    return cast("PlayerConfig", PlayerConfig.parse([entry], _player_raw(values=values)))


def test_update_rejects_a_value_that_is_not_offered() -> None:
    """Reject a new value that is no option of the entry, or only a disabled one."""
    for value in ("dlna--2", "dlna--1"):
        with pytest.raises(InvalidConfigValueError, match="is not a valid value"):
            _volume_control_config().update({"volume_control": value})

    conf = _volume_control_config()
    assert conf.update({"volume_control": "none"}) == {"values/volume_control"}


def test_update_keeps_accepting_a_stored_value_that_is_no_longer_offered() -> None:
    """Keep a stored value whose option went away, and accept it submitted unchanged or reset."""
    conf = _volume_control_config(stored="dlna--2")
    assert conf.get_value("volume_control") == "dlna--2"

    assert conf.update({"volume_control": "dlna--2"}) == set()
    assert conf.update({"volume_control": None}) == {"values/volume_control"}


def test_update_checks_every_item_of_a_multi_value_entry() -> None:
    """Reject a list that holds one value the entry does not offer."""
    entry = ConfigEntry(
        key="sources",
        type=ConfigEntryType.STRING,
        multi_value=True,
        default_value=[],
        options=[ConfigValueOption("radio"), ConfigValueOption("tv")],
    )
    conf = PlayerConfig.parse([entry], _player_raw())

    with pytest.raises(InvalidConfigValueError, match="is not a valid value"):
        conf.update({"sources": ["radio", "vinyl"]})
    assert conf.update({"sources": ["radio", "tv"]}) == {"values/sources"}


def test_update_keeps_a_stored_item_of_a_multi_value_entry_that_is_no_longer_offered() -> None:
    """Accept a new list that keeps a stored item whose option went away."""
    entry = ConfigEntry(
        key="sources",
        type=ConfigEntryType.STRING,
        multi_value=True,
        default_value=[],
        options=[ConfigValueOption("radio"), ConfigValueOption("tv")],
    )
    conf = PlayerConfig.parse([entry], _player_raw(values={"sources": ["vinyl"]}))

    assert conf.update({"sources": ["vinyl", "radio"]}) == {"values/sources"}


def test_update_accepts_any_value_for_an_entry_without_options() -> None:
    """Leave an entry that offers no options free to hold any value."""
    entry = ConfigEntry(key="name_suffix", type=ConfigEntryType.STRING, required=False)
    conf = PlayerConfig.parse([entry], _player_raw())

    assert conf.update({"name_suffix": "anything"}) == {"values/name_suffix"}


def test_enum_config_values_serialize_as_their_value() -> None:
    """Serialize an Enum member in any config value field as its plain value."""
    entry = ConfigEntry(
        key="size",
        type=ConfigEntryType.STRING,
        default_value=_Size.LARGE,
        options=[ConfigValueOption(size) for size in _Size],
        depends_on="level",
        depends_on_value=_Level.LOW,
        depends_on_value_not=_Size.SMALL,
        value=_Size.SMALL,
    )
    serialized = entry.to_dict()

    assert serialized["default_value"] == "large"
    assert type(serialized["default_value"]) is str
    assert [option["value"] for option in serialized["options"]] == ["small", "large"]
    assert serialized["depends_on_value"] == 1
    assert type(serialized["depends_on_value"]) is int
    assert serialized["depends_on_value_not"] == "small"
    assert serialized["value"] == "small"


def test_enum_multi_value_default_serializes_as_plain_values() -> None:
    """Serialize a list default that holds Enum members as a list of plain values."""
    entry = ConfigEntry(
        key="sizes",
        type=ConfigEntryType.STRING,
        multi_value=True,
        default_value=[_Size.SMALL, "medium"],
    )

    default_value = entry.to_dict()["default_value"]
    assert default_value == ["small", "medium"]
    assert [type(item) for item in default_value] == [str, str]


def test_parse_leaves_the_enum_default_of_the_given_entry_alone() -> None:
    """Keep the Enum default of the entry that was passed in, and serialize the parsed config."""
    entry = ConfigEntry(key="size", type=ConfigEntryType.STRING, default_value=_Size.LARGE)
    conf = PlayerConfig.parse([entry], _player_raw())

    assert entry.default_value is _Size.LARGE
    assert conf.get_value("size") == "large"
    assert conf.to_dict()["values"]["size"]["value"] == "large"
