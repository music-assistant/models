"""Authentication models for Music Assistant API."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from mashumaro.mixins.orjson import DataClassORJSONMixin


class UserRole(StrEnum):
    """
    The role ids of the builtin user roles.

    A role is identified by its (string) id, of which these are the builtin roles.
    Admins may create custom roles as well, so User.role is a plain string
    and not limited to these values.
    """

    ADMIN = "admin"
    USER = "user"
    GUEST = "guest"
    SERVICE = "service"


class AuthProviderType(StrEnum):
    """Authentication provider type enum."""

    BUILTIN = "builtin"
    HOME_ASSISTANT = "homeassistant"
    OIDC = "oidc"
    APPLE = "apple"
    GOOGLE = "google"

    # fallback
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, value: object) -> AuthProviderType:  # noqa: ARG003
        """
        Return UNKNOWN if an unknown value is provided.

        An unknown value must never read as BUILTIN: that would present an identity
        from a newer sign-in method as a password account.
        """
        return cls.UNKNOWN


class Scope(StrEnum):
    """Scope enum for fine grained access to (parts of) the API."""

    ALL = "*"
    LIBRARY_READ = "library.read"
    LIBRARY_WRITE = "library.write"
    LIBRARY_MANAGE = "library.manage"
    PLAYERS_READ = "players.read"
    PLAYERS_CONTROL = "players.control"
    QUEUES_READ = "queues.read"
    QUEUES_CONTROL = "queues.control"
    PROVIDERS_READ = "providers.read"
    CONFIG_PLAYERS_READ = "config.players.read"
    CONFIG_PLAYERS_WRITE = "config.players.write"
    CONFIG_PROVIDERS_READ = "config.providers.read"
    CONFIG_PROVIDERS_WRITE = "config.providers.write"
    CONFIG_PROVIDERS_OWN = "config.providers.own"
    CONFIG_CORE_READ = "config.core.read"
    CONFIG_CORE_WRITE = "config.core.write"
    USERS_READ = "users.read"
    USERS_MANAGE = "users.manage"
    USERS_IMPERSONATE = "users.impersonate"
    USERS_INVITE = "users.invite"
    SYSTEM_READ = "system.read"
    SYSTEM_MANAGE = "system.manage"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, value: object) -> Scope:  # noqa: ARG003
        """Return UNKNOWN (which grants no access) if an unknown value is provided."""
        return cls.UNKNOWN


@dataclass
class User(DataClassORJSONMixin):
    """User model."""

    user_id: str
    username: str
    # the id of the role assigned to the user (see UserRole for the builtin roles)
    role: str
    enabled: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    display_name: str | None = None
    avatar_url: str | None = None
    preferences: dict[str, Any] = field(default_factory=dict)
    provider_filter: list[str] = field(default_factory=list)
    player_filter: list[str] = field(default_factory=list)
    allow_explicit: bool = True
    # set by an administrator; an identity provider that verified this address signs the user in
    email: str | None = None
    has_password: bool = True
    # the ways the user can sign in: "password", "passkey" and the id of each sign-in method with
    # a linked identity; only filled when users are listed for an administrator
    login_methods: list[str] = field(default_factory=list)


@dataclass
class UserSummary(DataClassORJSONMixin):
    """The public face of a user account, safe to serve to every member."""

    user_id: str
    username: str
    display_name: str | None = None
    avatar_url: str | None = None

    @classmethod
    def from_user(cls, user: User) -> UserSummary:
        """Return the summary of the given user account."""
        return cls(
            user_id=user.user_id,
            username=user.username,
            display_name=user.display_name,
            avatar_url=user.avatar_url,
        )


@dataclass
class Role(DataClassORJSONMixin):
    """A user role: a named set of scopes."""

    role_id: str
    name: str
    scopes: list[Scope] = field(default_factory=list)
    # builtin roles ship with Music Assistant and can not be changed or removed
    builtin: bool = False


@dataclass
class UserAuthProvider(DataClassORJSONMixin):
    """Link between a User and an Authentication Provider."""

    link_id: str
    user_id: str
    provider_type: AuthProviderType
    provider_user_id: str  # The user ID from the provider (e.g., HA user ID)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class UserIdentity(DataClassORJSONMixin):
    """An account at an identity provider that a user signs in with."""

    identity_id: str
    user_id: str
    provider_type: AuthProviderType
    # "homeassistant" or the instance id of the auth provider that verified the identity
    provider_id: str
    # name of that provider, as on its sign-in button
    provider_name: str
    issuer: str
    # the profile the identity provider gave at the last sign-in
    email: str | None = None
    email_verified: bool = False
    display_name: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_login_at: datetime | None = None


@dataclass
class PasskeyInfo(DataClassORJSONMixin):
    """A passkey that a user signs in with."""

    credential_id: str
    user_id: str
    # WebAuthn relying party id: the host name the passkey works on
    rp_id: str
    name: str
    # False when the server is not reachable at rp_id (any more)
    usable: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_used_at: datetime | None = None


@dataclass
class DeviceSignIn(DataClassORJSONMixin):
    """A sign-in that a device started, for a signed-in user to approve on another device."""

    # secret of the device, which it asks the outcome with
    device_code: str
    # short code that the device shows and the user approves
    user_code: str
    # link for a QR code: opens the web app with the user code filled in
    verification_url: str
    # seconds until the sign-in expires
    expires_in: int
    # seconds the device waits between two polls
    interval: int


@dataclass
class DeviceSignInRequest(DataClassORJSONMixin):
    """The sign-in of a device as the user who is asked to approve it gets to see it."""

    user_code: str
    # name that the device gave itself
    device_name: str
    # seconds until the sign-in expires
    expires_in: int


@dataclass
class SignInMethod(DataClassORJSONMixin):
    """A way to sign in that the login page can offer next to the password form."""

    # "homeassistant" or the instance id of an auth provider
    provider_id: str
    # a plain string on purpose: an older client must never coerce a newer type
    provider_type: str
    # label of the sign-in button
    name: str
    # icon name or a preset slug, never a URL
    icon: str
    requires_redirect: bool = True
    available: bool = True
    # translation key that tells why the method is not available right now
    unavailable_reason: str | None = None
    # the method also works for the remote app (app.music-assistant.io)
    supports_remote_app: bool = False


@dataclass
class SignInOptions(DataClassORJSONMixin):
    """Everything a client needs to render the login page."""

    methods: list[SignInMethod] = field(default_factory=list)
    password_enabled: bool = True
    # sign-in method to start right away instead of showing the login page
    auto_launch_provider_id: str | None = None
    # WebAuthn relying party id for passkeys on this connection: a client on that host name can
    # create and use one itself; None when the connection has none
    passkey_rp_id: str | None = None


@dataclass
class AuthPolicy(DataClassORJSONMixin):
    """The sign-in policy of the server, as an administrator sets it."""

    # users may sign in with their username and password
    password_login_enabled: bool = True
    # sign-in method the login page starts right away
    auto_launch_provider_id: str | None = None
    # password sign-in can be switched off right now
    can_disable_password_login: bool = False
    # translation key that tells why password sign-in cannot be switched off
    cannot_disable_reason: str | None = None


@dataclass
class AuthToken(DataClassORJSONMixin):
    """Authentication token model."""

    token_id: str
    user_id: str
    token_hash: str
    name: str
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    expires_at: datetime | None = None
    last_used_at: datetime | None = None
    is_long_lived: bool = False
