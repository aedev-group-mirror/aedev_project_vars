""" unit tests for the aedev.project_vars portion. """
import os
import shutil
import warnings

from typing import Any
from unittest.mock import patch

import pytest
import setuptools

from packaging.version import Version

from ae.base import (
    in_wd, norm_path, os_path_basename, os_path_dirname, os_path_isdir, os_path_isfile, os_path_join, os_path_relpath,
    os_path_splitext, read_file, write_bin_file, write_file)
from ae.managed_files import TEMPLATE_PLACEHOLDER_ID_PREFIX
from aedev.base import (
    APP_PRJ, COMMIT_MSG_FILE_NAME, DEF_PROJECT_PARENT_FOLDER, DJANGO_PRJ, DOCS_FOLDER, MODULE_PRJ, NO_PRJ,
    PACKAGE_PRJ, PARENT_PRJ, PLAYGROUND_PRJ, ROOT_PRJ, TEMPLATES_FOLDER, TESTS_FOLDER, VERSION_PREFIX, VERSION_QUOTE,
    code_file_title)
from aedev.commands import git_clone


from aedev.project_vars import (
    ENV_VAR_NAME_PREFIX, PDV_MIN_PYTHON_VERSION, PDV_NULL_VERSION, PDV_PARENT_FOLDERS,
    PDV_REQ_DEV_FILE_NAME, PDV_REQ_FILE_NAME, PDV_TEMPLATES_FOLDER, PDV_repo_domain,
    find_extra_modules, frozen_req_file_path, increment_version, latest_remote_version,
    main_file_path, pdv_default_values, pdv_env_values,
    project_name_guess, project_owner_name_version,
    replace_file_version, root_packages_masks, skip_files_lean_web, skip_files_migrations,
    ProjectDevVars)


tst_namespace = "namespace"
tst_portion_name = "portion"
tst_project_name = tst_namespace + '_' + tst_portion_name


@pytest.fixture
def new_prj_path(tmp_path) -> str:
    """ create a temporary parent folder with not existing project root path. """
    parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
    os.makedirs(parent_dir)
    return os_path_join(parent_dir, tst_project_name)


@pytest.fixture
def empty_prj_path(new_prj_path) -> str:
    """ create a temporary parent folder with an empty project root path/folder underneath. """
    os.makedirs(new_prj_path)
    return new_prj_path


def test_pdv_parent_folders():
    assert DEF_PROJECT_PARENT_FOLDER in PDV_PARENT_FOLDERS


