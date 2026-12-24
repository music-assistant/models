"""Model and helpers for Config entries."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from copy import deepcopy
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Final, cast

from mashumaro import DataClassDictMixin, field_options, pass_through
from mashumaro.config import BaseConfig

from .access import ProviderAccess as ProviderAccess  # noqa: PLC0414
from .constants import SECURE_STRING_SUBSTITUTE
from .enums import ConfigEntryType, PlayerType, ProviderStatus, ProviderType
from .errors import InvalidConfigValueError
from .queue_ids import client_queue_id
from .translations import TranslatableText, resolve_translation, translations_active

LOGGER = logging.getLogger(__name__)

ENCRYPT_CALLBACK: Callable[[str], str] | None = None
DECRYPT_CALLBACK: Callable[[str], str] | None = None


def _localized_base(override: str | None, key: str, group: str) -> str:
    """
    Return the translations base ``<group>.<slug>`` for a localized config field.

    The slug is the explicit ``override`` (a bare key, never a group-qualified path) or, by
    default, the entry's own ``key``/category — the group is always derived from the model.

    :param override: Optional caller-supplied key (a bare slug).
    :param key: The entry's own key (or category) used when no override is given.
    :param group: The localization group the slug lives under (e.g. ``config_entries``).
    """
    return f"{group}.{override if override is not None else key}"


_ConfigValueTypeSingle = (
    # order is important here for the (de)serialization!
    # https://github.com/Fatal1ty/mashumaro/pull/256
    bool | float | int | str
)
_ConfigValueTypeMulti = (
    # order is important here for the (de)serialization!
    # https://github.com/Fatal1ty/mashumaro/pull/256
    list[float] | list[int] | list[str] | list[bool]
)
ConfigValueType = _ConfigValueTypeSingle | _ConfigValueTypeMulti | None


def _serialize_config_value(value: Any) -> ConfigValueType:
    """Return a config value as plain data, with an Enum member (also in a list) as its value."""
    if isinstance(value, Enum):
        return cast("ConfigValueType", value.value)
    if isinstance(value, list):
        return [item.value if isinstance(item, Enum) else item for item in value]
    return cast("ConfigValueType", value)


class _ConfigValueSerializationConfig(BaseConfig):
    """Serialization config for the models that hold a config value."""

    # the serializer only lets the exact plain types of the union through, so an Enum member
    # (such as a StrEnum default) is rejected without this strategy
    serialization_strategy = {  # noqa: RUF012
        ConfigValueType: {"serialize": _serialize_config_value},
    }


ConfigEntryTypeMap: dict[ConfigEntryType, type[ConfigValueType]] = {
    ConfigEntryType.BOOLEAN: bool,
    ConfigEntryType.STRING: str,
    ConfigEntryType.SECURE_STRING: str,
    ConfigEntryType.PAIRING_CODE: str,
    ConfigEntryType.FOLDER: str,
    ConfigEntryType.INTEGER: int,
    ConfigEntryType.SPLITTED_STRING: str,
    ConfigEntryType.FLOAT: float,
    ConfigEntryType.LABEL: str,
    ConfigEntryType.DIVIDER: str,
    ConfigEntryType.ACTION: str,
    ConfigEntryType.ALERT: str,
    ConfigEntryType.ICON: str,
    ConfigEntryType.IMAGE: str,
    ConfigEntryType.URL: str,
}

UI_ONLY = (
    ConfigEntryType.LABEL,
    ConfigEntryType.DIVIDER,
    ConfigEntryType.ACTION,
    ConfigEntryType.ALERT,
    ConfigEntryType.IMAGE,
    ConfigEntryType.URL,
)


@dataclass
class ConfigValueOption(DataClassDictMixin):
    """Model for a value with separated name/value."""

    # value: the stored value identifying this option, and the first positional argument so a
    # value-only option can be written as ConfigValueOption("the_value"). Required (pass None
    # explicitly only when None is a meaningful sentinel).
    value: ConfigValueType
    # title: display title for the option. Optional: when omitted it is resolved from the
    # translations at serialization (keyed by the owning entry + this option's value). Dynamic,
    # data-driven options (player names, sample rates, ...) still pass a title directly.
    title: str | None = None
    # disabled: when True the option is shown but not selectable (e.g. a capability that is
    # currently unavailable), so clients can surface it greyed-out instead of omitting it.
    disabled: bool = False
    # disabled_reason: optional human-readable explanation of why the option is disabled, resolved
    # from the translations at serialization (keyed by the owning entry: disabled_reasons.<value>).
    disabled_reason: str | None = None
    # description: optional per-option help text, resolved from the translations at serialization
    # (keyed by the owning entry: option_descriptions.<value>). Lets a single option explain itself
    # instead of cramming the explanation into the option title or the shared entry description.
    description: str | None = None
    # translation_key: bare slug that replaces this option's value in all of its translation keys.
    # For options whose value is data-driven - a player or device id - so their texts can still be
    # localized: the slug names what the option means (e.g. "needs_setup"). Not serialized.
    translation_key: str | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )

    class Config(_ConfigValueSerializationConfig):
        """Serialization config."""


MULTI_VALUE_SPLITTER: Final[str] = "||"


@dataclass(kw_only=True)
class ConfigEntry(DataClassDictMixin):
    """Model for a Config Entry.

    The definition of something that can be configured
    for an object (e.g. provider or player)
    within Music Assistant.
    """

    # key: used as identifier for the entry, also for localization
    key: str
    type: ConfigEntryType
    default_value: ConfigValueType = None
    required: bool = True
    # options [optional]: select from list of possible values/options
    options: list[ConfigValueOption] = field(default_factory=list)
    # range [optional]: select values within range
    range: tuple[int, int] | None = None
    # step [optional]: step size of the slider for a ranged entry, when the default step
    # (0.5 for FLOAT, 1 for INTEGER) does not fit the range (e.g. 0.01 for a 0..1 range)
    step: float | None = None
    # format [optional]: for PAIRING_CODE entries, the shape of the code:
    # '#' = digit box, 'X' = alphanumeric box (uppercase), any other character
    # is a rendered separator (e.g. '-'). The value is the code WITHOUT
    # separators (e.g. "123456" for "###-###").
    # Submit codes as strings (leading zeros); leave default_value unset so a
    # required code blocks submission until the user entered it.
    # For STRING entries, 'multiline' shows a text area for text of more than
    # one line, such as a description in the user's own words.
    format: str | None = None
    # description [optional]: extended description of the setting.
    description: str | None = None
    # help_link [optional]: link to help article.
    help_link: str | None = None
    # multi_value [optional]: allow multiple values from the list
    # NOTE: when set, the value is stored as a list, so default_value must be a list (or None)
    multi_value: bool = False
    # expanded_options [optional]: render the options inline - all of them, with their
    # descriptions, visible at once (e.g. as a radio group) - instead of behind a dropdown.
    # Ignored when the entry has no options or is multi_value.
    expanded_options: bool = False
    # depends_on [optional]: key of another entry that gates this one; an unresolved key counts
    # as unmet. While unmet, input types and ACTION stay visible but render disabled;
    # DIVIDER/LABEL/ALERT/IMAGE have nothing to disable, so the frontend hides them instead.
    depends_on: str | None = None
    # depends_on_value [optional]: complementary to depends_on, the dependency is only met when
    # the other entry holds this exact value (without it, any value the frontend reads as truthy)
    depends_on_value: ConfigValueType | None = None
    # depends_on_value_not [optional]: same as depends_on_value but inverted
    depends_on_value_not: ConfigValueType | None = None
    # hidden: hide from UI
    hidden: bool = False
    # read_only: prevent user from changing this setting (make it disabled)
    read_only: bool = False
    # category: category to group this setting into in the frontend (e.g. advanced)
    category: str = "generic"
    # action: (configentry)action that is needed to get the value for this entry
    action: str | None = None
    # action_label: default label for the action when no translation for the action is present
    action_label: str | None = None
    # immediate_apply: apply changes immediately when changed in the UI
    immediate_apply: bool = False
    # requires_reload: indicates that a reload of the provider (or player playback)
    # is required when this setting is changed
    requires_reload: bool = False
    # advanced: mark this setting as advanced (e.g. hide behind an advanced toggle in frontend)
    advanced: bool = False
    # destructive: an ACTION that removes data the user cannot get back; a client asks
    # for confirmation before running it
    destructive: bool = False
    # translation_params / category_translation_params: optional positional arguments for the
    # {0}/{1} placeholders in this entry's label/description and category translation, provided
    # by the implementer.
    translation_params: list[str] | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )
    category_translation_params: list[str] | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )

    # validate: an optional custom validation callback (author-provided), only ever called
    # with a value the entry actually holds - never to check whether it holds one at all
    validate: Callable[[ConfigValueType], bool] | None = field(
        default=None,
        compare=False,
        metadata=field_options(serialize="omit", deserialize=pass_through),
        repr=False,
    )

    # ----------------------------------------------------------------------------------
    # The fields below are populated by the server at runtime — consumers/providers
    # should NOT set these; they are filled in by Music Assistant.
    # ----------------------------------------------------------------------------------

    # label: localized display label, resolved from the translations at serialization.
    label: str | None = None
    # category_label: localized category display name, resolved from the translations at
    # serialization. The stable `category` value is still used for grouping.
    category_label: str | None = None
    # translation_owner: the namespace ("provider.<domain>"/"core.<domain>") this entry's strings
    # are resolved under; stamped by the config controller when the entry is served. Not serialized.
    translation_owner: str | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )

    # translation_key / category_translation_key: server-set translation-key overrides (e.g. the
    # protocol-output block re-keys copied entries to keep their original translation key). Not
    # author-facing and not serialized; the structural defaults are config_entries.<key> /
    # config_categories.<category>.
    translation_key: str | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )
    category_translation_key: str | None = field(
        default=None, metadata=field_options(serialize="omit"), repr=False
    )

    # value: the current value, set by the config manager/flow
    # (or in rare cases by the provider itself during action flows).
    value: ConfigValueType = None

    class Config(_ConfigValueSerializationConfig):
        """Serialization config."""

    def __post_init__(self) -> None:
        """Run some basic sanity checks after init."""
        if self.type in UI_ONLY:
            self.required = False
        if (
            self.type == ConfigEntryType.PAIRING_CODE
            and self.format is not None
            and not any(ch in "#X" for ch in self.format)
        ):
            raise ValueError(f"{self.key} has an invalid pairing code format: {self.format!r}")

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """
        Localize human-readable fields from the translations for the connection locale.

        Resolves label/description/option titles and the category name under this entry's owner
        namespace (keyed by config_entries.<key> / config_categories.<category>). A server-set
        translation_key/category_translation_key override is the bare slug under that same group,
        unless it is fully qualified. An option's own translation_key does the same for the option's
        texts, which are otherwise keyed by its value. No-op when nothing matches, so the in-code
        values are kept. The translation machinery fields are not serialized.
        """
        owner = self.translation_owner
        base = _localized_base(self.translation_key, self.key, "config_entries")
        label = resolve_translation(f"{base}.label", owner=owner, params=self.translation_params)
        if label is not None:
            d["label"] = label
        description = resolve_translation(
            f"{base}.description", owner=owner, params=self.translation_params
        )
        if description is not None:
            d["description"] = description
        if self.action is not None:
            action_label = resolve_translation(f"{base}.action_label", owner=owner)
            if action_label is not None:
                d["action_label"] = action_label
        for option_dict, option in zip(d.get("options", []), self.options, strict=False):
            slug = option.value if option.translation_key is None else option.translation_key
            title = resolve_translation(f"{base}.options.{slug}", owner=owner)
            if title is not None:
                option_dict["title"] = title
            option_description = resolve_translation(
                f"{base}.option_descriptions.{slug}", owner=owner
            )
            if option_description is not None:
                option_dict["description"] = option_description
            if option.disabled:
                reason = resolve_translation(f"{base}.disabled_reasons.{slug}", owner=owner)
                if reason is not None:
                    option_dict["disabled_reason"] = reason
        category_key = _localized_base(
            self.category_translation_key, self.category, "config_categories"
        )
        category_label = resolve_translation(
            category_key, owner=owner, params=self.category_translation_params
        )
        if category_label is not None:
            d["category_label"] = category_label
        return d

    def dependency_met(self, entries: Iterable[ConfigEntry]) -> bool:
        """
        Return whether this entry's `depends_on` dependency is satisfied within `entries`.

        An entry without a dependency is always satisfied, while one naming a key that is
        not among `entries` never is. `depends_on_value` requires the dependency to hold
        that exact value and `depends_on_value_not` requires it not to; with neither, any
        truthy value satisfies it.
        """
        if self.depends_on is None:
            return True
        dependency = next((e for e in entries if e.key == self.depends_on), None)
        if dependency is None:
            return False
        if self.depends_on_value is not None:
            return dependency.value == self.depends_on_value
        if self.depends_on_value_not is not None:
            return dependency.value != self.depends_on_value_not
        return bool(dependency.value)

    def parse_value(
        self,
        value: ConfigValueType,
        allow_none: bool = True,
        raise_on_error: bool = True,
    ) -> ConfigValueType:
        """
        Coerce a plain value into this entry's value and store it, falling back to the default.

        :param value: The plain value to parse, as submitted or as read from storage.
        :param allow_none: Whether an entry that ends up without any value is acceptable, used
            for a required entry the user has no way to fill in (e.g. one rendered disabled
            behind an unmet `depends_on`).
        :param raise_on_error: Whether to reject an unusable value instead of silently falling
            back to the default.
        """
        if self.type == ConfigEntryType.LABEL:
            value = self.label
        elif self.type in UI_ONLY:
            value = value or self.default_value

        if value is None:
            value = self.default_value

        if value is None:
            # nothing to work with: the shape checks and the validate callback below all
            # describe a value that was actually given, so only the required check applies
            if self.required and not allow_none and raise_on_error:
                raise self._invalid_value_error(
                    f"{self.key} is required", translation_key="config_value_required"
                )
            self.value = None
            return self.value

        if isinstance(value, list) and not self.multi_value:
            if raise_on_error:
                raise self._invalid_value_error(f"{self.key} must be a single value")
            value = self.default_value
        if self.multi_value and not isinstance(value, list):
            if raise_on_error:
                raise self._invalid_value_error(f"value for {self.key} must be a list")
            value = self.default_value

        # (value can be None again here when a shape check above fell back to an empty default)
        if (
            self.type == ConfigEntryType.PAIRING_CODE
            and value is not None
            and not isinstance(value, list)
        ):
            try:
                value = self._parse_pairing_code(str(value))
            except ValueError:
                if raise_on_error:
                    raise
                value = self.default_value

        # handle some value type conversions caused by the serialization
        def convert_value(_value: _ConfigValueTypeSingle) -> _ConfigValueTypeSingle:
            if self.type == ConfigEntryType.FLOAT and isinstance(_value, int | str):
                return float(_value)
            if self.type == ConfigEntryType.INTEGER and isinstance(_value, float | str):
                return int(_value)
            if self.type == ConfigEntryType.BOOLEAN and isinstance(_value, str):
                return self._parse_bool_string(_value)
            if self.type == ConfigEntryType.BOOLEAN and isinstance(_value, int):
                return bool(_value)
            return _value

        # handle optional validation callback
        # (value can be None again here when a shape check fell back to an empty default)
        if value is not None and self.validate is not None and not (self.validate(value)):
            if raise_on_error:
                raise self._invalid_value_error(f"{value} is not a valid value for {self.key}")
            value = self.default_value

        try:
            if self.multi_value and value is not None:
                value = cast("_ConfigValueTypeMulti", value)
                value = [convert_value(x) for x in value]  # type: ignore[assignment]
            elif value is not None:
                value = cast("_ConfigValueTypeSingle", value)
                value = convert_value(value)
        except (ValueError, OverflowError) as err:
            if raise_on_error:
                raise self._invalid_value_error(
                    f"{value} is not a valid value for {self.key}"
                ) from err
            value = self.default_value

        self.value = value
        return self.value

    def check_offered(self, value: ConfigValueType, current: ConfigValueType = None) -> None:
        """
        Raise when a value is not one of the selectable options of this entry.

        Entries without options accept any value, and what the entry holds now stays valid
        (also each item of a multi-value entry), even when it is no longer offered.

        :param value: The parsed value.
        :param current: The value the entry holds now.
        """
        if not self.options or value is None:
            return
        offered = [option.value for option in self.options if not option.disabled]
        held = current if isinstance(current, list) else [current]
        values = value if isinstance(value, list) else [value]
        if any(item not in offered and item not in held for item in values):
            raise self._invalid_value_error(f"{value} is not a valid value for {self.key}")

    def get_splitted_values(self) -> tuple[str, ...] | list[tuple[str, ...]]:
        """Return split values for SPLITTED_STRING type."""
        if self.type != ConfigEntryType.SPLITTED_STRING:
            raise ValueError(f"{self.key} is not a SPLITTED_STRING")
        value = self.value or self.default_value
        if self.multi_value:
            assert isinstance(value, list)
            value = cast("list[str]", value)
            return [tuple(x.split(MULTI_VALUE_SPLITTER, 1)) for x in value]
        assert isinstance(value, str)
        return tuple(value.split(MULTI_VALUE_SPLITTER, 1))

    @staticmethod
    def _parse_bool_string(value: str) -> bool:
        """Map a stringified boolean (e.g. from an untyped API client) to its bool."""
        normalized = value.strip().lower()
        if normalized in ("true", "1", "on", "yes"):
            return True
        if normalized in ("false", "0", "off", "no"):
            return False
        raise ValueError(value)

    def _parse_pairing_code(self, value: str) -> str:
        """Strip separators and validate the code against `format`."""
        code = "".join(ch for ch in value if ch.isalnum())
        if not self.format:
            return code
        slots = [ch for ch in self.format if ch in "#X"]
        if len(code) != len(slots):
            raise self._invalid_value_error(f"{self.key} must be {len(slots)} characters")
        code = code.upper()
        for char, slot in zip(code, slots, strict=True):
            if slot == "#" and not (char.isascii() and char.isdigit()):
                raise self._invalid_value_error(f"{self.key} must contain only digits")
            if slot == "X" and not (char.isascii() and char.isalnum()):
                raise self._invalid_value_error(
                    f"{self.key} contains an invalid character: {char!r}"
                )
        return code

    def _invalid_value_error(
        self, message: str, translation_key: str | None = None
    ) -> InvalidConfigValueError:
        """Return the error that rejects a value for this entry, naming it by its label."""
        label = TranslatableText(
            f"{_localized_base(self.translation_key, self.key, 'config_entries')}.label",
            fallback=self.label or self.key,
            owner=self.translation_owner,
            params=self.translation_params,
        )
        return InvalidConfigValueError(
            message, translation_key=translation_key, translation_args=[label]
        )


@dataclass(kw_only=True)
class ConfigActionResult(DataClassDictMixin):
    """
    Outcome of a one-shot config action button press.

    Returned by ``handle_config_action`` to report what the action did: a message to show the
    user, and/or a url or a path of the provider's own page for the client to open once. It
    never carries config entries - an action is a one-off side effect, so the config form it was
    pressed from is left as it is. Raise from the handler instead to report that the action
    failed.
    """

    # message: human-readable outcome to show the user, and the English fallback whenever
    # translation_key is set - a client that receives neither a message nor a url reports a
    # generic success, so an unresolvable key with no message says nothing at all
    message: str | None = None
    # open_url: http(s) url the client opens once when it handles this result; a client ignores
    # any other scheme
    open_url: str | None = None
    # open_page: relative path (query allowed) inside the page the answering provider declares in
    # its manifest, which the client opens at that path
    open_page: str | None = None
    # translation_key: optional bare slug to localize the message; __post_serialize__ derives the
    # config_actions.<slug> group and resolves it owner-first then common (mirrors ProviderError)
    translation_key: str | None = None
    translation_args: list[Any] = field(default_factory=list)
    # translation_owner: owning namespace ("provider.<domain>"/"core.<domain>") consulted before
    # common; stamped by the server when it serves a result that does not already carry one
    translation_owner: str | None = None

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Localize `message` from translation_key when a resolver is active; strip machinery."""
        if self.translation_key:
            params = [str(a) for a in self.translation_args] if self.translation_args else None
            localized = resolve_translation(
                f"config_actions.{self.translation_key}",
                owner=self.translation_owner,
                params=params,
            )
            if localized is not None:
                d["message"] = localized
        if translations_active():
            d.pop("translation_key", None)
            d.pop("translation_args", None)
            d.pop("translation_owner", None)
        return d


