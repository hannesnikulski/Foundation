"""Finds the built-in models and the custom ones in a package."""

import importlib
import inspect
import pkgutil
from dataclasses import dataclass, field
from types import ModuleType

from foundation.optimization import builtin
from foundation.optimization.model import Model


@dataclass
class DiscoveredModels:
    models: dict[str, type[Model]] = field(default_factory=dict)  # by name
    errors: dict[str, str] = field(default_factory=dict)  # by module or model

    def add_module(self, module: ModuleType) -> None:
        for model in vars(module).values():
            if _is_model_of(model, module):
                self._add_model(model)

    def _add_model(self, model: type[Model]) -> None:
        name = model.get_name()
        if name in self.models:
            self.errors[f"{model.__module__}.{model.__name__}"] = (
                f"There already is a model called “{name}”."
            )
        else:
            self.models[name] = model


def discover_models(package: ModuleType) -> DiscoveredModels:
    """All models. A broken file is reported and does not affect the others."""
    found = DiscoveredModels()
    found.add_module(builtin)
    importlib.invalidate_caches()  # finds files that were added while running
    for info in pkgutil.iter_modules(package.__path__, f"{package.__name__}."):
        try:
            found.add_module(importlib.import_module(info.name))
        except Exception as error:  # noqa: BLE001
            found.errors[info.name] = f"{type(error).__name__}: {error}"
    return found


def _is_model_of(value: object, module: ModuleType) -> bool:
    return (
        inspect.isclass(value)
        and issubclass(value, Model)
        and not inspect.isabstract(value)
        and value.__module__ == module.__name__  # not just imported there
    )
