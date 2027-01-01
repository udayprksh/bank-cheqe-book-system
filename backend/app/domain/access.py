from enum import StrEnum


class Role(StrEnum):
    BRANCH = "BRANCH"
    ADMIN = "ADMIN"


class UserStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    LOCKED = "LOCKED"