@dataclass
class Config(DataClassDictMixin):
    """Base Configuration object."""

    values: dict[str, ConfigEntry]

    def get_value(self, key: str, default: ConfigValueType = None) -> ConfigValueType:
        """Return config value for given key."""
        try:
            config_value = self.values[key]
        except KeyError:
            return default
        if config_value.type == ConfigEntryType.SECURE_STRING and config_value.value:
            assert isinstance(config_value.value, str)
            assert DECRYPT_CALLBACK is not None
            return DECRYPT_CALLBACK(config_value.value)

        return config_value.value

    @classmethod
    def parse(
        cls,
        config_entries: Iterable[ConfigEntry],
        raw: dict[str, Any],
    ) -> Config:
        """Parse Config from the raw values (as stored in persistent storage)."""
        conf = cls.from_dict({**raw, "values": {}})
        owner = conf._translation_owner()  # noqa: SLF001 - own protected method on a same-class instance
        for entry in config_entries:
            # copy original entry to prevent mutation, and stamp the owner for string resolution
            copied = deepcopy(entry)
            copied.translation_owner = owner
            conf.values[entry.key] = copied
            copied.parse_value(
                raw.get("values", {}).get(entry.key),
                allow_none=True,
                raise_on_error=False,
            )
        return conf

    def _translation_owner(self) -> str | None:
        """Return the translations owner namespace for this config's entries (None = common)."""
        return None

    def to_raw(self) -> dict[str, Any]:
        """Return minimized/raw dict to store in persistent storage."""

        def _handle_value(
            value: ConfigEntry,
        ) -> ConfigValueType:
            if value.type == ConfigEntryType.SECURE_STRING:
                assert isinstance(value.value, str)
                assert ENCRYPT_CALLBACK is not None
                return ENCRYPT_CALLBACK(value.value)
            return value.value

        res = self.to_dict()
        res["values"] = {
            x.key: _handle_value(x)
            for x in self.values.values()
            if (x.value != x.default_value and x.type not in UI_ONLY)
        }
        return res

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Adjust dict object after it has been serialized."""
        for key, value in self.values.items():
            # drop all password values from the serialized dict
            # API consumers (including the frontend) are not allowed to retrieve it
            # (even if its encrypted) but they can only set it.
            if value.value and value.type == ConfigEntryType.SECURE_STRING:
                d["values"][key]["value"] = SECURE_STRING_SUBSTITUTE
        return d

    def update(self, update: dict[str, ConfigValueType]) -> set[str]:
        """Update Config with updated values."""
        changed_keys: set[str] = set()

        # root values (enabled, name)
        root_values = ("enabled", "name")
        for key in root_values:
            if key not in update:
                continue
            cur_val = getattr(self, key)
            new_val = update[key]
            if new_val == cur_val:
                continue
            setattr(self, key, new_val)
            changed_keys.add(key)

        for key, new_val in update.items():
            if key in root_values:
                continue
            if key not in self.values:
                continue
            cur_val = self.values[key].value if key in self.values else None
            # parse entry to do type validation
            parsed_val = self.values[key].parse_value(new_val)
            if cur_val != parsed_val:
                if new_val is not None:
                    # only a new choice must be one the entry offers; what is stored stays
                    self.values[key].check_offered(parsed_val, cur_val)
                changed_keys.add(f"values/{key}")

        return changed_keys

    def validate(self) -> None:
        """Validate if configuration is valid."""
        # For now we just use the parse method to check for not allowed None values
        # this can be extended later
        entries = list(self.values.values())
        for entry in entries:
            # an entry whose dependency is unmet renders disabled, so there is no way to
            # give it a value - demanding one would make the config permanently unsavable
            entry.parse_value(entry.value, allow_none=not entry.dependency_met(entries))


@dataclass
class ProviderError(DataClassDictMixin):
    """Structured, localizable error describing why a provider failed to load."""

    error_code: int  # MusicAssistantError.error_code; 999 for non-MusicAssistant exceptions
    message: str
    # translation_key: optional bare slug to localize the message; __post_serialize__ derives the
    # errors.<slug> group and resolves it owner-first then common (mirrors ErrorResultMessage)
    translation_key: str | None = None
    translation_args: list[Any] = field(default_factory=list)
    # translation_owner: owning namespace ("provider.<domain>"/"core.<domain>") consulted before
    # common — set when a provider/controller defines its own message for the key
    translation_owner: str | None = None

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Localize `message` from translation_key when a resolver is active; strip machinery."""
        if self.translation_key:
            params = [str(a) for a in self.translation_args] if self.translation_args else None
            localized = resolve_translation(
                f"errors.{self.translation_key}", owner=self.translation_owner, params=params
            )
            if localized is not None:
                d["message"] = localized
        if translations_active():
            d.pop("translation_key", None)
            d.pop("translation_args", None)
            d.pop("translation_owner", None)
        return d


