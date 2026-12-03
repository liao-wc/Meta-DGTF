# -*- coding: utf-8 -*-
"""Repository-level multi-file refactor eval on psf/requests."""
import json
import shutil
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "dgtf_memory" / "evals" / "work"
REPO_SRC = ROOT / "dgtf_memory" / "evals" / "repos" / "requests-2.32.3"
BASE = "https://127.0.0.1:8765"


def token():
    return (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()


def call(prompt, test_path, steps=40):
    u = (BASE + "/api/agent/loop/engineer?q=" + urllib.parse.quote(prompt) +
         "&test=" + urllib.parse.quote(test_path) +
         "&steps=" + str(steps) + "&t=" + token())
    ctx = ssl._create_unverified_context()
    return json.loads(urllib.request.urlopen(
        u, context=ctx, timeout=420).read().decode("utf-8", "replace"))


def prep(name):
    target = WORK / name
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(REPO_SRC, target,
                    ignore=shutil.ignore_patterns("__pycache__", ".git"))
    return target


def write_test(name, body):
    p = WORK / ("test_multifile_" + name + ".py")
    p.write_text(body, encoding="utf-8")
    return "dgtf_memory/evals/work/test_multifile_" + name + ".py"


def seed_rename(repo):
    (repo / "src" / "requests" / "urlutil.py").write_text(
        "def normalize_name(text):\n"
        "    return str(text).strip().lower()\n", encoding="utf-8")
    utils = repo / "src" / "requests" / "utils.py"
    utils.write_text(utils.read_text(encoding="utf-8") +
                     "\nfrom .urlutil import normalize_name\n\n"
                     "def url_key(value):\n"
                     "    return normalize_name(value)\n", encoding="utf-8")
    api = repo / "src" / "requests" / "api.py"
    api.write_text(api.read_text(encoding="utf-8") +
                   "\nfrom .urlutil import normalize_name\n\n"
                   "def api_key(value):\n"
                   "    return normalize_name(value)\n", encoding="utf-8")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_super_agent.src import agent_loop as al
    cases = []

    repo = prep("repo_multifile_new")
    test = write_test("new",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_new' / 'src'))\n"
        "from requests.slug import slugify\n"
        "from requests.utils import build_url_slug\n"
        "from requests.api import slug_url\n\n"
        "def test_feature():\n"
        "    assert slugify('Hello World') == 'hello-world'\n"
        "    assert build_url_slug('https://x/', 'Hello World') == 'https://x/hello-world'\n"
        "    assert slug_url('https://x/Hello World') == 'https://x/hello-world'\n")
    cases.append(("new_module_3files",
        "在 dgtf_memory/evals/work/repo_multifile_new 中完成三文件特性："
        "1) 新建 src/requests/slug.py，提供 slugify(text)（小写、空白转连字符、去首尾连字符）；"
        "2) 在 src/requests/utils.py 增加 build_url_slug(base, text)，用 slugify 拼接；"
        "3) 在 src/requests/api.py 增加 slug_url(url)，把 URL 最后一段 slug 化。"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_new.py，不要搜索。", test))

    repo = prep("repo_multifile_rename")
    seed_rename(repo)
    test = write_test("rename",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_rename' / 'src'))\n"
        "from requests.urlutil import slug_name\n"
        "from requests.utils import url_key\n"
        "from requests.api import api_key\n\n"
        "def test_rename():\n"
        "    assert slug_name(' Hello ') == 'hello'\n"
        "    assert url_key(' A ') == 'a'\n"
        "    assert api_key(' B ') == 'b'\n")
    cases.append(("rename_3files",
        "在 dgtf_memory/evals/work/repo_multifile_rename 中把 "
        "src/requests/urlutil.py 的 normalize_name 重命名为 slug_name，"
        "并同步更新 src/requests/utils.py 与 src/requests/api.py 的 import 和调用；"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_rename.py，不要搜索。", test))

    repo = prep("repo_multifile_four")
    test = write_test("four",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_four' / 'src'))\n"
        "from requests.tokenize import split_tokens\n"
        "from requests.utils import normalize_tokens\n"
        "from requests.api import token_count\n"
        "from requests.compat import is_tokenized\n\n"
        "def test_four():\n"
        "    assert split_tokens('A,b c') == ['a', 'b', 'c']\n"
        "    assert normalize_tokens('A,b c') == 'a,b,c'\n"
        "    assert token_count('A,b c') == 3\n"
        "    assert is_tokenized('a,b') is True\n")
    cases.append(("feature_4files",
        "在 dgtf_memory/evals/work/repo_multifile_four 中完成四文件特性："
        "1) 新建 src/requests/tokenize.py，提供 split_tokens(text)（逗号/空白分割、转小写、去空项）；"
        "2) src/requests/utils.py 增加 normalize_tokens(text)，用 split_tokens 以逗号拼接；"
        "3) src/requests/api.py 增加 token_count(text)，返回 token 数；"
        "4) src/requests/compat.py 增加 is_tokenized(text)，含逗号返回 True。"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_four.py，不要搜索。", test))

    repo = prep("repo_multifile_bugfix")
    (repo / "src" / "requests" / "urlutil.py").write_text(
        "def join_parts(a, b):\n"
        "    return str(a).strip() + str(b).strip()\n", encoding="utf-8")
    utils = repo / "src" / "requests" / "utils.py"
    utils.write_text(utils.read_text(encoding="utf-8") +
                     "\nfrom .urlutil import join_parts\n\n"
                     "def path_join(a, b):\n"
                     "    return join_parts(a, b)\n", encoding="utf-8")
    api = repo / "src" / "requests" / "api.py"
    api.write_text(api.read_text(encoding="utf-8") +
                   "\nfrom .urlutil import join_parts\n\n"
                   "def url_join(a, b):\n"
                   "    return join_parts(a, b)\n", encoding="utf-8")
    test = write_test("bugfix",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_bugfix' / 'src'))\n"
        "from requests.urlutil import join_parts\n"
        "from requests.utils import path_join\n"
        "from requests.api import url_join\n\n"
        "def test_join():\n"
        "    assert join_parts('a', 'b') == 'a/b'\n"
        "    assert path_join('a', 'b') == 'a/b'\n"
        "    assert url_join('a', 'b') == 'a/b'\n")
    cases.append(("bugfix_3files",
        "在 dgtf_memory/evals/work/repo_multifile_bugfix 中修复 join_parts："
        "两个部分之间必须有 '/' 分隔符；并检查 src/requests/utils.py 与 "
        "src/requests/api.py 的调用仍正确。然后运行目标测试 "
        "dgtf_memory/evals/work/test_multifile_bugfix.py，不要搜索。", test))

    repo = prep("repo_multifile_class")
    (repo / "src" / "requests" / "urlutil.py").write_text(
        "class legacyName:\n"
        "    def __init__(self, value):\n"
        "        self.value = str(value).strip().lower()\n",
        encoding="utf-8")
    utils = repo / "src" / "requests" / "utils.py"
    utils.write_text(utils.read_text(encoding="utf-8") +
                     "\nfrom .urlutil import legacyName\n\n"
                     "def make_name(value):\n"
                     "    return legacyName(value).value\n", encoding="utf-8")
    api = repo / "src" / "requests" / "api.py"
    api.write_text(api.read_text(encoding="utf-8") +
                   "\nfrom .urlutil import legacyName\n\n"
                   "def api_name(value):\n"
                   "    return legacyName(value).value\n", encoding="utf-8")
    test = write_test("class",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_class' / 'src'))\n"
        "from requests.urlutil import UrlName\n"
        "from requests.utils import make_name\n"
        "from requests.api import api_name\n\n"
        "def test_rename_class():\n"
        "    assert UrlName(' A ').value == 'a'\n"
        "    assert make_name(' A ') == 'a'\n"
        "    assert api_name(' B ') == 'b'\n")
    cases.append(("rename_class_3files",
        "在 dgtf_memory/evals/work/repo_multifile_class 中把 "
        "src/requests/urlutil.py 的类 legacyName 重命名为 UrlName，"
        "并同步更新 src/requests/utils.py 与 src/requests/api.py 的 import 和调用；"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_class.py，不要搜索。", test))

    repo = prep("repo_multifile_six")
    test = write_test("six", """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_six' / 'src'))
from requests.textnorm import normalize_space
from requests.utils import norm_value
from requests.api import norm_api
from requests.compat import norm_compat
from requests.models import norm_model
from requests.structures import norm_struct

def test_six():
    assert normalize_space(' A  B ') == 'a b'
    assert norm_value(' A  B ') == 'a b'
    assert norm_api(' A  B ') == 'a b'
    assert norm_compat(' A  B ') == 'a b'
    assert norm_model(' A  B ') == 'a b'
    assert norm_struct(' A  B ') == 'a b'
""")
    cases.append(("feature_6files",
        "在 dgtf_memory/evals/work/repo_multifile_six 中完成六文件特性："
        "1) 新建 src/requests/textnorm.py，提供 normalize_space(text)（转小写、连续空白压成一个空格、去首尾空格）；"
        "2) src/requests/utils.py 增加 norm_value(text)；"
        "3) src/requests/api.py 增加 norm_api(text)；"
        "4) src/requests/compat.py 增加 norm_compat(text)；"
        "5) src/requests/models.py 增加 norm_model(text)；"
        "6) src/requests/structures.py 增加 norm_struct(text)；"
        "后 5 个函数都直接调用 normalize_space。然后运行目标测试 "
        "dgtf_memory/evals/work/test_multifile_six.py，不要搜索。", test))

    repo = prep("repo_multifile_eight")
    test = write_test("eight", """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_eight' / 'src'))
from requests.textnorm8 import normalize_space
from requests.compat import norm_compat
from requests.utils import norm_utils
from requests.api import norm_api
from requests.models import norm_models
from requests.structures import norm_struct
from requests.sessions import norm_sessions
from requests.hooks import norm_hooks
from requests.exceptions import norm_exceptions

def test_eight():
    assert normalize_space(' A  B ') == 'a b'
    assert norm_compat(' A  B ') == 'a b'
    assert norm_utils(' A  B ') == 'a b'
    assert norm_api(' A  B ') == 'a b'
    assert norm_models(' A  B ') == 'a b'
    assert norm_struct(' A  B ') == 'a b'
    assert norm_sessions(' A  B ') == 'a b'
    assert norm_hooks(' A  B ') == 'a b'
    assert norm_exceptions(' A  B ') == 'a b'
""")
    cases.append(("feature_8files",
        "在 dgtf_memory/evals/work/repo_multifile_eight 中完成八文件特性："
        "1) 新建 src/requests/textnorm8.py，提供 normalize_space(text)（转小写、连续空白压成一个空格、去首尾空格）；"
        "2) 在 src/requests/compat.py 增加 norm_compat(text)；"
        "3) src/requests/utils.py 增加 norm_utils(text)；"
        "4) src/requests/api.py 增加 norm_api(text)；"
        "5) src/requests/models.py 增加 norm_models(text)；"
        "6) src/requests/structures.py 增加 norm_struct(text)；"
        "7) src/requests/sessions.py 增加 norm_sessions(text)；"
        "8) src/requests/hooks.py 增加 norm_hooks(text)；"
        "9) src/requests/exceptions.py 增加 norm_exceptions(text)；"
        "后 8 个函数都直接调用 normalize_space。然后运行目标测试 "
        "dgtf_memory/evals/work/test_multifile_eight.py，不要搜索。", test))

    repo = prep("repo_multifile_ten")
    test = write_test("ten", """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_ten' / 'src'))
from requests.textnorm10 import normalize_space
from requests.compat import norm_compat10
from requests.utils import norm_utils10
from requests.api import norm_api10
from requests.models import norm_models10
from requests.structures import norm_struct10
from requests.sessions import norm_sessions10
from requests.hooks import norm_hooks10
from requests.exceptions import norm_exceptions10
from requests._internal_utils import norm_internal10

def test_ten():
    assert normalize_space(' A  B ') == 'a b'
    assert norm_compat10(' A  B ') == 'a b'
    assert norm_utils10(' A  B ') == 'a b'
    assert norm_api10(' A  B ') == 'a b'
    assert norm_models10(' A  B ') == 'a b'
    assert norm_struct10(' A  B ') == 'a b'
    assert norm_sessions10(' A  B ') == 'a b'
    assert norm_hooks10(' A  B ') == 'a b'
    assert norm_exceptions10(' A  B ') == 'a b'
    assert norm_internal10(' A  B ') == 'a b'
""")
    cases.append(("feature_10files",
        "在 dgtf_memory/evals/work/repo_multifile_ten 中完成十文件特性："
        "1) 新建 src/requests/textnorm10.py，提供 normalize_space(text)（转小写、连续空白压成一个空格、去首尾空格）；"
        "2) 在 src/requests/compat.py 增加 norm_compat10(text)；"
        "3) src/requests/utils.py 增加 norm_utils10(text)；"
        "4) src/requests/api.py 增加 norm_api10(text)；"
        "5) src/requests/models.py 增加 norm_models10(text)；"
        "6) src/requests/structures.py 增加 norm_struct10(text)；"
        "7) src/requests/sessions.py 增加 norm_sessions10(text)；"
        "8) src/requests/hooks.py 增加 norm_hooks10(text)；"
        "9) src/requests/exceptions.py 增加 norm_exceptions10(text)；"
        "10) src/requests/_internal_utils.py 增加 norm_internal10(text)；"
        "后 9 个函数都直接调用 normalize_space。然后运行目标测试 "
        "dgtf_memory/evals/work/test_multifile_ten.py，不要搜索。", test))

    repo = prep("repo_multifile_fifteen")
    test = write_test("fifteen", """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_fifteen' / 'src'))
from requests.textnorm15 import normalize_space
from requests.compat import norm_compat15
from requests.utils import norm_utils15
from requests.api import norm_api15
from requests.models import norm_models15
from requests.structures import norm_struct15
from requests.sessions import norm_sessions15
from requests.hooks import norm_hooks15
from requests.exceptions import norm_exceptions15
from requests._internal_utils import norm_internal15
from requests.cookies import norm_cookies15
from requests.auth import norm_auth15
from requests.adapters import norm_adapters15
from requests.status_codes import norm_status15
from requests.certs import norm_certs15

def test_fifteen():
    assert normalize_space(' A  B ') == 'a b'
    assert norm_compat15(' A  B ') == 'a b'
    assert norm_utils15(' A  B ') == 'a b'
    assert norm_api15(' A  B ') == 'a b'
    assert norm_models15(' A  B ') == 'a b'
    assert norm_struct15(' A  B ') == 'a b'
    assert norm_sessions15(' A  B ') == 'a b'
    assert norm_hooks15(' A  B ') == 'a b'
    assert norm_exceptions15(' A  B ') == 'a b'
    assert norm_internal15(' A  B ') == 'a b'
    assert norm_cookies15(' A  B ') == 'a b'
    assert norm_auth15(' A  B ') == 'a b'
    assert norm_adapters15(' A  B ') == 'a b'
    assert norm_status15(' A  B ') == 'a b'
    assert norm_certs15(' A  B ') == 'a b'
""")
    cases.append(("feature_15files",
        "在 dgtf_memory/evals/work/repo_multifile_fifteen 中完成十五文件特性："
        "1) 新建 src/requests/textnorm15.py，提供 normalize_space(text)（转小写、连续空白压成一个空格、去首尾空格）；"
        "2) 在以下 14 个文件各增加一个函数，函数体都直接调用 normalize_space："
        "compat.py→norm_compat15，utils.py→norm_utils15，api.py→norm_api15，"
        "models.py→norm_models15，structures.py→norm_struct15，sessions.py→norm_sessions15，"
        "hooks.py→norm_hooks15，exceptions.py→norm_exceptions15，_internal_utils.py→norm_internal15，"
        "cookies.py→norm_cookies15，auth.py→norm_auth15，adapters.py→norm_adapters15，"
        "status_codes.py→norm_status15，certs.py→norm_certs15。"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_fifteen.py，不要搜索。", test))

    repo = prep("repo_multifile_eighteen")
    test = write_test("eighteen", """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_eighteen' / 'src'))
from requests.textnorm18 import normalize_space
from requests import norm_init18
from requests.__version__ import norm_version18
from requests._internal_utils import norm_internal18
from requests.adapters import norm_adapters18
from requests.api import norm_api18
from requests.auth import norm_auth18
from requests.certs import norm_certs18
from requests.compat import norm_compat18
from requests.cookies import norm_cookies18
from requests.exceptions import norm_exceptions18
from requests.help import norm_help18
from requests.hooks import norm_hooks18
from requests.models import norm_models18
from requests.packages import norm_packages18
from requests.sessions import norm_sessions18
from requests.status_codes import norm_status18
from requests.structures import norm_struct18
from requests.utils import norm_utils18

def test_eighteen():
    vals = [normalize_space(' A  B '), norm_init18(' A  B '),
            norm_version18(' A  B '), norm_internal18(' A  B '),
            norm_adapters18(' A  B '), norm_api18(' A  B '),
            norm_auth18(' A  B '), norm_certs18(' A  B '),
            norm_compat18(' A  B '), norm_cookies18(' A  B '),
            norm_exceptions18(' A  B '), norm_help18(' A  B '),
            norm_hooks18(' A  B '), norm_models18(' A  B '),
            norm_packages18(' A  B '), norm_sessions18(' A  B '),
            norm_status18(' A  B '), norm_struct18(' A  B '),
            norm_utils18(' A  B ')]
    assert all(v == 'a b' for v in vals)
""")
    cases.append(("feature_18files",
        "在 dgtf_memory/evals/work/repo_multifile_eighteen 中完成十八文件特性："
        "1) 新建 src/requests/textnorm18.py，提供 normalize_space(text)（转小写、连续空白压成一个空格、去首尾空格）；"
        "2) 在 requests 的 18 个文件中各追加一个函数，函数体都直接调用 normalize_space："
        "__init__.py→norm_init18，__version__.py→norm_version18，_internal_utils.py→norm_internal18，"
        "adapters.py→norm_adapters18，api.py→norm_api18，auth.py→norm_auth18，certs.py→norm_certs18，"
        "compat.py→norm_compat18，cookies.py→norm_cookies18，exceptions.py→norm_exceptions18，"
        "help.py→norm_help18，hooks.py→norm_hooks18，models.py→norm_models18，packages.py→norm_packages18，"
        "sessions.py→norm_sessions18，status_codes.py→norm_status18，structures.py→norm_struct18，"
        "utils.py→norm_utils18。"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_eighteen.py，不要搜索。", test))

    repo = prep("repo_multifile_migrate")
    compat = repo / "src" / "requests" / "compat.py"
    compat.write_text(compat.read_text(encoding="utf-8") +
        "\n\ndef legacy_join(a, b):\n"
        "    return str(a) + '-' + str(b)\n", encoding="utf-8")
    for fname, fname_fn in (("utils.py", "util_join"),
                            ("api.py", "api_join"),
                            ("models.py", "model_join"),
                            ("sessions.py", "session_join"),
                            ("adapters.py", "adapter_join"),
                            ("auth.py", "auth_join"),
                            ("cookies.py", "cookie_join"),
                            ("structures.py", "struct_join")):
        fp = repo / "src" / "requests" / fname
        fp.write_text(fp.read_text(encoding="utf-8") +
            "\nfrom .compat import legacy_join\n\n"
            "def " + fname_fn + "(a, b):\n"
            "    return legacy_join(a, b)\n", encoding="utf-8")
    test = write_test("migrate", """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_migrate' / 'src'))
from requests.joinutil import new_join
from requests.utils import util_join
from requests.api import api_join
from requests.models import model_join
from requests.sessions import session_join
from requests.adapters import adapter_join
from requests.auth import auth_join
from requests.cookies import cookie_join
from requests.structures import struct_join

def test_migration():
    assert new_join('a', 'b') == 'a/b'
    assert util_join('a', 'b') == 'a/b'
    assert api_join('a', 'b') == 'a/b'
    assert model_join('a', 'b') == 'a/b'
    assert session_join('a', 'b') == 'a/b'
    assert adapter_join('a', 'b') == 'a/b'
    assert auth_join('a', 'b') == 'a/b'
    assert cookie_join('a', 'b') == 'a/b'
    assert struct_join('a', 'b') == 'a/b'
    src = Path(__file__).parent / 'repo_multifile_migrate' / 'src'
    bad = [str(x) for x in src.rglob('*.py') if 'legacy_join' in x.read_text(encoding='utf-8')]
    assert not bad, bad
""")
    cases.append(("migrate_10files",
        "在 dgtf_memory/evals/work/repo_multifile_migrate 中完成迁移："
        "把旧的 legacy_join 迁移到新模块 src/requests/joinutil.py 的 new_join(a, b)（返回 a + '/' + b）。"
        "要求：1) 新建 joinutil.py；2) 更新 utils.py/api.py/models.py/sessions.py/"
        "adapters.py/auth.py/cookies.py/structures.py 的 import 和调用，改用 new_join；"
        "3) 删除 compat.py 里的 legacy_join 定义，并在整个仓库中不再出现 legacy_join；"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_migrate.py。", test))

    repo = prep("repo_multifile_migrate18")
    compat = repo / "src" / "requests" / "compat.py"
    compat.write_text(compat.read_text(encoding="utf-8") +
        "\n\ndef legacy_join(a, b):\n"
        "    return str(a) + '-' + str(b)\n", encoding="utf-8")
    mig18 = (("__init__.py", "m_init18"),
             ("__version__.py", "m_version18"),
             ("_internal_utils.py", "m_internal18"),
             ("adapters.py", "m_adapters18"),
             ("api.py", "m_api18"),
             ("auth.py", "m_auth18"),
             ("certs.py", "m_certs18"),
             ("cookies.py", "m_cookies18"),
             ("exceptions.py", "m_exceptions18"),
             ("help.py", "m_help18"),
             ("hooks.py", "m_hooks18"),
             ("models.py", "m_models18"),
             ("packages.py", "m_packages18"),
             ("sessions.py", "m_sessions18"),
             ("status_codes.py", "m_status18"),
             ("structures.py", "m_struct18"),
             ("utils.py", "m_utils18"))
    for fname, fn in mig18:
        fp = repo / "src" / "requests" / fname
        fp.write_text(fp.read_text(encoding="utf-8") +
            "\nfrom .compat import legacy_join\n\n"
            "def " + fn + "(a, b):\n"
            "    return legacy_join(a, b)\n", encoding="utf-8")
    test = write_test("migrate18", """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_migrate18' / 'src'))
from requests.joinutil18 import new_join
from requests import m_init18
from requests.__version__ import m_version18
from requests._internal_utils import m_internal18
from requests.adapters import m_adapters18
from requests.api import m_api18
from requests.auth import m_auth18
from requests.certs import m_certs18
from requests.cookies import m_cookies18
from requests.exceptions import m_exceptions18
from requests.help import m_help18
from requests.hooks import m_hooks18
from requests.models import m_models18
from requests.packages import m_packages18
from requests.sessions import m_sessions18
from requests.status_codes import m_status18
from requests.structures import m_struct18
from requests.utils import m_utils18

def test_migration18():
    vals = [new_join('a', 'b'), m_init18('a', 'b'), m_version18('a', 'b'),
            m_internal18('a', 'b'), m_adapters18('a', 'b'),
            m_api18('a', 'b'), m_auth18('a', 'b'), m_certs18('a', 'b'),
            m_cookies18('a', 'b'), m_exceptions18('a', 'b'),
            m_help18('a', 'b'), m_hooks18('a', 'b'),
            m_models18('a', 'b'), m_packages18('a', 'b'),
            m_sessions18('a', 'b'), m_status18('a', 'b'),
            m_struct18('a', 'b'), m_utils18('a', 'b')]
    assert all(v == 'a/b' for v in vals)
    src = Path(__file__).parent / 'repo_multifile_migrate18' / 'src'
    bad = [str(x) for x in src.rglob('*.py') if 'legacy_join' in x.read_text(encoding='utf-8')]
    assert not bad, bad
""")
    cases.append(("migrate_18files",
        "在 dgtf_memory/evals/work/repo_multifile_migrate18 中完成迁移："
        "把旧 legacy_join 迁移到新模块 src/requests/joinutil18.py 的 new_join(a, b)（返回 a + '/' + b）。"
        "要求：1) 新建 joinutil18.py；2) 更新 __init__.py/__version__.py/_internal_utils.py/"
        "adapters.py/api.py/auth.py/certs.py/cookies.py/exceptions.py/help.py/hooks.py/models.py/"
        "packages.py/sessions.py/status_codes.py/structures.py/utils.py 共 17 个文件的 import 和调用；"
        "3) 删除 compat.py 里的 legacy_join 定义，全仓库不再出现 legacy_join。"
        "可用 replace_in_files 一次替换多个文件。"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_migrate18.py。", test))

    repo = prep("repo_multifile_dual")
    compat = repo / "src" / "requests" / "compat.py"
    compat.write_text(compat.read_text(encoding="utf-8") +
        "\n\ndef legacy_join(a, b):\n"
        "    return str(a) + '-' + str(b)\n\n"
        "def legacy_split(value):\n"
        "    return str(value).split('/')\n", encoding="utf-8")
    dual = (("utils.py", "u_join", "u_split"),
            ("api.py", "a_join", "a_split"),
            ("models.py", "mo_join", "mo_split"),
            ("sessions.py", "se_join", "se_split"),
            ("adapters.py", "ad_join", "ad_split"),
            ("auth.py", "au_join", "au_split"),
            ("cookies.py", "co_join", "co_split"),
            ("structures.py", "st_join", "st_split"))
    for fname, fj, fs in dual:
        fp = repo / "src" / "requests" / fname
        fp.write_text(fp.read_text(encoding="utf-8") +
            "\nfrom .compat import legacy_join, legacy_split\n\n"
            "def " + fj + "(a, b):\n"
            "    return legacy_join(a, b)\n\n"
            "def " + fs + "(value):\n"
            "    return legacy_split(value)\n", encoding="utf-8")
    test = write_test("dual", """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_dual' / 'src'))
from requests.textutil2 import new_join, new_split
from requests.utils import u_join, u_split
from requests.api import a_join, a_split
from requests.models import mo_join, mo_split
from requests.sessions import se_join, se_split
from requests.adapters import ad_join, ad_split
from requests.auth import au_join, au_split
from requests.cookies import co_join, co_split
from requests.structures import st_join, st_split

def test_dual_migration():
    assert new_join('a', 'b') == 'a/b'
    assert new_split('a/b') == ['a', 'b']
    fns = [(u_join, u_split), (a_join, a_split), (mo_join, mo_split),
           (se_join, se_split), (ad_join, ad_split), (au_join, au_split),
           (co_join, co_split), (st_join, st_split)]
    for j, s in fns:
        assert j('a', 'b') == 'a/b'
        assert s('a/b') == ['a', 'b']
    src = Path(__file__).parent / 'repo_multifile_dual' / 'src'
    bad = [str(x) for x in src.rglob('*.py')
           if ('legacy_join' in x.read_text(encoding='utf-8') or
               'legacy_split' in x.read_text(encoding='utf-8'))]
    assert not bad, bad
""")
    cases.append(("migrate_dual_10files",
        "在 dgtf_memory/evals/work/repo_multifile_dual 中完成双符号迁移："
        "把旧的 legacy_join / legacy_split 迁移到新模块 src/requests/textutil2.py 的 "
        "new_join(a,b)=a + '/' + b 与 new_split(value)=value.split('/')。"
        "要求：1) 新建 textutil2.py；2) 更新 utils.py/api.py/models.py/sessions.py/"
        "adapters.py/auth.py/cookies.py/structures.py 共 8 个文件的 import 和调用；"
        "3) 删除 compat.py 里的 legacy_join / legacy_split，全仓库不再出现这两个旧符号。"
        "可用 replace_in_files 批量替换。"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_dual.py。", test))

    rows = []
    for name, prompt, test in cases:
        before = bool(al._exec_tool("run_tests", {"path": test}).get("ok"))
        t0 = time.time()
        try:
            d = call(prompt, test)
            attempts = 1
            while not d.get("ok") and attempts < 2:
                attempts += 1
                d = call(prompt, test)
            row = {"case": name, "before_ok": before, "ok": d.get("ok"),
                   "attempts": attempts,
                   "after_ok": d.get("after_ok"),
                   "rolled_back": d.get("rolled_back"),
                   "steps": len(d.get("steps") or []),
                   "elapsed_s": round(time.time() - t0, 1),
                   "answer": str(d.get("answer") or "")[:400]}
        except Exception as exc:
            row = {"case": name, "before_ok": before, "ok": False,
                   "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)

    passed = sum(1 for r in rows if r.get("ok"))
    out = {"schema": "dgtf.multifile_refactor.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "repo": "psf/requests v2.32.3", "n": len(rows),
           "pass": passed, "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "multi_file_refactor_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
