"""Configuration component: sources, builder and typed configuration access."""

from nexora.configuration.base_configuration_provider import (
    BaseConfigurationProvider,
)
from nexora.configuration.base_source import BaseSource
from nexora.configuration.configuration_builder import (
    ConfigurationBuilder,
)
from nexora.configuration.configuration_provider import (
    ConfigurationProvider,
)
from nexora.configuration.database import (
    DatabaseSource,
    SettingModel,
    SettingsRepository,
)
from nexora.configuration.entry import Entry
from nexora.configuration.environment_variables import EnvironmentVariablesSource
from nexora.configuration.json_file import JsonFileSource
from nexora.configuration.key_normalizer import KeyNormalizer

__all__ = [
    "BaseConfigurationProvider",
    "BaseSource",
    "ConfigurationBuilder",
    "ConfigurationProvider",
    "DatabaseSource",
    "Entry",
    "EnvironmentVariablesSource",
    "JsonFileSource",
    "KeyNormalizer",
    "SettingModel",
    "SettingsRepository",
]