@dataclass
class ProviderConfig(Config):
    """Provider(instance) Configuration."""

    type: ProviderType
    domain: str
    instance_id: str
    # enabled: boolean to indicate if the provider is enabled
    enabled: bool = True
    # name: an (optional) custom name for this provider instance/config
    name: str | None = None
    # default_name: default name to use/persist when there is no name set by the user
    default_name: str | None = None
    # last_error: structured error if the provider could not be setup with this config
    last_error: ProviderError | None = None
    # access: who this instance serves. None = no record: a legacy config, or a provider type
    # where ownership is meaningless (player/metadata/...); treated as visible to everyone.
    # Unlike setup_data this is both persisted AND served over the api.
    access: ProviderAccess | None = None
    # status: load/lifecycle status, derived and stamped server-side on the api read path.
    # Never persisted (see to_raw) and not set during normal config save/load.
    status: ProviderStatus | None = None
    # setup_data: values collected by the (re)configure setup flow (credentials, tokens, pairing
    # data), owned exclusively by the setup flows. Persisted to storage but NEVER serialized over
    # the API. Any secrets in here are pre-encrypted by the server before they are stored; the
    # models keep the value as-is and do not encrypt/decrypt anything themselves.
    setup_data: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def __pre_deserialize__(cls, d: dict[Any, Any]) -> dict[Any, Any]:
        """Coerce a legacy string last_error (from older settings.json) into a ProviderError."""
        last_error = d.get("last_error")
        if isinstance(last_error, str):
            d["last_error"] = {"error_code": 999, "message": last_error}
        return d

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Drop the storage-only setup_data from the api payload; keep the base behavior."""
        d = super().__post_serialize__(d)
        d.pop("setup_data", None)
        return d

    def to_raw(self) -> dict[str, Any]:
        """Return minimized/raw dict to store; status is dropped, setup_data is persisted."""
        res = super().to_raw()
        res.pop("status", None)
        res["setup_data"] = self.setup_data
        return res

    def _translation_owner(self) -> str | None:
        return f"provider.{self.domain}"


@dataclass
class PlayerConfig(Config):
    """Player Configuration."""

    provider: str
    player_id: str
    # enabled: boolean to indicate if the player is enabled
    enabled: bool = True
    # name: an (optional) custom name for this player
    name: str | None = None
    # default_name: default name to use/persist when there is no name set by the user
    default_name: str | None = None
    # player_type: type of player (player, protocol, group etc.)
    player_type: PlayerType = PlayerType.PLAYER
    # setup_data: values collected by the (re)configure setup flow (credentials, tokens, pairing
    # data), owned exclusively by the setup flows. Persisted to storage but NEVER serialized over
    # the API. Any secrets in here are pre-encrypted by the server before they are stored; the
    # models keep the value as-is and do not encrypt/decrypt anything themselves.
    setup_data: dict[str, Any] = field(default_factory=dict)

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Drop the storage-only setup_data from the api payload; keep the base behavior."""
        d = super().__post_serialize__(d)
        d.pop("setup_data", None)
        return d

    def to_raw(self) -> dict[str, Any]:
        """Return minimized/raw dict to store; setup_data is persisted, not exposed via the api."""
        res = super().to_raw()
        res["setup_data"] = self.setup_data
        return res

    def _translation_owner(self) -> str | None:
        return f"provider.{self.provider}"


@dataclass
class PlayerQueueConfig(Config):
    """PlayerQueue Configuration."""

    queue_id: str

    def __post_serialize__(self, d: dict[str, Any]) -> dict[str, Any]:
        """Name the queue by the id API clients know it by; keep the base behavior."""
        d = super().__post_serialize__(d)
        d["queue_id"] = client_queue_id(d["queue_id"])
        return d

    def _translation_owner(self) -> str | None:
        # queue config entries are owned by the player_queues core controller's strings
        return "core.player_queues"


@dataclass
class CoreConfig(Config):
    """CoreController Configuration."""

    domain: str  # domain/name of the core module
    # last_error: an optional error message if the module could not be setup with this config
    last_error: str | None = None

    def _translation_owner(self) -> str | None:
        return f"core.{self.domain}"