class TestHelpers:
    """ test helper functions """
    def test_find_extra_modules(self):
        assert 'setup' in find_extra_modules("", TEMPLATES_FOLDER)
        assert 'setup' in find_extra_modules(os.getcwd(), TESTS_FOLDER)
        assert 'aedev.project_vars' in find_extra_modules("", "")
        assert 'tests.test_project_vars' in find_extra_modules("", "")
        assert 'project_vars' in find_extra_modules(os_path_join(os.getcwd(), 'aedev'), "")
        assert find_extra_modules(os_path_join(os.getcwd(), 'aedev'), "") == ['project_vars']
        assert find_extra_modules(os_path_join(os.getcwd(), 'aedev', 'project_vars'), "") == []

    def test_find_extra_modules_with_py_init(self, tmp_path):
        parent_dir = os_path_join(str(tmp_path), PDV_PARENT_FOLDERS[0])
        tst_mod = "tst_mod"
        write_file(os_path_join(parent_dir, '__init__' + '.py'), "# test __init__" + '.py', make_dirs=True)
        write_file(os_path_join(parent_dir, tst_mod + '.py'), "# test module")

        assert 'setup' in find_extra_modules("", "")
        assert 'aedev.project_vars' in find_extra_modules("", "")
        assert find_extra_modules(parent_dir, "") == [tst_mod]

    def test_frozen_req_file_path(self, tmp_path):
        file_path_stub, file_ext = os_path_splitext(PDV_REQ_FILE_NAME)
        frozen_file_path = file_path_stub + '_frozen' + file_ext
        with in_wd(str(tmp_path)):
            assert frozen_req_file_path() == PDV_REQ_FILE_NAME

            assert frozen_req_file_path(strict=True) == ""

            write_file(frozen_file_path, "")
            assert frozen_req_file_path() == frozen_file_path

            fil_nam = 'xyz' + "." + 'abc'
            write_bin_file(fil_nam, b"")
            assert frozen_req_file_path(req_file_path=norm_path(fil_nam)) == os_path_join(str(tmp_path), fil_nam)

    def test_increment_version(self):
        assert increment_version("") == ""
        assert increment_version("0.0.1") == "0.0.2"
        assert increment_version("9999.9999.9999") == "9999.9999.10000"

        assert increment_version(PDV_NULL_VERSION, increment_part=0) == PDV_NULL_VERSION
        assert increment_version(PDV_NULL_VERSION, increment_part=1) == "1.3.0"
        assert increment_version(PDV_NULL_VERSION, increment_part=2) == "0.4.0"
        # noinspection PyArgumentEqualDefault
        assert increment_version(PDV_NULL_VERSION, increment_part=3) == "0.3.1"

        assert increment_version(("0", "1", "2"), increment_part=0) == "0.1.2"
        assert increment_version(("0", "1", "2"), increment_part=1) == "1.1.2"
        assert increment_version(("0", "1", "2"), increment_part=2) == "0.2.2"
        assert increment_version(("0", "1", "2")) == "0.1.3"

        assert increment_version(PDV_NULL_VERSION, increment_part=-1) == PDV_NULL_VERSION
        assert increment_version(PDV_NULL_VERSION, increment_part=4) == PDV_NULL_VERSION

    def test_latest_remote_version(self, tmp_path):
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        os.makedirs(parent_dir)
        project_path = git_clone(f"https://gitlab.com/ae-group", 'ae_base',
                                 branch_or_tag="v0.3.60", parent_path=parent_dir)
        assert project_path
        pdv = ProjectDevVars(project_path=project_path)  # 1st clone done only to determine the latest remote version

        remote_ver = latest_remote_version(pdv, increment_part=0)

        assert Version(remote_ver)

        shutil.rmtree(project_path)  # prepare 2nd clone with latest version
        project_path = git_clone(f"https://gitlab.com/ae-group", 'ae_base',
                                 branch_or_tag=f"v{remote_ver}", parent_path=parent_dir)
        assert project_path, f"git_clone-error {remote_ver=}"
        pdv = ProjectDevVars(project_path=project_path)

        assert Version(latest_remote_version(pdv)) > Version(pdv['NULL_VERSION'])
        assert Version(latest_remote_version(pdv)) > Version(pdv['project_version'])
        assert Version(remote_ver) == Version(pdv['project_version'])
        assert remote_ver == pdv['project_version']

        # test also the local version of ae.base if available in a sister project root
        if os_path_isdir(project_path := os_path_join("..", 'ae_base')):
            pdv = ProjectDevVars(project_path=project_path)

            assert Version(latest_remote_version(pdv)) > Version(pdv['NULL_VERSION'])
            assert Version(latest_remote_version(pdv)) > Version(pdv['project_version'])
            assert Version(latest_remote_version(pdv, increment_part=0)) == Version(pdv['project_version'])

    def test_main_file_path(self):
        cwd = os.getcwd()

        assert main_file_path("prj", APP_PRJ) == os_path_join(cwd, "prj", 'main' + '.py')
        assert main_file_path("prj", DJANGO_PRJ) == os_path_join(cwd, "prj", "prj", '__init__' + '.py')
        assert main_file_path("prj", MODULE_PRJ) == os_path_join(cwd, "prj", "prj" + '.py')
        assert main_file_path("prj", NO_PRJ) == os_path_join(cwd, "prj", "prj" + '.py')
        assert main_file_path("prj", PACKAGE_PRJ) == os_path_join(cwd, "prj", "prj", '__init__' + '.py')
        assert main_file_path("prj", PARENT_PRJ) == os_path_join(cwd, "prj", "prj" + '.py')
        assert main_file_path("prj", PLAYGROUND_PRJ) == os_path_join(cwd, "prj", "prj" + '.py')
        assert main_file_path("nsn_nsn", ROOT_PRJ, "nsn") == os_path_join(cwd, "nsn_nsn", "nsn", "nsn", 
                                                                          '__init__' + '.py')

        assert main_file_path("prj", APP_PRJ, "nsn") == os_path_join(cwd, "prj", "nsn", 'main' + '.py')
        assert main_file_path("nsn_prj", DJANGO_PRJ, "nsn") == os_path_join(cwd, "nsn_prj", "nsn", "prj", 
                                                                            '__init__' + '.py')
        assert main_file_path("nsn_prj", MODULE_PRJ, "nsn") == os_path_join(cwd, "nsn_prj", "nsn", "prj" + '.py')
        assert main_file_path("nsn_prj", NO_PRJ, "nsn") == os_path_join(cwd, "nsn_prj", "nsn", "prj" + '.py')
        assert main_file_path("nsn_prj", PACKAGE_PRJ, "nsn") == os_path_join(cwd, "nsn_prj", "nsn", "prj", 
                                                                             '__init__' + '.py')
        assert main_file_path("nsn_prj", PARENT_PRJ, "nsn") == os_path_join(cwd, "nsn_prj", "nsn", "prj" + '.py')
        assert main_file_path("nsn_prj", PLAYGROUND_PRJ, "nsn") == os_path_join(cwd, "nsn_prj", "nsn", "prj" + '.py')
        assert main_file_path("nsn_nsn", ROOT_PRJ, "nsn") == os_path_join(cwd, "nsn_nsn", "nsn", "nsn", 
                                                                          '__init__' + '.py')

    def test_module_var_patch_imported_in_other_module(self):
        oth_mod = 'tst_other_module' + '.py'
        try:
            write_file(oth_mod, "import aedev.project_vars as dc")
            # noinspection PyUnresolvedReferences
            from tst_other_module import dc
            assert dc.PDV_REQ_FILE_NAME == PDV_REQ_FILE_NAME

            dc.PDV_REQ_FILE_NAME = 'new_val'
            assert dc.PDV_REQ_FILE_NAME == 'new_val'
            assert PDV_REQ_FILE_NAME == 'requirements.txt'
        finally:
            if os_path_isfile(oth_mod):
                os.remove(oth_mod)
            dc.PDV_REQ_FILE_NAME = PDV_REQ_FILE_NAME  # reset aedev.project_vars-module-var-value for subsequent tests

    def test_module_var_patch_imported_in_other_module_as(self):
        oth_mod = 'another_tst_module' + '.py'
        try:
            write_file(oth_mod, "from aedev.project_vars import PDV_REQ_FILE_NAME")
            # noinspection PyUnresolvedReferences
            import another_tst_module as dc
            assert dc.PDV_REQ_FILE_NAME == PDV_REQ_FILE_NAME

            dc.PDV_REQ_FILE_NAME = 'new_val'
            assert dc.PDV_REQ_FILE_NAME == 'new_val'
            assert PDV_REQ_FILE_NAME == 'requirements.txt'
        finally:
            if os_path_isfile(oth_mod):
                os.remove(oth_mod)
            dc.PDV_REQ_FILE_NAME = PDV_REQ_FILE_NAME  # reset aedev.project_vars-module-var-value for subsequent tests

    def test_module_var_patch_local_imported(self):
        import aedev.project_vars as dc
        assert dc.PDV_REQ_FILE_NAME == PDV_REQ_FILE_NAME
        try:
            dc.PDV_REQ_FILE_NAME = 'new_val'
            assert dc.PDV_REQ_FILE_NAME == 'new_val'
            assert PDV_REQ_FILE_NAME == 'requirements.txt'
        finally:
            dc.PDV_REQ_FILE_NAME = PDV_REQ_FILE_NAME  # reset aedev.project_vars-module-var-value for subsequent tests

    def test_pdv_default_values(self):
        values = pdv_default_values()

        assert 'COMMIT_MSG_FILE_NAME' in values                     # from ae.shell
        assert values['COMMIT_MSG_FILE_NAME'] == COMMIT_MSG_FILE_NAME

        assert 'DOCS_FOLDER' in values                              # from ae.base
        assert values['DOCS_FOLDER'] == DOCS_FOLDER

        assert 'PARENT_FOLDERS' in values                           # from aedev.project_vars
        assert values['PARENT_FOLDERS'] == PDV_PARENT_FOLDERS

        assert 'TEMPLATE_PLACEHOLDER_ID_PREFIX' in values           # from ae.managed_files
        assert values['TEMPLATE_PLACEHOLDER_ID_PREFIX'] == TEMPLATE_PLACEHOLDER_ID_PREFIX
        assert 'TEMPLATE_PLACEHOLDER_ID_SUFFIX' in values
        assert 'TEMPLATE_PLACEHOLDER_ARGS_SUFFIX' in values
        assert 'TEMPLATE_INCLUDE_FILE_PLACEHOLDER_ID' in values
        assert 'TEMPLATE_REPLACE_WITH_PLACEHOLDER_ID' in values

        # PDV_/TEMPLATE_-vars defaults (w/o empty-default-val-vars like namespace_name, PDV_DOCS_SUB_DOMAIN)
        assert len(values) == 35

    def test_pdv_env_values_dict(self, monkeypatch):
        dict_var = ENV_VAR_NAME_PREFIX + "DICT_VAR"
        dict_val = {'key': 1, 'key2': 'str_val'}
        monkeypatch.setenv(dict_var, repr(dict_val))

        values = pdv_env_values()

        assert values[dict_var[len(ENV_VAR_NAME_PREFIX):]] == dict_val

    def test_pdv_env_values_list(self, monkeypatch):
        list_var = ENV_VAR_NAME_PREFIX + "ListVar"
        list_val = ['item1', 2, (3, 3, 3)]
        monkeypatch.setenv(list_var, repr(list_val))

        values = pdv_env_values()

        assert values[list_var[len(ENV_VAR_NAME_PREFIX):]] == list_val

    def test_pdv_env_values_set(self, monkeypatch):
        set_var = ENV_VAR_NAME_PREFIX + "set_var"
        set_val = {'item1', 2, (3, 3, 3)}
        monkeypatch.setenv(set_var, repr(set_val))

        values = pdv_env_values()

        assert values[set_var[len(ENV_VAR_NAME_PREFIX):]] == set_val

    def test_pdv_env_values_str(self, monkeypatch):
        str_var1 = ENV_VAR_NAME_PREFIX + "StrVar1"
        str_val1 = "StrVar1-repr-Value"
        monkeypatch.setenv(str_var1, repr(str_val1))

        str_var2 = ENV_VAR_NAME_PREFIX + "str_var2"
        str_val2 = "StrVar2-Value"
        monkeypatch.setenv(str_var2, str_val2)

        values = pdv_env_values()

        assert values[str_var1[len(ENV_VAR_NAME_PREFIX):]] == str_val1
        assert values[str_var2[len(ENV_VAR_NAME_PREFIX):]] == str_val2

    def test_pdv_env_values_tuple(self, monkeypatch):
        tuple_var = ENV_VAR_NAME_PREFIX + "Tuple_var"
        tuple_val = ('item1', 2, {3, 6, 9})
        monkeypatch.setenv(tuple_var, repr(tuple_val))

        values = pdv_env_values()

        assert values[tuple_var[len(ENV_VAR_NAME_PREFIX):]] == tuple_val

    def test_project_name_guess_from_basename_without_existing_project_root(self):
        assert project_name_guess("") == os_path_basename(os.getcwd())
        assert project_name_guess(".") == os_path_basename(os.getcwd())
        assert project_name_guess("prj") == "prj"
        assert project_name_guess("/path/to/prj_root") == "prj_root"

    def test_project_name_guess_from_old_backups_without_existing_project_root(self):
        assert project_name_guess("/path/to/prj_root00") == "prj_root"
        assert project_name_guess("/path/to/prj_root03comment") == "prj_root"
        assert project_name_guess("/path/to/prj_root06_comment") == "prj_root"

    def test_project_name_guess_from_project_content(self, tmp_path):
        parent_path = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)

        root_path = os_path_join(parent_path, 'module00comment')
        write_file(os_path_join(root_path, 'module' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "module"

        root_path = os_path_join(parent_path, 'prj_name_with_2_digits_i18n')    # prj/module name containing two digits
        write_file(os_path_join(root_path, 'prj_name_with_2_digits_i18n' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "prj_name_with_2_digits_i18n"

        root_path = os_path_join(parent_path, 'module_old')
        write_file(os_path_join(root_path, 'module' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "module"

        root_path = os_path_join(parent_path, 'mod_ule90comment')
        write_file(os_path_join(root_path, 'mod_ule' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "mod_ule"

        root_path = os_path_join(parent_path, 'mod_ule_bk_up')
        write_file(os_path_join(root_path, 'mod_ule' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "mod_ule"

        root_path = os_path_join(parent_path, 'package00comment')   # same structure like Django project
        write_file(os_path_join(root_path, 'package', '__init__' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "package"

        root_path = os_path_join(parent_path, 'package_backup')
        write_file(os_path_join(root_path, 'package', '__init__' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "package"

        root_path = os_path_join(parent_path, 'pack_age00comment')
        write_file(os_path_join(root_path, 'pack_age', '__init__' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "pack_age"

        root_path = os_path_join(parent_path, 'namespace_module00comment')
        write_file(os_path_join(root_path, 'namespace', 'module' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "namespace_module"

        root_path = os_path_join(parent_path, 'namespace_mod_ule00comment')
        write_file(os_path_join(root_path, 'namespace', 'mod_ule' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "namespace_mod_ule"

        root_path = os_path_join(parent_path, 'namespace_mod_ule_back_up')
        write_file(os_path_join(root_path, 'namespace', 'mod_ule' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "namespace_mod_ule"

        root_path = os_path_join(parent_path, 'namespace_package00comment')
        write_file(os_path_join(root_path, 'namespace', 'package', '__init__' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "namespace_package"

        root_path = os_path_join(parent_path, 'namespace_i18n')  # special case with two digits in project name
        write_file(os_path_join(root_path, 'namespace', 'i18n', '__init__' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "namespace_i18n"

        root_path = os_path_join(parent_path, 'namespace_pack_age00comment')
        write_file(os_path_join(root_path, 'namespace', 'pack_age', '__init__' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "namespace_pack_age"

        root_path = os_path_join(parent_path, 'namespace_pack_age_older_backup')
        write_file(os_path_join(root_path, 'namespace', 'pack_age', '__init__' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "namespace_pack_age"

        root_path = os_path_join(parent_path, 'app_name00comment')
        write_file(os_path_join(root_path, 'main' + '.py'), "", make_dirs=True)
        assert project_name_guess(root_path) == "app_name"

    def test_project_owner_name_version(self):
        assert project_owner_name_version('project') == ("", 'project', "")
        assert project_owner_name_version("project==3.3.3") == ("", "project", "3.3.3")
        assert project_owner_name_version('prj' + "==" + '1.2.3') == ("", 'prj', '1.2.3')
        assert project_owner_name_version("owner/project==1.2.3") == ("owner", "project", "1.2.3")

    def test_project_owner_name_version_with_defaults(self):
        assert project_owner_name_version('prj', owner_default='ow', version_default='2.3.4') == ('ow', 'prj', '2.3.4')
        assert project_owner_name_version("prj==1.2.3", owner_default='owner') == ('owner', "prj", "1.2.3")
        assert project_owner_name_version("ow/prj==1.2.3", owner_default='owner') == ('ow', "prj", "1.2.3")
        assert project_owner_name_version("project==1.2.3", namespace_default="xyz") == ("", "xyz_project", "1.2.3")
        assert project_owner_name_version("xyz_prj==1.2.3", namespace_default="xyz") == ("", "xyz_prj", "1.2.3")

    def test_replace_file_version_invalid_file(self):
        err = replace_file_version('::invalid_file_name::')
        assert err

    def test_replace_file_version_empty_file(self, tmp_path):
        tst_file = os_path_join(str(tmp_path), 'test_replace_file_ver' + '.py')
        write_file(tst_file, "")
        err = replace_file_version(tst_file)
        assert err

    def test_replace_file_version_multi_version(self, tmp_path):
        tst_file = os_path_join(str(tmp_path), 'test_replace_file_ver' + '.py')
        write_file(tst_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE} {os.linesep}"
                             f"{VERSION_PREFIX}2.3.4{VERSION_QUOTE}")
        err = replace_file_version(tst_file)
        assert err

    def test_replace_file_version_major(self, tmp_path):
        tst_file = os_path_join(str(tmp_path), 'test_replace_file_ver' + '.py')
        write_file(tst_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}{os.linesep}")

        err = replace_file_version(tst_file, increment_part=1)

        assert not err

        content = read_file(tst_file)
        assert f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}" not in content
        assert f"{VERSION_PREFIX}2.2.3{VERSION_QUOTE}" in content

    def test_replace_file_version_minor(self, tmp_path):
        tst_file = os_path_join(str(tmp_path), 'test_replace_file_ver' + '.py')
        write_file(tst_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}{os.linesep}{os.linesep}"
                             f"version = {VERSION_QUOTE}2.3.4{VERSION_QUOTE}")

        err = replace_file_version(tst_file, increment_part=2)

        assert not err

        content = read_file(tst_file)
        assert f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}" not in content
        assert f"{VERSION_PREFIX}1.3.3{VERSION_QUOTE}" in content

    def test_replace_file_version_build(self, tmp_path):
        tst_file = os_path_join(str(tmp_path), 'test_replace_file_ver' + '.py')
        write_file(tst_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}{os.linesep}"
                             f"version = {VERSION_QUOTE}2.3.4{VERSION_QUOTE}")

        err = replace_file_version(tst_file)

        assert not err

        content = read_file(tst_file)
        assert f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}" not in content
        assert f"{VERSION_PREFIX}1.2.4{VERSION_QUOTE}" in content

    def test_replace_file_version_remove_suffix(self, tmp_path):
        tst_file = os_path_join(str(tmp_path), 'test_replace_file_ver' + '.py')
        write_file(tst_file, f"{VERSION_PREFIX}1.2.3pre{VERSION_QUOTE}{os.linesep}"
                             f"version = {VERSION_QUOTE}2.3.4{VERSION_QUOTE}")

        err = replace_file_version(tst_file, increment_part=2)

        assert not err

        content = read_file(tst_file)
        assert f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}" not in content
        assert f"{VERSION_PREFIX}1.3.3{VERSION_QUOTE}" in content

    def test_replace_file_version_keeping_comment(self, tmp_path):
        tst_file = os_path_join(str(tmp_path), 'test_replace_file_ver' + '.py')
        file_content = f"  # comment string{os.linesep}other_version = {VERSION_QUOTE}3.6.9{VERSION_QUOTE}"
        write_file(tst_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE} {file_content}")

        err = replace_file_version(tst_file, increment_part=1)

        assert not err

        content = read_file(tst_file)
        assert content == f"{VERSION_PREFIX}2.2.3{VERSION_QUOTE} {file_content}"

    def test_replace_file_version(self, tmp_path):
        tst_file = os_path_join(str(tmp_path), 'test_replace_file_ver' + '.py')
        write_file(tst_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}{os.linesep}")

        err = replace_file_version(tst_file, version='1.2.6', increment_part=0)

        assert not err

        content = read_file(tst_file)
        assert f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}" not in content
        assert f"{VERSION_PREFIX}1.2.6{VERSION_QUOTE}" in content

    def test_root_packages_masks(self):
        assert root_packages_masks(['x']) == ['x/**/*']

        assert root_packages_masks(['x.y.z']) == ['x/**/*']

        assert root_packages_masks(('x.y.z', 'x.a.b.d')) == ['x/**/*']

        assert set(root_packages_masks(['x.y.z', 'a.b.d'])) == {'x/**/*', 'a/**/*'}

    def test_setuptools_find_namespace_packages(self):
        assert setuptools.find_namespace_packages(include=['aedev']) == ['aedev']

    def test_skip_files_migrations(self):
        assert skip_files_migrations(os_path_join('migrations'))
        assert skip_files_migrations(os_path_join('migrations', "any filename"))
        assert skip_files_migrations(os_path_join("any folder-name", 'migrations'))
        assert skip_files_migrations(os_path_join("any folder-name", 'migrations', "any filename"))

    def test_skip_files_lean_web(self):
        assert skip_files_lean_web(os_path_join("any_pkg", '__pycache__', "any_filename"))
        assert skip_files_lean_web(os_path_join("any_pkg", 'migrations', "any_filename"))
        assert skip_files_lean_web(os_path_join("any_pkg", "any_i18n_dir", "any_filename" + '.po'))

        assert skip_files_lean_web(os_path_join("any_pkg", 'static', "any_filename"))

        assert skip_files_lean_web(os_path_join('__pycache__', "any_filename"))
        assert skip_files_lean_web(os_path_join('migrations', "any_filename"))
        assert skip_files_lean_web(os_path_join("any_i18n_dir", "any_filename" + '.po'))

        assert not skip_files_lean_web(os_path_join('static', "any_filename"))
        assert skip_files_lean_web("/" + os_path_join('static', "any_filename"))


class TestProjectDevVars:
    """ test ProjectDevVars """
    def test_app_env(self, tmp_path):
        file_name = os_path_join(str(tmp_path), 'main' + '.py')
        write_file(file_name, "# main app file content")

        pdv = ProjectDevVars(project_path=str(tmp_path))

        assert pdv['namespace_name'] == ""
        assert pdv['project_name'] == os_path_basename(tmp_path)
        assert pdv['project_type'] == APP_PRJ

    def test_app_options_namespace_module(self, tmp_path):
        nsn = 'abc'
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        portion_name = 'tst_ns_mod'
        project_path = os_path_join(parent_dir, nsn + '_' + portion_name)
        module_path = os_path_join(project_path, nsn, portion_name + '.py')
        app_options = {'repo_group': "tst_grp"}
        write_file(module_path, f"mod_content = ''\n__version__={VERSION_QUOTE}3.3.3{VERSION_QUOTE}\n", make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['package_path'] == os_path_join(norm_path(project_path), nsn, portion_name)
        assert pdv['project_name'] == nsn + '_' + portion_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert pdv['version_file'] == norm_path(module_path)

        pdv = ProjectDevVars(project_path=parent_dir, **app_options)

        assert pdv['namespace_name'] == ""
        assert pdv['project_name'] == os_path_basename(parent_dir)
        assert pdv['project_path'] == norm_path(parent_dir)
        assert pdv['project_type'] == PARENT_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert f"{nsn}_{portion_name}" in pdv.pdv_val('children_project_vars')
        assert 'portions_import_names' not in pdv

    def test_app_options_namespace_package(self, tmp_path):
        nsn = 'efg'
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        portion_name = 'tst_ns_pkg'
        project_path = os_path_join(parent_dir, nsn + '_' + portion_name)
        package_path = os_path_join(project_path, nsn, portion_name)
        app_options = {'repo_group': "tst_grp"}
        write_file(os_path_join(package_path, '__init__' + '.py'),
                   f"pkg_ini_content = ''{os.linesep}__version__ = {VERSION_QUOTE}6.3.6{VERSION_QUOTE}{os.linesep}",
                   make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['package_path'] == norm_path(package_path)
        assert pdv['project_name'] == nsn + '_' + portion_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert pdv['version_file'] == norm_path(os_path_join(package_path, '__init__' + '.py'))

        app_options['namespace_name'] = nsn

        pdv = ProjectDevVars(project_path=project_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['package_path'] == norm_path(package_path)
        assert pdv['project_name'] == nsn + '_' + portion_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert pdv['version_file'] == norm_path(os_path_join(package_path, '__init__' + '.py'))

        app_options['namespace_name'] = ""

        pdv = ProjectDevVars(project_path=parent_dir, **app_options)

        assert pdv['namespace_name'] == ""
        assert pdv['project_name'] == os_path_basename(parent_dir)
        assert pdv['project_path'] == norm_path(parent_dir)
        assert pdv['project_type'] == PARENT_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert f"{nsn}_{portion_name}" in pdv.pdv_val('children_project_vars')
        assert 'portions_import_names' not in pdv

    def test_app_options_namespace_root(self, tmp_path):
        nsn = 'hij'
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        project_path = os_path_join(parent_dir, nsn + '_' + nsn)
        package_path = os_path_join(project_path, nsn, nsn)
        app_options = {'repo_group': "tst_grp"}
        write_file(os_path_join(package_path, '__init__' + '.py'),
                   f"root_content = ''{os.linesep}__version__ = {VERSION_QUOTE}9.9.3{VERSION_QUOTE}{os.linesep}",
                   make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['package_path'] == norm_path(package_path)
        assert pdv['project_name'] == nsn + '_' + nsn
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == ROOT_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert pdv['version_file'] == norm_path(os_path_join(package_path, '__init__' + '.py'))
        assert not pdv.pdv_val('children_project_vars')
        assert not pdv.pdv_val('portions_import_names')

        app_options['namespace_name'] = nsn

        pdv = ProjectDevVars(project_path=project_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['package_path'] == norm_path(package_path)
        assert pdv['project_name'] == nsn + '_' + nsn
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == ROOT_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert pdv['version_file'] == norm_path(os_path_join(package_path, '__init__' + '.py'))
        assert not pdv.pdv_val('children_project_vars')
        assert not pdv.pdv_val('portions_import_names')

        app_options['namespace_name'] = ""

        pdv = ProjectDevVars(project_path=parent_dir, **app_options)

        assert pdv['namespace_name'] == ""
        assert pdv['project_name'] == os_path_basename(parent_dir)
        assert pdv['project_path'] == norm_path(parent_dir)
        assert pdv['project_type'] == PARENT_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert f"{nsn}_{nsn}" in pdv.pdv_val('children_project_vars')
        assert 'portions_import_names' not in pdv

    def test_app_options_namespace_root_portions(self, tmp_path):
        nsn = 'uvw'
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        root_prj_path = os_path_join(parent_dir, nsn + '_' + nsn)
        root_pkg_path = os_path_join(root_prj_path, nsn, nsn)

        project_name = 'tst_ns_pkg'
        package_prj_path = os_path_join(parent_dir, nsn + '_' + project_name)
        package_pkg_path = os_path_join(package_prj_path, nsn, project_name)
        package_extra_module_name = "extra_module_name"

        module_name = 'tst_ns_module'
        module_prj_path = os_path_join(parent_dir, nsn + '_' + module_name)
        app_options = {'repo_group': "tst_grp", 'main_app_options': {'project_path': root_prj_path}}

        write_file(os_path_join(root_pkg_path, '__init__' + '.py'),
                   f"root_content = ''{os.linesep}__version__ = {VERSION_QUOTE}111.33.63{VERSION_QUOTE}{os.linesep}",
                   make_dirs=True)
        write_file(os_path_join(root_prj_path, PDV_REQ_DEV_FILE_NAME),
                   nsn + '_' + project_name + os.linesep + nsn + '_' + module_name)

        write_file(os_path_join(package_pkg_path, '__init__' + '.py'),
                   f"pkg_content = ''{os.linesep}__version__ = {VERSION_QUOTE}999.333.636{VERSION_QUOTE}{os.linesep}",
                   make_dirs=True)
        write_file(os_path_join(package_pkg_path, package_extra_module_name + '.py'), "extra_content = ''")

        write_file(os_path_join(module_prj_path, nsn, module_name),
                   f"mod_content = ''{os.linesep}__version__ = {VERSION_QUOTE}6.9.699{VERSION_QUOTE}{os.linesep}",
                   make_dirs=True)

        pdv = ProjectDevVars(project_path=root_prj_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['package_path'] == norm_path(root_pkg_path)
        assert pdv['project_name'] == nsn + '_' + nsn
        assert pdv['project_path'] == norm_path(root_prj_path)
        assert pdv['project_type'] == ROOT_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert pdv['version_file'] == norm_path(os_path_join(root_pkg_path, '__init__' + '.py'))

        assert f"{nsn}_{project_name}" in pdv.pdv_val('children_project_vars')
        assert f"{nsn}_{project_name}.{package_extra_module_name}" not in pdv.pdv_val('children_project_vars')
        assert f"{nsn}_{module_name}" in pdv.pdv_val('children_project_vars')

        assert f"{nsn}.{project_name}" in pdv.pdv_val('portions_import_names')
        assert f"{nsn}.{project_name}.{package_extra_module_name}" in pdv['portions_import_names']
        assert f"{nsn}.{module_name}" in pdv['portions_import_names']

        app_options['namespace_name'] = nsn

        pdv = ProjectDevVars(project_path=root_prj_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['package_path'] == os_path_join(norm_path(root_prj_path), nsn, nsn)
        assert pdv['project_name'] == nsn + '_' + nsn
        assert pdv['project_path'] == norm_path(root_prj_path)
        assert pdv['project_type'] == ROOT_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert pdv['version_file'] == norm_path(os_path_join(root_pkg_path, '__init__' + '.py'))

        assert f"{nsn}_{project_name}" in pdv.pdv_val('children_project_vars')
        assert f"{nsn}_{project_name}.{package_extra_module_name}" not in pdv.pdv_val('children_project_vars')
        assert f"{nsn}_{module_name}" in pdv.pdv_val('children_project_vars')

        assert f"{nsn}.{project_name}" in pdv.pdv_val('portions_import_names')
        assert f"{nsn}.{project_name}.{package_extra_module_name}" in pdv.pdv_val('portions_import_names')
        assert f"{nsn}.{module_name}" in pdv.pdv_val('portions_import_names')

        app_options['namespace_name'] = ""

        pdv = ProjectDevVars(project_path=parent_dir, **app_options)

        assert pdv['namespace_name'] == ""
        assert pdv['project_name'] == os_path_basename(parent_dir)
        assert pdv['project_path'] == norm_path(parent_dir)
        assert pdv['project_type'] == PARENT_PRJ
        assert pdv['repo_group'] == app_options['repo_group']
        assert f"{nsn}_{project_name}" in pdv.pdv_val('children_project_vars')
        assert f"{nsn}_{project_name}.{package_extra_module_name}" not in pdv.pdv_val('children_project_vars')
        assert f"{nsn}_{module_name}" in pdv.pdv_val('children_project_vars')
        assert 'portions_import_names' not in pdv

    def test_app_options_in_empty_project_root(self, tmp_path):
        tmp_path = str(tmp_path)
        new_pkg_name = os_path_basename(tmp_path)

        pdv = ProjectDevVars(project_path=tmp_path)

        assert pdv['namespace_name'] == ''
        assert pdv['project_name'] == new_pkg_name
        assert pdv['project_path'] == tmp_path
        assert pdv['project_type'] == NO_PRJ
        assert pdv['repo_group'].startswith(new_pkg_name)

    def test_app_options_in_empty_project_root_with_namespace(self, tmp_path):
        nsn = 'nsn'
        portion = 'portion_name'
        new_pkg_name = nsn + '_' + portion
        app_options = {'namespace_name': nsn}
        tmp_path = os_path_join(str(tmp_path), new_pkg_name)
        os.makedirs(tmp_path)

        pdv = ProjectDevVars(project_path=tmp_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['portion_name'] == portion
        assert pdv['project_name'] == new_pkg_name
        assert pdv['project_path'] == tmp_path
        assert pdv['project_type'] == NO_PRJ
        assert pdv['repo_group'].startswith(nsn)

    def test_app_options_in_empty_project_root_with_nsn_and_repo_group(self, tmp_path):
        nsn = 'nsn'
        portion = 'portion_name'
        new_pkg_name = nsn + '_' + portion
        app_options = {'namespace_name': nsn, 'repo_group': "tst-group"}
        tmp_path = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER, new_pkg_name)
        os.makedirs(tmp_path)

        pdv = ProjectDevVars(project_path=tmp_path, **app_options)

        assert pdv['namespace_name'] == nsn
        assert pdv['portion_name'] == portion
        assert pdv['project_name'] == new_pkg_name
        assert pdv['project_path'] == tmp_path
        assert pdv['project_type'] == NO_PRJ
        assert pdv['repo_group'] == app_options['repo_group']

    def test_as_dict(self):
        dict_val = ProjectDevVars().as_dict()
        assert isinstance(dict_val, dict)

    def test_constants_get(self):
        pdv = ProjectDevVars()
        assert pdv['docs_domain']
        assert isinstance(pdv['docs_domain'], str)
        assert pdv.pdv_val('PARENT_FOLDERS')
        assert isinstance(pdv.pdv_val('PARENT_FOLDERS'), tuple)

    def test_copy(self, tmp_path):
        with in_wd(str(tmp_path)):  # using tmp_path to prevent read of ``.env`` files in local project dir or above
            pdv = ProjectDevVars()
            cop = pdv.copy()
        assert isinstance(cop, ProjectDevVars)
        assert pdv == cop
        assert pdv is not cop

    def test_django_env(self, tmp_path):
        tmp_path = str(tmp_path)
        file_name = os_path_join(tmp_path, 'manage.py')
        write_file(file_name, "any content")

        pdv = ProjectDevVars(project_path=tmp_path)

        assert pdv['namespace_name'] == ""
        assert pdv['project_name'] == os_path_basename(tmp_path)
        assert pdv['project_type'] == DJANGO_PRJ

    def test_empty_setup_kwargs_doesnt_raise(self, tmp_path):
        file_name = os_path_join(str(tmp_path), 'setup' + '.py')
        write_file(file_name, "pdv = {}")

        ProjectDevVars(project_path=str(tmp_path))

    def test_errors(self):
        pdv = ProjectDevVars()

        assert not pdv.errors()

    def test_errors_author_missing(self):
        pdv = ProjectDevVars()
        pdv.pop('AUTHOR', "")  # PDV_AUTHOR not needed/available on GitLab CI
        pdv.pop('AUTHOR_EMAIL', "")

        assert len(pdv.errors(warnings_as_error=True)) == 2

        pdv['AUTHOR'] = 'author name'
        pdv['AUTHOR_EMAIL'] = 'author_email_address@host.tst'

        assert not pdv.errors(warnings_as_error=True)

    def test_errors_invalid_project_type(self):
        pdv = ProjectDevVars()
        pdv['project_type'] = "any invalid project type"

        assert pdv.errors()

        pdv['project_type'] = NO_PRJ

        assert not pdv.errors()

        # only module|package|root project types are allowed as namespace portion/root projects, only NO_PRJ skips tests

        pdv['namespace_name'] = "any_namespace"  # actually not needed because pdv has already ae namespace

        assert not pdv.errors()  # check skipped because of NO_PRJ

        pdv['project_type'] = APP_PRJ

        assert pdv.errors()

        pdv['project_type'] = MODULE_PRJ

        assert not pdv.errors()

        pdv['project_type'] = PACKAGE_PRJ

        assert not pdv.errors()

        pdv['project_type'] = ROOT_PRJ

        assert not pdv.errors()

    def test_errors_invalid_project_path(self):
        pdv = ProjectDevVars()
        pdv['project_path'] = "."  # only absolute norm_path() allowed

        assert pdv.errors()

    def test_errors_project_path_name_mismatch(self):
        pdv = ProjectDevVars()
        pdv['project_name'] = "project name differs from root folder name"

        assert pdv.errors()

    def test_errors_root_without_namespace(self):
        pdv = ProjectDevVars()
        pdv['project_type'] = ROOT_PRJ
        pdv['namespace_name'] = ""

        assert pdv.errors()

    def test_errors_warnings(self, tmp_path):
        pdv = ProjectDevVars(project_path=str(tmp_path))
        pdv['parent_folder'] = "parent folder not in PDV_PARENT_FOLDERS"
        pdv['AUTHOR'] = pdv['AUTHOR_EMAIL'] = ""  # reset/only-set if running via pjm check/commit on my local machine

        with warnings.catch_warnings(record=True) as recwarn:
            assert isinstance(recwarn, list)
            assert len(recwarn) == 0

            assert not pdv.errors()  # NO ERROR! changed in version 0.3.6 from error to warning

            assert len(recwarn) == 3  # parent folder (but also +2 warnings on missing/empty AUTHOR/_EMAIL values)
            assert "author name is missing" in str(recwarn[0].message)
            assert "author email address is missing" in str(recwarn[1].message)
            assert pdv['parent_folder'] in str(recwarn[2].message)

    def test_find_package_data_build_file(self, tmp_path):
        project_name = 'tst_app_with_build_file'
        pkg_path = os_path_join(str(tmp_path), project_name)
        file1 = os_path_join(pkg_path, 'buildozer.spec')
        path2 = os_path_join(pkg_path, 'deep_dir')
        file2 = os_path_join(path2, 'buildozer.spec')
        write_file(file2, "# deeper build file content (excluded)", make_dirs=True)
        write_file(file1, "# build file content (included)")

        pdv = ProjectDevVars(project_path=pkg_path)

        pkg_data = pdv.pdv_val('package_data')
        assert len(pkg_data) == 1 and '' in pkg_data
        files = pkg_data['']
        assert len(files) == 1
        assert files[0] == os_path_relpath(file1, pkg_path)

    def test_find_package_data_docs(self, tmp_path):
        project_name = 'tst_docs'
        pkg_path = os_path_join(str(tmp_path), project_name)
        doc_path = os_path_join(pkg_path, DOCS_FOLDER)
        build_path = os_path_join(doc_path, "_build")
        auto_path = os_path_join(doc_path, "_autosummary")
        img_path = os_path_join(doc_path, 'img')
        file1 = os_path_join(doc_path, "conf" + '.py')
        file2 = os_path_join(build_path, "any_build_file" + '.py')
        file3 = norm_path(os_path_join(auto_path, "any_sum_file.rst"))
        file4 = norm_path(os_path_join(img_path, "my_included_pic.jpg"))
        os.makedirs(build_path)
        os.makedirs(auto_path)
        os.makedirs(img_path)
        write_file(file1, "# doc config file content (included)")
        write_file(file2, "# doc build file content (excluded)")
        write_file(file3, "# doc auto_summary file content (excluded)")
        write_file(file4, "# doc image resource file (included)")

        pdv = ProjectDevVars(project_path=pkg_path)

        files = pdv.pdv_val('package_data')['']
        assert os_path_relpath(file1, pkg_path) in files
        assert os_path_relpath(file4, pkg_path) in files
        assert len(files) == 2

    def test_find_package_data_img(self, tmp_path):
        project_name = 'tst_pkg_with_resources'
        pkg_path = os_path_join(str(tmp_path), project_name)
        path1 = os_path_join(pkg_path, 'img')
        file1 = os_path_join(path1, 'res.ext')
        path2 = os_path_join(path1, 'res_deep')
        file2 = os_path_join(path2, 'res2.ext')
        path2d = os_path_join(path1, '__pycache__')
        file2d = os_path_join(path2d, 'res2d.ext')
        file3 = os_path_join(pkg_path, 'included_widgets.kv')
        os.makedirs(path2)
        os.makedirs(path2d)
        write_file(file1, "some resource content")
        write_file(file2, "res content2")
        write_file(file2d, "res content2d (excluded)")
        write_file(file3, "kv language content")

        pdv = ProjectDevVars(project_path=pkg_path)

        files = pdv.pdv_val('package_data')['']
        assert os_path_relpath(file1, pkg_path) in files
        assert os_path_relpath(file2, pkg_path) in files
        assert os_path_relpath(file2d, pkg_path) not in files
        assert os_path_relpath(file3, pkg_path) in files
        assert len(files) == 3

    def test_find_package_data_portion_snd(self, tmp_path):
        namespace_name = "tst_ns"
        portion_name = "ns_pkg_with_resources"
        project_name = namespace_name + "_" + portion_name
        prj_path = os_path_join(str(tmp_path), project_name)
        pkg_path = os_path_join(prj_path, namespace_name, portion_name)
        path1 = os_path_join(pkg_path, 'snd')
        file1 = os_path_join(path1, 'res.mp3')
        path2 = os_path_join(path1, 'res_deep')
        file2 = os_path_join(path2, 'res2.wav')
        file3 = os_path_join(pkg_path, 'widgets.kv')
        os.makedirs(path2)
        write_file(file1, "some resource content")
        write_file(file2, "res content2")
        write_file(file3, "kv language content")

        pdv = ProjectDevVars(project_path=pkg_path)

        files = pdv.pdv_val('package_data')['']
        assert files[0] == os_path_relpath(file3, pkg_path)
        assert files[1] == os_path_relpath(file1, pkg_path)
        assert files[2] == os_path_relpath(file2, pkg_path)
        assert len(files) == 3

    def test_find_package_data_templates(self, new_prj_path):
        file0 = os_path_join(new_prj_path, "non_tpl_file_name")
        file1 = os_path_join(new_prj_path, TEMPLATES_FOLDER, "any_file_name")
        path2 = os_path_join(new_prj_path, TEMPLATES_FOLDER, "deep_dir")
        file2 = os_path_join(path2, "some_other_template.ext")
        os.makedirs(path2)

        write_file(file0, "# non-template file content (not-included)")
        write_file(file1, "# root template file content (included)")
        write_file(file2, "# deeper template file content (included)")

        pdv = ProjectDevVars(project_path=new_prj_path)

        files = pdv.pdv_val('package_data')['']
        assert os_path_relpath(file1, new_prj_path) in files
        assert os_path_relpath(file2, new_prj_path) in files
        assert len(files) == 2

    def test_find_package_data_updater(self, tmp_path):
        project_name = 'tst_app_with_updater_or_bootstrap'
        prj_path = os_path_join(str(tmp_path), project_name)
        file1 = os_path_join(prj_path, 'ae_' + "any_suffix")
        path2 = os_path_join(prj_path, 'ae_' + "deep_dir")
        file2 = os_path_join(path2, "some_included_file.ext")
        path2d = os_path_join(path2, "even_deeper")
        file2d = os_path_join(path2d, "other_included_file")
        path3 = os_path_join(prj_path, "deep_not_included_dir")
        file3 = os_path_join(path3, 'ae_' + "other_suffix")
        os.makedirs(path2d)
        os.makedirs(path3)

        write_file(file1, "# root file content (included)")
        write_file(file2, "# deeper include file content (included)")
        write_file(file2d, "# deeper include file content (included)")
        write_file(file3, "# deeper file content (excluded)")

        pdv = ProjectDevVars(project_path=prj_path)

        files = pdv.pdv_val('package_data')['']
        assert os_path_relpath(file1, prj_path) in files
        assert os_path_relpath(file2, prj_path) in files
        assert os_path_relpath(file2d, prj_path) in files
        assert os_path_relpath(file3, prj_path) not in files
        assert len(files) == 3

    def test_ini_pdv_from_import_name(self, monkeypatch, empty_prj_path, new_prj_path):
        monkeypatch.chdir(empty_prj_path)

        pdv = ProjectDevVars(import_name=tst_project_name)

        assert pdv['import_name'] == tst_project_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_type'] == NO_PRJ

        monkeypatch.chdir(new_prj_path)

        pdv = ProjectDevVars(import_name=tst_project_name)

        assert pdv['import_name'] == tst_project_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == new_prj_path
        assert pdv['project_type'] == NO_PRJ

    def test_ini_pdv_from_project_name(self, monkeypatch, empty_prj_path, new_prj_path):
        monkeypatch.chdir(str(os_path_dirname(empty_prj_path)))

        pdv = ProjectDevVars(project_name=tst_project_name)

        assert pdv['import_name'] == tst_project_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_type'] == NO_PRJ

        monkeypatch.chdir(str(os_path_dirname(new_prj_path)))

        pdv = ProjectDevVars(project_name=tst_project_name)

        assert pdv['import_name'] == tst_project_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == new_prj_path
        assert pdv['project_type'] == NO_PRJ

    def test_ini_pdv_from_project_name_with_type_and_namespace(self, monkeypatch, empty_prj_path, new_prj_path):
        monkeypatch.chdir(str(os_path_dirname(empty_prj_path)))

        pdv = ProjectDevVars(project_name=tst_project_name, project_type=MODULE_PRJ)

        assert pdv['import_name'] == tst_project_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['namespace_name'] == ""
        assert pdv['version_file'] == os_path_join(empty_prj_path, tst_project_name + '.py')
        assert code_file_title(pdv['version_file']) in pdv['project_desc']
        assert pdv['project_name'] in pdv['project_desc']
        assert pdv['project_type'] in pdv['project_desc']

        pdv = ProjectDevVars(project_name=tst_project_name, project_type=PACKAGE_PRJ, namespace_name=tst_namespace)

        assert pdv['import_name'] == tst_namespace + '.' + tst_portion_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['namespace_name'] == tst_namespace
        assert pdv['version_file'] == os_path_join(empty_prj_path, tst_namespace, tst_portion_name, '__init__' + '.py')
        assert code_file_title(pdv['version_file']) in pdv['project_desc']
        assert pdv['namespace_name'] in pdv['project_desc']
        assert pdv['portion_name'] in pdv['project_desc']
        assert pdv['project_type'] in pdv['project_desc']

        monkeypatch.chdir(str(os_path_dirname(new_prj_path)))

        pdv = ProjectDevVars(project_name=tst_project_name, project_type=PACKAGE_PRJ)

        assert pdv['import_name'] == tst_project_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == new_prj_path
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['version_file'] == os_path_join(new_prj_path, tst_project_name, '__init__' + '.py')
        assert code_file_title(pdv['version_file']) in pdv['project_desc']
        assert pdv['project_name'] in pdv['project_desc']
        assert pdv['project_type'] in pdv['project_desc']

        pdv = ProjectDevVars(project_name=tst_project_name, project_type=MODULE_PRJ, namespace_name=tst_namespace)

        assert pdv['import_name'] == tst_namespace + '.' + tst_portion_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == new_prj_path
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['version_file'] == os_path_join(new_prj_path, tst_namespace, tst_portion_name + '.py')
        assert code_file_title(pdv['version_file']) in pdv['project_desc']
        assert pdv['namespace_name'] in pdv['project_desc']
        assert pdv['portion_name'] in pdv['project_desc']
        assert pdv['project_type'] in pdv['project_desc']

    def test_ini_pdv_from_project_path(self, empty_prj_path, new_prj_path):
        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_type'] == NO_PRJ

        pdv = ProjectDevVars(project_path=new_prj_path)

        assert pdv['project_path'] == new_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_type'] == NO_PRJ

    def test_ini_pdv_from_project_path_with_type_and_namespace(self, empty_prj_path, new_prj_path):
        pdv = ProjectDevVars(project_path=empty_prj_path, project_type=PACKAGE_PRJ)

        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['namespace_name'] == ""
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['version_file'] == os_path_join(empty_prj_path, tst_project_name, '__init__' + '.py')

        pdv = ProjectDevVars(project_path=empty_prj_path, project_type=PACKAGE_PRJ, namespace_name=tst_namespace)

        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['namespace_name'] == tst_namespace
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['version_file'] == os_path_join(new_prj_path, tst_namespace, tst_portion_name, '__init__' + '.py')

        pdv = ProjectDevVars(project_path=new_prj_path, project_type=PACKAGE_PRJ)

        assert pdv['project_path'] == new_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['namespace_name'] == ""
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['version_file'] == os_path_join(new_prj_path, tst_project_name, '__init__' + '.py')

        pdv = ProjectDevVars(project_path=new_prj_path, project_type=PACKAGE_PRJ, namespace_name=tst_namespace)

        assert pdv['project_path'] == new_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['namespace_name'] == tst_namespace
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['version_file'] == os_path_join(new_prj_path, tst_namespace, tst_portion_name, '__init__' + '.py')

        pdv = ProjectDevVars(project_path=new_prj_path, project_type=MODULE_PRJ)

        assert pdv['project_path'] == new_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['namespace_name'] == ""
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['version_file'] == os_path_join(new_prj_path, tst_project_name + '.py')

        pdv = ProjectDevVars(project_path=new_prj_path, project_type=MODULE_PRJ, namespace_name=tst_namespace)

        assert pdv['project_path'] == new_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['namespace_name'] == tst_namespace
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['version_file'] == os_path_join(new_prj_path, tst_namespace, tst_portion_name + '.py')

    def test_ini_pdv_repo_user(self, new_prj_path):
        os.makedirs(new_prj_path)

        pdv = ProjectDevVars(project_path=new_prj_path)

        assert not pdv['repo_user']

        with patch('aedev.project_vars.get_domain_user_var', return_value='UsaNam'):
            pdv = ProjectDevVars(project_path=new_prj_path)

        assert pdv['repo_user'] == 'UsaNam'

    def test_ini_pdv_without_version_file(self, new_prj_path):
        pdv = ProjectDevVars(project_path=new_prj_path, project_type=PACKAGE_PRJ)

        assert pdv['version_file'].endswith('__init__' + '.py')

    def test_invalid_or_empty_project_doesnt_raise(self, tmp_path):
        pdv = ProjectDevVars(project_path=str(tmp_path))
        assert pdv['project_type'] == NO_PRJ

    def test_invalid_pdv_doesnt_raise(self, tmp_path):
        tmp_path = str(tmp_path)
        file_name = os_path_join(tmp_path, 'setup' + '.py')

        write_file(file_name, "")
        ProjectDevVars(project_path=tmp_path)

        write_file(file_name, "pdv = ''")
        ProjectDevVars(project_path=tmp_path)

        write_file(file_name, "pdv = str")
        ProjectDevVars(project_path=tmp_path)

        write_file(file_name, "pdv = []")
        ProjectDevVars(project_path=tmp_path)

        write_file(file_name, "pdv = [str]")
        ProjectDevVars(project_path=tmp_path)

    def test_invalid_project_path(self):
        with patch('aedev.project_vars.debug_out') as mock_debug_out:
            pdv = ProjectDevVars(project_path="/this/path/does/not/exist")
            assert pdv['project_type'] == NO_PRJ
            mock_debug_out.assert_called_once()     # by ProjectDevVars._init_from_env()
            assert "skipped env var loading" in mock_debug_out.call_args.args[0]

    def test_non_existent_env(self, tmp_path):
        empty_dir = str(tmp_path)

        pdv = ProjectDevVars(project_path=empty_dir)

        assert isinstance(pdv, dict)
        assert pdv['namespace_name'] == ''
        assert pdv['TEMPLATES_FOLDER'] == PDV_TEMPLATES_FOLDER == TEMPLATES_FOLDER  # == 'templates'
        assert pdv['MIN_PYTHON_VERSION'] == PDV_MIN_PYTHON_VERSION == '3.12'
        assert pdv['repo_domain'] == pdv['repo_domain'] == PDV_repo_domain == 'gitlab.com'
        assert pdv['REQ_FILE_NAME'] == PDV_REQ_FILE_NAME == 'requirements.txt'
        assert pdv['REQ_DEV_FILE_NAME'] == PDV_REQ_DEV_FILE_NAME == 'dev_requirements.txt'

        assert pdv['project_path'] == empty_dir
        assert pdv['project_type'] == NO_PRJ
        assert not pdv['project_version']
        assert pdv['repo_root']
        assert pdv['repo_pages']

        assert pdv.pdv_val('dev_requires') == []
        assert pdv.pdv_val('docs_requires') == []
        assert pdv.pdv_val('install_requires') == []
        assert pdv.pdv_val('tests_requires') == []
        assert pdv.pdv_val('check_reqs_cool') == []
        assert pdv.pdv_val('check_reqs_hot') == []

        assert pdv.pdv_val('portions_packages') == []
        assert pdv.pdv_val('project_packages') == []
        assert pdv.pdv_val('package_data') == {'': []}

    def test_pdv_str(self, recwarn):
        pdv: Any = ProjectDevVars(a="3")
        assert pdv["a"] == "3"
        assert pdv["tst_missing_varname"] == ""

        pdv = ProjectDevVars(**{'a_non_str_type_var': 1})

        assert pdv.pdv_val('a_non_str_type_var') == 1   # w/o warning

        assert len(recwarn) == 0

        assert pdv['a_non_str_type_var'] == 1           # with warning

        assert len(recwarn) == 1
        assert "is not of type str" in str(recwarn[0].message)

    def test_pdv_val(self):
        pdv = ProjectDevVars(a=1)

        assert pdv.pdv_val("not_existing_varname_tst") == ""
        assert pdv.pdv_val("a") == 1

    def test_project_readme_md(self, tmp_path):
        project_name = 'test_prj'
        package_dir = os_path_join(str(tmp_path), project_name)
        readme_file_name = os_path_join(package_dir, 'README.md')
        readme_content = "read me file content"
        os.makedirs(package_dir)
        write_file(readme_file_name, readme_content)

        pdv = ProjectDevVars(project_path=package_dir)

        assert pdv['long_desc_content'] == readme_content
        assert pdv['long_desc_type'] == 'text/markdown'

    def test_project_readme_rst(self, tmp_path):
        project_name = 'test_prj'
        package_dir = os_path_join(str(tmp_path), project_name)
        readme_file_name = os_path_join(package_dir, 'README.rst')
        readme_content = "read me file content"
        os.makedirs(package_dir)
        write_file(readme_file_name, readme_content)

        pdv = ProjectDevVars(project_path=package_dir)

        assert pdv['long_desc_content'] == readme_content
        assert pdv['long_desc_type'] == 'text/x-rst'

    def test_requirements_load(self, tmp_path):
        project_path = str(tmp_path)
        cool_reqs = ("cool_a", " cool_b with args and leading space", "cool_c_w_ver==3.6.9")
        hot_reqs = ("ae_a", "ae_b==1.2.3", "aedev_c # with comment")
        reqs = hot_reqs + cool_reqs

        write_file(os_path_join(project_path, PDV_REQ_FILE_NAME), "\n".join(reqs))

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['dev_requires'] == []
        assert pdv['docs_requires'] == []
        assert set(pdv['install_requires']) == set(_.strip().split(" ")[0] for _ in reqs)
        assert pdv['tests_requires'] == []
        assert set(pdv['check_reqs_cool']) == set(_.strip().split(" ")[0] for _ in cool_reqs)
        assert set(pdv['check_reqs_hot']) == set(_.strip().split(" ")[0] for _ in hot_reqs)

        write_file(os_path_join(project_path, PDV_REQ_FILE_NAME),
                   " # comment\n\n" + "\n".join(_r for _i, _r in enumerate(reqs) if _i % 2 == 0) + "\n# comment")
        write_file(os_path_join(project_path, TESTS_FOLDER, PDV_REQ_FILE_NAME),
                   "\n# comment\n" + "\n".join(_r for _i, _r in enumerate(reqs) if _i % 2 == 1), make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['dev_requires'] == []
        assert pdv['docs_requires'] == []
        assert set(pdv['install_requires']) == set(_.strip().split(" ")[0] for _i, _ in enumerate(reqs) if _i % 2 == 0)
        assert set(pdv['tests_requires']) == set(_r.strip().split(" ")[0] for _i, _r in enumerate(reqs) if _i % 2 == 1)
        assert set(pdv['check_reqs_cool']) == set(_.strip().split(" ")[0] for _ in cool_reqs)
        assert set(pdv['check_reqs_hot']) == set(_.strip().split(" ")[0] for _ in hot_reqs)

        write_file(os_path_join(project_path, PDV_REQ_DEV_FILE_NAME),
                   "\n# comment\n" + "\n".join(_r for _i, _r in enumerate(reqs) if _i % 2 == 1))

        pdv = ProjectDevVars(project_path=project_path)

        assert set(pdv['dev_requires']) == set(_r.strip().split(" ")[0] for _i, _r in enumerate(reqs) if _i % 2 == 1)
        assert pdv['docs_requires'] == []
        assert set(pdv['install_requires']) == set(_.strip().split(" ")[0] for _i, _ in enumerate(reqs) if _i % 2 == 0)
        assert set(pdv['tests_requires']) == set(_r.strip().split(" ")[0] for _i, _r in enumerate(reqs) if _i % 2 == 1)
        assert set(pdv['check_reqs_cool']) == set(_.strip().split(" ")[0] for _ in cool_reqs)
        assert set(pdv['check_reqs_hot']) == set(_.strip().split(" ")[0] for _ in hot_reqs)

        write_file(os_path_join(project_path, DOCS_FOLDER, PDV_REQ_FILE_NAME),
                   "\n# comment\n" + "\n".join(_r for _i, _r in enumerate(reqs) if _i % 2 == 0), make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert set(pdv['dev_requires']) == set(_r.strip().split(" ")[0] for _i, _r in enumerate(reqs) if _i % 2 == 1)
        assert set(pdv['docs_requires']) == set(_.strip().split(" ")[0] for _i, _ in enumerate(reqs) if _i % 2 == 0)
        assert set(pdv['install_requires']) == set(_.strip().split(" ")[0] for _i, _ in enumerate(reqs) if _i % 2 == 0)
        assert set(pdv['tests_requires']) == set(_r.strip().split(" ")[0] for _i, _r in enumerate(reqs) if _i % 2 == 1)
        assert set(pdv['check_reqs_cool']) == set(_.strip().split(" ")[0] for _ in cool_reqs)
        assert set(pdv['check_reqs_hot']) == set(_.strip().split(" ")[0] for _ in hot_reqs)

    def test_requirements_load_editable(self, tmp_path):
        project_path = str(tmp_path)
        reqs = ["-e git+https://giturl/grp/nam.git@id#egg=aedev_a&subdirectory=dev", "-e ae_b", "-e=/full/path/aedev_c"]
        pkgs = {"aedev_a", 'ae_b', "aedev_c"}

        write_file(os_path_join(project_path, PDV_REQ_FILE_NAME), "\n".join(reqs))

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['dev_requires'] == []
        assert pdv['docs_requires'] == []
        assert set(pdv['install_requires']) == pkgs
        assert pdv['tests_requires'] == []
        assert pdv['check_reqs_cool'] == []
        assert set(pdv['check_reqs_hot']) == pkgs

    def test_requirements_load_external(self, tmp_path):
        project_path = str(tmp_path)
        sub_dir = "sub"
        reqs = ['ae_a', f"-r {PDV_REQ_DEV_FILE_NAME}", f"-r {sub_dir}/{PDV_REQ_FILE_NAME}"]
        pkgs = {'ae_a', 'ae_b', 'aedev_c'}

        write_file(os_path_join(project_path, PDV_REQ_FILE_NAME), "\n".join(reqs))
        write_file(os_path_join(project_path, PDV_REQ_DEV_FILE_NAME), 'ae_b')
        write_file(os_path_join(project_path, sub_dir, PDV_REQ_FILE_NAME), 'aedev_c', make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert set(pdv.pdv_val('dev_requires')) == {'ae_b'}
        assert pdv.pdv_val('docs_requires') == []
        assert set(pdv.pdv_val('install_requires')) == pkgs
        assert pdv.pdv_val('tests_requires') == []
        assert pdv.pdv_val('check_reqs_cool') == []
        assert set(pdv.pdv_val('check_reqs_hot')) == pkgs

    def test_root_project_in_docs(self, tmp_path):
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        project_path = os_path_join(parent_dir, "nsn")
        docs_dir = os_path_join(project_path, DOCS_FOLDER)
        common_dir = os_path_join(project_path, TEMPLATES_FOLDER)
        sphinx_conf = os_path_join(docs_dir, 'conf.py')
        os.makedirs(docs_dir)
        os.makedirs(common_dir)
        write_file(sphinx_conf, "file-content-irrelevant")

        with in_wd(docs_dir):
            pdv = ProjectDevVars(project_path='..')  # simulate call from within sphinx conf.py file

        assert pdv['project_path'] == norm_path(project_path)

    def test_root_project_project_version(self, tmp_path):
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        namespace = "nsn"
        project_path = os_path_join(parent_dir, namespace)
        docs_dir = os_path_join(project_path, DOCS_FOLDER)
        tpl_dir = os_path_join(project_path, TEMPLATES_FOLDER)
        file_name = os_path_join(project_path, namespace + '.py')
        project_version = "12.33.444"
        os.makedirs(docs_dir)
        os.makedirs(tpl_dir)
        write_file(file_name, f"{VERSION_PREFIX}{project_version}{VERSION_QUOTE}")

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['project_version'] == project_version

    def test_setup_kwargs_minimum_python_version(self, tmp_path):
        pdv = ProjectDevVars(project_path=str(tmp_path))

        assert 'MIN_PYTHON_VERSION' in pdv
        assert pdv['MIN_PYTHON_VERSION'] == PDV_MIN_PYTHON_VERSION
        assert pdv['MIN_PYTHON_VERSION'] == PDV_MIN_PYTHON_VERSION

        assert pdv.pdv_val('setup_kwargs')['python_requires'].endswith(PDV_MIN_PYTHON_VERSION)
        assert any(PDV_MIN_PYTHON_VERSION in _ for _ in pdv.pdv_val('setup_kwargs')['classifiers'])

    def test_setup_pdv_via_project_local_env_file(self, tmp_path, monkeypatch):
        # w/o next line fails in "pjm check" on local machine (pjm loads PDV_AUTHOR in os.environ), but pass in PyCharm
        monkeypatch.delenv('PDV_AUTHOR', raising=False)

        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        project_name = "tst_pkg"
        project_path = os_path_join(parent_dir, project_name)
        env_file = os_path_join(project_path, '.env')
        author = 'App Config Author Name'
        repo_domain = "repo_url.host.domain"
        repo_url = repo_domain + "/project_name.git"
        write_file(env_file, f'PDV_AUTHOR="{author}"   # env var with comment\nPDV_repo_url={repo_url}', make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path, repo_domain=repo_domain)

        assert pdv['AUTHOR'] == author
        assert pdv.pdv_val('setup_kwargs')['author'] == author

        assert pdv['repo_url'] == repo_url
        assert pdv.pdv_val('setup_kwargs')['url'] == repo_url


class TestProjectTypeAndResources:
    """ project type, modules and resources unit tests """
    def test_app_flat_layout(self, tmp_path):
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        project_name = 'app_project'
        project_path = os_path_join(parent_dir, project_name)
        main_file = os_path_join(project_path, 'main' + '.py')
        write_file(main_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)
        write_file(os_path_join(project_path, 'pkg_add.kv'), "package_data content", make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == project_path
        assert pdv['project_name'] == project_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == APP_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == main_file

        pkg_data = pdv.pdv_val('package_data')
        assert isinstance(pkg_data, dict) and len(pkg_data) == 1
        assert pkg_data[''] == ['pkg_add.kv']

    def test_app_in_namespace(self, tmp_path):     # app with namespace is currently no used
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        namespace_name = 'nsn'
        portion_name = 'app_project'
        project_name = namespace_name + '_' + portion_name
        project_path = os_path_join(parent_dir, project_name)
        namespace_sub_dir = os_path_join(project_path, namespace_name)
        write_file(os_path_join(namespace_sub_dir, portion_name, 'pkg_add.kv'), "package_data content", make_dirs=True)
        # only for kivy app: write_file(os_path_join(project_path, 'buildozer.spec'), "# build spec content")
        write_file(os_path_join(namespace_sub_dir, 'main' + '.py'), f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}")

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['namespace_name'] == namespace_name
        assert pdv['package_path'] == os_path_join(namespace_sub_dir, portion_name)
        assert pdv['project_path'] == norm_path(project_path) == project_path
        assert pdv['project_name'] == project_name
        assert pdv['project_type'] == APP_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == os_path_join(namespace_sub_dir, 'main' + '.py')

        pkg_data = pdv.pdv_val('package_data')
        assert isinstance(pkg_data, dict) and len(pkg_data) == 1
        assert pkg_data[''] == ['pkg_add.kv']

    def test_app_dunder_main(self, tmp_path):
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        project_name = 'appName'
        project_path = os_path_join(parent_dir, project_name)
        write_file(os_path_join(project_path, 'buildozer.spec'), "spec content", make_dirs=True)
        write_file(os_path_join(project_path, '__main__' + '.py'), f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}")

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == project_path
        assert pdv['project_name'] == project_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == APP_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == os_path_join(project_path, '__main__' + '.py')

    def test_django_project(self, new_prj_path):
        write_file(os_path_join(new_prj_path, 'manage.py'), "any content", make_dirs=True)
        write_file(os_path_join(new_prj_path, tst_project_name, '__init__' + '.py'),
                   f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}",
                   make_dirs=True)

        pdv = ProjectDevVars(project_path=new_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == new_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == new_prj_path
        assert pdv['project_type'] == DJANGO_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == os_path_join(new_prj_path, tst_project_name, '__init__' + '.py')

    def test_inexistent_project_path(self, new_prj_path):
        pdv = ProjectDevVars(project_path=new_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == new_prj_path
        assert pdv['project_path'] == new_prj_path
        assert pdv['portion_name'] == ""
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_type'] == NO_PRJ
        assert pdv['project_version'] == ''
        # noinspection bad-argument-type
        assert pdv['version_file'] == os_path_join(new_prj_path, os_path_basename(new_prj_path) + '.py')

    def test_invalid_project_path(self):
        project_path = "invalid:_project_path"

        pdv = ProjectDevVars(project_path=project_path)

        assert isinstance(pdv, dict)
        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == norm_path(project_path)
        assert pdv['portion_name'] == ""
        assert pdv['project_name'] == project_path
        assert pdv['project_path'].endswith("/" + project_path)
        assert pdv['project_type'] == NO_PRJ
        assert pdv['project_version'] == ''
        assert pdv['version_file'] == os_path_join(norm_path(project_path), project_path + '.py')

    def test_module(self, tmp_path):
        mod_name = pkg_name = 'ttt_pkg'
        project_path = os_path_join(str(tmp_path), pkg_name)    # parent folder not in PDV_PARENT_FOLDERS
        module_path = os_path_join(project_path, mod_name + '.py')
        write_file(module_path, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == project_path
        assert pdv['project_name'] == pkg_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == module_path

    def test_module_flat_layout(self, empty_prj_path):
        module_path = os_path_join(empty_prj_path, tst_project_name + '.py')
        write_file(module_path, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}")

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == empty_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == module_path

    def test_module_in_namespace_module(self, empty_prj_path):
        module_path = os_path_join(empty_prj_path, tst_namespace, tst_portion_name + '.py')
        write_file(module_path, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == tst_namespace
        assert pdv['package_path'] == os_path_splitext(module_path)[0]
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == norm_path(empty_prj_path)
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == module_path

    def test_module_src_layout(self, empty_prj_path):
        module_path = os_path_join(empty_prj_path, "src", tst_project_name + '.py')
        write_file(module_path, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == os_path_dirname(module_path)      # modules don't have/use package_data:
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == module_path

    def test_module_with_template(self, empty_prj_path):
        write_file(os_path_join(empty_prj_path, tst_project_name + '.py'), f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}")
        write_file(os_path_join(empty_prj_path, TEMPLATES_FOLDER, 'template.file'), "tpl file content", make_dirs=True)

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == empty_prj_path
        assert pdv['project_type'] == MODULE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == os_path_join(empty_prj_path, tst_project_name + '.py')

        pkg_data = pdv.pdv_val('package_data')
        assert isinstance(pkg_data, dict) and len(pkg_data) == 1
        assert pkg_data[''] == [os_path_join(TEMPLATES_FOLDER, 'template.file')]

    def test_namespace_root_module(self, tmp_path):
        namespace = 'root X'                                        # namespace name with space
        project_name = namespace + "_" + namespace
        project_path = os_path_join(str(tmp_path), project_name)    # parent folder not in PDV_PARENT_FOLDERS
        ver_file = os_path_join(project_path, namespace, namespace + '.py')
        write_file(ver_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['namespace_name'] == namespace
        assert pdv['package_path'] == os_path_join(project_path, namespace, namespace)
        assert pdv['project_name'] == project_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == ROOT_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == ver_file

    def test_namespace_root_package_with_template(self, tmp_path):
        namespace = 'name_space'                                    # namespace name with underscore
        project_name = namespace + "_" + namespace
        project_path = os_path_join(str(tmp_path), project_name)    # parent folder not in PDV_PARENT_FOLDERS
        nss_dir = os_path_join(project_path, namespace, namespace)
        write_file(os_path_join(nss_dir, '__init__' + '.py'), f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)
        write_file(os_path_join(nss_dir, TEMPLATES_FOLDER, 'template.file'), "template file content", make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['namespace_name'] == namespace
        assert pdv['package_path'] == nss_dir
        assert pdv['project_name'] == project_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == ROOT_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == os_path_join(nss_dir, '__init__' + '.py')

        pkg_data = pdv.pdv_val('package_data')
        assert isinstance(pkg_data, dict) and len(pkg_data) == 1
        assert pkg_data[''] == [os_path_join(TEMPLATES_FOLDER, 'template.file')]

    def test_namespace_root_project(self, tmp_path):
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        project_name = tst_namespace + "_" + tst_namespace
        project_path = os_path_join(parent_dir, project_name)
        package_path = os_path_join(project_path, tst_namespace, tst_namespace)
        ver_file = os_path_join(package_path, '__init__' + '.py')
        write_file(ver_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['namespace_name'] == tst_namespace
        assert pdv['package_path'] == package_path
        assert pdv['project_name'] == project_name
        assert pdv['project_path'] == project_path
        assert pdv['project_type'] == ROOT_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == ver_file

    def test_new_project_under_parent(self, empty_prj_path):
        project_name = os_path_basename(empty_prj_path)

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == empty_prj_path
        assert pdv['project_name'] == project_name
        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_type'] == NO_PRJ
        assert pdv['project_version'] == ''
        # noinspection bad-argument-type
        assert pdv['version_file'] == os_path_join(empty_prj_path, os_path_basename(empty_prj_path) + '.py')

    def test_no_project_type(self, empty_prj_path):
        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == empty_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == norm_path(empty_prj_path)
        assert pdv['project_type'] == NO_PRJ
        assert pdv['project_version'] == ''
        # noinspection bad-argument-type
        assert pdv['version_file'] == os_path_join(empty_prj_path, os_path_basename(empty_prj_path) + '.py')

    def test_package_flat_layout(self, empty_prj_path):
        package_root = empty_prj_path
        tst_file1 = os_path_join(package_root, '__init__' + '.py')
        tst_file2 = os_path_join(package_root, "extra_mod_name" + '.py')
        write_file(tst_file1, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)
        write_file(tst_file2, "var_name = 6")

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == package_root
        assert pdv['portion_name'] == ""
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == norm_path(empty_prj_path)
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == tst_file1

    def test_package_in_namespace(self, empty_prj_path):
        mod_name = 'xtra_module1'
        package_root = os_path_join(empty_prj_path, tst_namespace, tst_portion_name)
        tst_file1 = os_path_join(package_root, '__init__' + '.py')
        tst_file2 = os_path_join(package_root, mod_name + '.py')
        write_file(tst_file1, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)
        write_file(tst_file2, "var_name = 6")

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == tst_namespace
        assert pdv['package_path'] == package_root
        assert pdv['portion_name'] == tst_portion_name
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == norm_path(empty_prj_path)
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == tst_file1

    def test_package_src_layout(self, empty_prj_path):
        pkg_path = os_path_join(empty_prj_path, "src", tst_project_name)
        ver_path = os_path_join(pkg_path, '__init__' + '.py')
        write_file(ver_path, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == pkg_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == ver_path

    def test_package_top_level_layout(self, empty_prj_path):
        pkg_path = os_path_join(empty_prj_path, tst_project_name)
        ver_path = os_path_join(pkg_path, '__init__' + '.py')
        write_file(ver_path, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == pkg_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == ver_path

    def test_package_with_namespace(self, empty_prj_path):
        pkg_path = os_path_join(empty_prj_path, tst_namespace, tst_portion_name)
        ver_path = os_path_join(pkg_path, '__init__' + '.py')
        write_file(ver_path, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == tst_namespace
        assert pdv['package_path'] == pkg_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == ver_path

    def test_package_with_template(self, empty_prj_path):
        pkg_path = os_path_join(empty_prj_path, tst_project_name)
        ver_path = os_path_join(pkg_path, '__init__' + '.py')
        write_file(ver_path, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)
        write_file(os_path_join(pkg_path, TEMPLATES_FOLDER, 'template.file'), "template file content", make_dirs=True)

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == pkg_path
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == ver_path

        pkg_data = pdv.pdv_val('package_data')
        assert isinstance(pkg_data, dict) and len(pkg_data) == 1
        assert pkg_data[''] == [os_path_join(TEMPLATES_FOLDER, 'template.file')]

    def test_parent_project(self, empty_prj_path):
        parent_dir = str(os_path_dirname(empty_prj_path))
        parent_name = os_path_basename(parent_dir)
        child_prj_name = os_path_basename(empty_prj_path)

        pdv = ProjectDevVars(project_path=parent_dir)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == parent_dir
        assert pdv['project_name'] == parent_name
        assert pdv['project_path'] == parent_dir
        assert pdv['project_type'] == PARENT_PRJ
        assert pdv['project_version'] == ''

        chi_vars = pdv.pdv_val('children_project_vars')
        assert isinstance(chi_vars, dict) and len(chi_vars) == 1
        assert child_prj_name in chi_vars
        assert chi_vars[child_prj_name]['import_name'] == child_prj_name
        assert chi_vars[child_prj_name]['parent_folder'] == parent_name
        assert chi_vars[child_prj_name]['project_name'] == child_prj_name
        assert chi_vars[child_prj_name]['project_path'] == empty_prj_path

    def test_playground_project(self, tmp_path):
        parent_dir = os_path_join(str(tmp_path), DEF_PROJECT_PARENT_FOLDER)
        project_name = 'test_project_playground'
        project_path = os_path_join(parent_dir, project_name)
        ver_file = os_path_join(project_path, project_name + '.py')
        write_file(ver_file, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}", make_dirs=True)

        pdv = ProjectDevVars(project_path=project_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == project_path
        assert pdv['project_name'] == project_name
        assert pdv['project_path'] == norm_path(project_path)
        assert pdv['project_type'] == PLAYGROUND_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == ver_file

    def test_sub_package(self, empty_prj_path):
        mod_name = 'x_module1'
        tst_file1 = os_path_join(empty_prj_path, '__init__' + '.py')
        tst_file2 = os_path_join(empty_prj_path, mod_name + '.py')
        write_file(tst_file1, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}")
        write_file(tst_file2, "v_nam = 6")

        pdv = ProjectDevVars(project_path=empty_prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == empty_prj_path
        assert pdv['project_name'] == tst_project_name
        assert pdv['project_path'] == empty_prj_path
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == tst_file1

    def test_tests_folder_with_conftest(self):
        pdv = ProjectDevVars(project_path=TESTS_FOLDER)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == norm_path(TESTS_FOLDER)
        assert pdv['project_name'] == TESTS_FOLDER
        assert pdv['project_path'] == norm_path(TESTS_FOLDER)
        assert pdv['project_type'] == NO_PRJ
        assert pdv['project_version'] == ''
        assert pdv['version_file'] == os_path_join(norm_path(TESTS_FOLDER), TESTS_FOLDER + '.py')

    def test_two_modules_package(self, tmp_path):
        prj_path = str(tmp_path)    # parent folder not in PDV_PARENT_FOLDERS
        prj_dir = os_path_basename(prj_path)
        mod1 = 'mod1'
        mod2 = 'mod2'
        tst_init = os_path_join(prj_path, '__init__' + '.py')
        tst_file1 = os_path_join(prj_path, mod1 + '.py')
        tst_file2 = os_path_join(prj_path, mod2 + '.py')
        write_file(tst_init, f"{VERSION_PREFIX}1.2.3{VERSION_QUOTE}")
        write_file(tst_file1, "v = 6")
        write_file(tst_file2, "v = 99")

        pdv = ProjectDevVars(project_path=prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == norm_path(prj_path)
        assert pdv['project_name'] == prj_dir
        assert pdv['project_path'] == norm_path(prj_path)
        assert pdv['project_type'] == PACKAGE_PRJ
        assert pdv['project_version'] == '1.2.3'
        assert pdv['version_file'] == tst_init

    def test_two_modules_no_init(self, tmp_path):
        prj_path = str(tmp_path)    # parent folder not in PDV_PARENT_FOLDERS
        mod1 = 'mod1'
        mod2 = 'mod2'
        tst_file1 = os_path_join(prj_path, mod1 + '.py')
        tst_file2 = os_path_join(prj_path, mod2 + '.py')
        write_file(tst_file1, "v = 3")
        write_file(tst_file2, "v = 55")

        pdv = ProjectDevVars(project_path=prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == norm_path(prj_path)
        assert pdv['project_name'] == os_path_basename(prj_path)
        assert pdv['project_path'] == norm_path(prj_path)
        assert pdv['project_type'] == NO_PRJ
        assert pdv['project_version'] == ''
        assert pdv['version_file'] == os_path_join(prj_path, os_path_basename(prj_path) + '.py')

    def test_two_namespace_modules_no_init(self, tmp_path):
        prj_path = str(tmp_path)    # parent folder not in PDV_PARENT_FOLDERS
        mod1 = 'mod1'
        mod2 = 'mod2'
        tst_file1 = os_path_join(prj_path, mod1 + '.py')
        tst_file2 = os_path_join(prj_path, mod2 + '.py')
        write_file(tst_file1, "v = 3")
        write_file(tst_file2, "v = 55")

        pdv = ProjectDevVars(project_path=prj_path)

        assert pdv['namespace_name'] == ""
        assert pdv['package_path'] == norm_path(prj_path)
        assert pdv['project_name'] == os_path_basename(prj_path)
        assert pdv['project_path'] == norm_path(prj_path)
        assert pdv['project_type'] == NO_PRJ
        assert pdv['project_version'] == ''
        assert pdv['version_file'] == os_path_join(prj_path, os_path_basename(prj_path) + '.py')
