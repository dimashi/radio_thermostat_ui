from __future__ import annotations

import ast
import importlib.machinery
import importlib.metadata
import importlib.util
import logging
import re
import sys
from modulefinder import ModuleFinder
from pathlib import Path

import tomllib

if __package__:
    from .base_dependency_analyzer import BaseDependencyAnalyzer
else:
    from base_dependency_analyzer import BaseDependencyAnalyzer

logger = logging.getLogger(__name__)


class _DiagnosticModuleFinder(ModuleFinder):
    def find_module(self, name, path, parent=None):
        try:
            return super().find_module(name, path, parent)
        except AttributeError as error:
            spec = importlib.machinery.PathFinder.find_spec(name, path)
            if spec is not None and spec.loader is None:
                module_name = f"{parent.__name__}.{name}" if parent else name
                raise ImportError(
                    f"namespace package {module_name!r} resolved with loader=None"
                ) from error
            raise


class PythonDependencyAnalyzer(BaseDependencyAnalyzer):
    def __init__(self, root_path: Path, asset_extensions: map | None = None):
        super().__init__(root_path)
        if asset_extensions is None:
            self.asset_extensions = {".html": "client/"}
        else:
            self.asset_extensions = asset_extensions
        
        self.python_files: set[Path] = set()
        self.asset_files: set[Path] = set()
        self.referenced_files: set[Path] = set()
        self.external_imports: set[str] = set()
        self.missing_references: list[tuple[Path, str]] = []

    def find_local_python_files(
        self,
        config_file_name: str | Path = "config/config.toml",
    ):
        """Discover reachable local modules with Python's import resolver."""
        entrypoint = self.src_path / "thermo_ui_app.py"
        if entrypoint.exists():
            sys.path.insert(0, str(self.src_path))
            finder = _DiagnosticModuleFinder()
            try:
                finder.run_script(str(entrypoint))
                config_path = self.src_path / config_file_name
                if config_path.exists():
                    self.referenced_files.add(config_path.resolve())
                    with config_path.open("rb") as config_file:
                        config = tomllib.load(config_file)
                    for instance in config.get("instances", {}).values():
                        module_name = instance.get("module")
                        if module_name:
                            self._add_configured_module_dependencies(
                                finder, module_name
                            )
            except (FileNotFoundError, ImportError, ModuleNotFoundError, AttributeError):
                logger.exception(
                    "ModuleFinder failed while analyzing %s and configured modules",
                    entrypoint,
                )
                raise

            for mod in finder.modules.values():
                if not mod.__file__:
                    continue
                mod_path = Path(mod.__file__).resolve()
                if str(self.src_path) in str(mod_path):
                    self.python_files.add(mod_path)

    def _add_configured_module_dependencies(
        self,
        finder: ModuleFinder,
        module_name: str,
    ) -> None:
        try:
            spec = importlib.util.find_spec(module_name)
        except (ImportError, ModuleNotFoundError) as error:
            raise ImportError(
                f"Configured module {module_name!r} could not be resolved"
            ) from error

        if spec is None:
            raise ImportError(
                f"Configured module {module_name!r} could not be resolved"
            )

        spec_paths = []
        if spec.origin:
            spec_paths.append(spec.origin)
        if spec.submodule_search_locations:
            spec_paths.extend(spec.submodule_search_locations)

        if any(self._is_under_src(Path(path)) for path in spec_paths):
            finder.import_hook(module_name)
            return

        package_names = self._find_distribution_names(
            module_name,
            spec.origin,
        )
        self.external_imports.update(package_names)

    def _is_under_src(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self.src_path)
            return True
        except ValueError:
            return False

    def _find_distribution_names(
        self,
        module_name: str,
        module_origin: str | None,
    ) -> set[str]:
        if module_origin is None:
            raise ImportError(
                f"Configured module {module_name!r} has no installed module file"
            )

        top_level_package = module_name.split(".", maxsplit=1)[0]
        candidates = importlib.metadata.packages_distributions().get(
            top_level_package,
            [],
        )
        resolved_origin = Path(module_origin).resolve()
        distribution_names = set()

        for candidate in candidates:
            distribution = importlib.metadata.distribution(candidate)
            files = distribution.files or ()
            owns_module = any(
                Path(distribution.locate_file(file)).resolve() == resolved_origin
                for file in files
            )
            if owns_module:
                distribution_name = distribution.metadata.get("Name")
                if distribution_name:
                    distribution_names.add(distribution_name)

        if not distribution_names and len(candidates) == 1:
            distribution = importlib.metadata.distribution(candidates[0])
            distribution_name = distribution.metadata.get("Name")
            if distribution_name:
                distribution_names.add(distribution_name)

        if not distribution_names:
            raise ImportError(
                f"Could not find an installed distribution for configured module "
                f"{module_name!r}"
            )

        return distribution_names

    def extract_imports(self, file_path: Path) -> set[str]:
        """Extract top-level imports from a Python file."""
        imports = set()
        local_module_names = self._get_local_module_names()
        stdlib_module_names = set(sys.stdlib_module_names)

        try:
            with open(file_path, "r", encoding="utf-8") as handle:
                tree = ast.parse(handle.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        module_name = alias.name.split(".")[0]
                        if module_name in local_module_names or module_name in stdlib_module_names:
                            continue
                        imports.add(module_name)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    module_name = node.module.split(".")[0]
                    if module_name in local_module_names or module_name in stdlib_module_names:
                        continue
                    imports.add(module_name)
        except (OSError, SyntaxError):
            pass
        return imports

    def _get_local_module_names(self) -> set[str]:
        """Return local module names resolved under the repository root."""
        local_names: set[str] = set()
        root_path = self.src_path

        for py_file in self.python_files:
            try:
                relative_path = py_file.resolve().relative_to(root_path)
            except ValueError:
                continue

            parts = [part for part in relative_path.parts if part != "__init__.py"]
            if not parts:
                continue

            if parts[-1].endswith(".py"):
                parts = parts[:-1]

            if not parts:
                continue

            for index in range(1, len(parts) + 1):
                local_names.add(".".join(parts[:index]))

        return local_names

    def analyze_python_imports(self):
        """Collect external imports from the discovered Python files."""
        for py_file in self.python_files:
            self.external_imports.update(self.extract_imports(py_file))

    def find_asset_files(self):
        """Find asset references in Python files and collect matching files."""
        for py_file in self.python_files:
            try:
                with open(py_file, "r", encoding="utf-8") as handle:
                    tree = ast.parse(handle.read())
            except (OSError, SyntaxError):
                continue

            for node in ast.walk(tree):
                if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                    continue
                ref = node.value.strip()
                for ext, sub_dir in self.asset_extensions.items():
                    if ref.endswith(ext):
                        resolved = self._resolve_reference(ref, sub_dir)
                        if resolved:
                            self.asset_files.add(resolved)
                        else:
                            self.missing_references.append((py_file, ref))

    def get_used_requirements(self, requirements_file: Path) -> list[str]:
        """Filter requirements.txt to only include used packages."""
        with open(requirements_file, "r", encoding="utf-8") as handle:
            all_requirements = [line.strip() for line in handle if line.strip() and not line.startswith("#")]

        normalized_imports = {
            re.sub(r"[-_.]+", "-", name).lower() for name in self.external_imports
        }
        used_requirements = []
        for req in all_requirements:
            package_name = req.split("[")[0]
            package_name = re.split(r'[<>=!]', package_name)[0].strip().lower()
            package_name = re.sub(r"[-_.]+", "-", package_name)
            if package_name in normalized_imports:
                used_requirements.append(req)

        return used_requirements

    def generate_requirements_minimal(self, output_path: Path, used_requirements: list[str]):
        """Generate a minimal requirements file."""
        with open(output_path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(used_requirements) + "\n")
