"""Regression tests for V1 code-content packaging and archive classification."""

import os
from pathlib import Path, PurePosixPath
from types import ModuleType, SimpleNamespace

from metaflow.packaging_sys import ContentType, MFCONTENT_MARKER
from metaflow.packaging_sys import MetaflowCodeContentV1Base
from metaflow.packaging_sys.v1 import MetaflowCodeContentV1


class _MembersBackend:
    @classmethod
    def cls_list_members(cls, archive):
        return archive

    @classmethod
    def cls_member_name(cls, member):
        return member

    @classmethod
    def cls_has_member(cls, archive, name):
        return any(
            member.replace("\\", "/") == name.replace("\\", "/") for member in archive
        )


def test_add_module_prefers_package_path_over_init_file(monkeypatch, tmp_path):
    content = object.__new__(MetaflowCodeContentV1)
    content._modules = {}
    content._files_from_modules = {}

    package_dir = tmp_path / "regular_pkg"
    package_dir.mkdir()
    module = ModuleType("regular_pkg")
    module.__file__ = str(package_dir / "__init__.py")
    module.__path__ = [str(package_dir)]
    module.__spec__ = SimpleNamespace(submodule_search_locations=module.__path__)
    monkeypatch.setattr(content, "_module_files", lambda name, paths: [])

    content.add_module(module)

    assert content._modules["regular_pkg"].root_paths == {
        package_dir.resolve().as_posix()
    }


def test_module_files_uses_top_level_distribution_and_nested_archive_paths(
    monkeypatch, tmp_path
):
    content = object.__new__(MetaflowCodeContentV1)
    content._distmetainfo = {}
    content._metaflow_root = str(tmp_path)
    package_root = tmp_path / "site-packages" / "pkg" / "sub"
    package_root.mkdir(parents=True)

    dist = SimpleNamespace(
        metadata={"Name": "example-dist"},
        files=[
            PurePosixPath("pkg/sub/__init__.py"),
            PurePosixPath("pkg/sub/child.py"),
        ],
        read_text=lambda name: "",
        locate_file=lambda path: tmp_path / "site-packages" / Path(path),
    )
    monkeypatch.setattr(
        "metaflow.packaging_sys.v1.modules_to_distributions",
        lambda: {"pkg": [dist]},
    )

    files = list(content._module_files("pkg.sub", {package_root.as_posix()}))
    archive_names = {archive for _, archive in files}

    assert archive_names == {
        os.path.join(".mf_code", "pkg", "sub", "__init__.py"),
        os.path.join(".mf_code", "pkg", "sub", "child.py"),
    }


def test_module_files_uses_nested_path_for_non_distribution_package(tmp_path):
    content = object.__new__(MetaflowCodeContentV1)
    content._distmetainfo = {}
    content._metaflow_root = str(tmp_path)
    package_root = tmp_path / "pkg" / "sub"
    package_root.mkdir(parents=True)
    (package_root / "__init__.py").write_text("", encoding="utf-8")
    (package_root / "child.py").write_text("", encoding="utf-8")

    files = list(content._module_files("pkg.sub", {package_root.as_posix()}))
    archive_names = {archive for _, archive in files}

    assert os.path.join(".mf_code", "pkg", "sub", "child.py") in archive_names
    assert all("pkg.sub" not in archive for archive in archive_names)


def test_v1_archive_content_classification_does_not_leak_metadata_or_modules():
    archive = [
        MFCONTENT_MARKER,
        ".mf_meta/INFO",
        ".mf_code/metaflow.py",
        ".mf_code/pkg/mod.py",
        "flow.py",
    ]
    info = {"module_files": [".mf_code/pkg/mod.py"]}
    all_types = ContentType.ALL_CONTENT.value

    assert set(
        MetaflowCodeContentV1Base.get_archive_content_members_impl(
            info, archive, all_types, _MembersBackend
        )
    ) == set(archive)

    code_only = MetaflowCodeContentV1Base.get_archive_content_members_impl(
        info, archive, ContentType.CODE_CONTENT.value, _MembersBackend
    )
    assert code_only == [".mf_code/metaflow.py"]

    module_only = MetaflowCodeContentV1Base.get_archive_content_members_impl(
        info, archive, ContentType.MODULE_CONTENT.value, _MembersBackend
    )
    assert module_only == [".mf_code/pkg/mod.py"]

    user_only = MetaflowCodeContentV1Base.get_archive_content_members_impl(
        info, archive, ContentType.USER_CONTENT.value, _MembersBackend
    )
    assert user_only == ["flow.py"]


def test_v1_module_archive_filename_uses_code_directory():
    archive = [".mf_code/pkg/mod.py"]
    result = MetaflowCodeContentV1Base.get_archive_filename_impl(
        {},
        archive,
        os.path.join("pkg", "mod.py"),
        ContentType.MODULE_CONTENT,
        _MembersBackend,
    )
    assert result == os.path.join(".mf_code", "pkg", "mod.py")
