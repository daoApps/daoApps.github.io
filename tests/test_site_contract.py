"""道用（daoApps）站点契约测试。

校验五件事：
1. 组织主页的仓库清单与分组计数正确（14 个仓库 / 5 类用法）；
2. 结伴子站的页面与六条公约内容齐备；
3. `conf.py` 的「版本身份证」构建期守卫真的会拦截未标注版本的引文
   （防止守卫写成永不触发的装饰品）；
4. 页脚合规声明只挂在 /jieban/ 下，不上组织主页；
5. 控件配色纪律——按钮锁死链接四态，正文链接规则不声明 `color`
   （色值统一由 token 提供）并以 `:not()` 绕开控件，表面色 token 遵循主题语义
   （`on-background` 是表面、`on-surface` 是文字）；
6. 侧栏开关的行为绑定——主题渲染两份同名开关而脚本只认 DOM 中第一个（被隐去的
   那份），可见的那份必须由 `dao.js` 补绑，否则宽屏点不动、窄屏唤不出抽屉；
7. 行为脚本的执行时机——`dao.js` 由 Sphinx 注入 `<head>`，必须等 DOM 就绪再取节点，
   否则选择器全部落空且不报错（开关点了没反应、淡入类也挂不上）；
8. 站内搜索可用性——中文分词依赖 jieba 必须列入构建依赖，且 `language_data.js`
   的词干器引用必须指向真实存在的全局名（Sphinx 拼错会让搜索整个打不开）。
9. RTD 构建契约——配置指向 `doc/` 源与 pyproject.toml 的 docs 组，且 Read the Docs
   平台语言必须为中文：RTD 用 `-D language=<平台语言>` 覆盖 conf.py，
   平台留在默认英文会让中文分词静默失效（构建不报错，只是搜不到）。
10. 发布通道切换——左侧栏底部的切换按钮由 `_static/switcher.json` 驱动；
   清单须覆盖双通道且条目合法，`json_url` 必须是相对路径（绝对 URL 会让
   pydata 在构建期发 HTTP 请求，读不到即 warning，本站 `-W` 下直接构建失败）。

运行（需含 Sphinx 依赖的 Python 环境，本项目为 py314）：

    pytest tests
"""

import ast
import importlib.util
import json
import re
import sys
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DOC_DIR = REPO_ROOT / "doc"
JIEBAN_DIR = DOC_DIR / "jieban"
CSS_FILE = DOC_DIR / "_static" / "dao.css"
JS_FILE = DOC_DIR / "_static" / "dao.js"

CHANNEL_SLUGS = ("zhizu", "hengyu", "zhihe", "yuduo")

# 组织主页收录的 14 个仓库（唯一事实来源为 daoApps/daoNexus 的 src/data/apps.ts，
# 本页为超集：apps.ts 只覆盖前端的 9 个应用，支付与链路、系统与基座另计）。
ORG_REPOS = (
    "forum",
    "xinyu",
    "growth-tracker",
    "habit-tracker",
    "moodflow",
    "time-capsule",
    "qrcode-studio",
    "monad-agentic-payment",
    "agentic-payment",
    "daoPayment",
    "daoApps",
    "daoNexus",
    "config-center",
    "oauth-admin",
)

ORG_GROUPS = ("社区交流", "效率工具", "实用工具", "支付与链路", "系统与基座")


def _load_conf():
    """直接加载 conf.py，以便对构建期守卫做真实调用。"""
    spec = importlib.util.spec_from_file_location("dao_conf", DOC_DIR / "conf.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["dao_conf"] = module
    spec.loader.exec_module(module)
    return module


# -- 组织主页 --------------------------------------------------------------


def test_org_home_exists():
    assert (DOC_DIR / "index.md").is_file()


def test_org_home_lists_fourteen_repos():
    """条目仓库取自卡片的 `:link:` 目标（卡片已由 {grid-item-card} 生成）。

    首屏 CTA 也链到 daoNexus，但它走的是正文 Markdown 链接、不带 `:link:` 选项，
    因此不会混进这里的清单——去重逻辑仍然按「重复出现不等于多收录一个仓库」写。
    """
    text = (DOC_DIR / "index.md").read_text(encoding="utf-8")
    hrefs = re.findall(r"^:link: https://github\.com/daoApps/([\w.-]+)$", text, flags=re.M)
    listed = [h for h in dict.fromkeys(hrefs) if h != "dao-research-assistant"]
    assert len(listed) == 14, f"组织主页应收录 14 个仓库，实为 {len(listed)}"
    for repo in ORG_REPOS:
        assert repo in listed, f"组织主页缺少仓库：{repo}"


def test_org_home_five_groups_with_matching_counts():
    """分组、计数、卡片三者自洽（分组/计数/和=14）。

    卡片改由 `{grid-item-card}` 指令生成、分组包裹层改用 `.g-<slug>` 供 `--accent`，
    断言随之从改造前的 HTML 字面量（`class="group"` / `class="card"`）换成新习语；
    守护的语义没变，仍是「五组、计数与卡片数一致」。
    """
    text = (DOC_DIR / "index.md").read_text(encoding="utf-8")
    assert len(re.findall(r'<div class="group g-', text)) == 5, "组织主页应有 5 类用法分组"
    for group in ORG_GROUPS:
        assert f"<h3>{group}</h3>" in text, f"组织主页缺少分组：{group}"

    counts = [int(n) for n in re.findall(r'class="count">(\d+)<', text)]
    assert counts == [2, 3, 2, 3, 4], f"分组计数与清单不符：{counts}"
    assert sum(counts) == 14
    assert len(re.findall(r"::\{grid-item-card\}", text)) == 14, "组织主页卡片数应为 14"


def test_org_home_links_to_jieban_subsite():
    text = (DOC_DIR / "index.md").read_text(encoding="utf-8")
    assert 'href="jieban/"' in text, "组织主页缺少结伴子站入口"


def test_org_home_in_site_toctree():
    """子站必须在站点导航树里，否则从任一页都回不到 /jieban/。"""
    text = (DOC_DIR / "index.md").read_text(encoding="utf-8")
    assert "\njieban/index\n" in text


# -- 结伴子站 --------------------------------------------------------------


def test_jieban_pages_exist():
    assert (JIEBAN_DIR / "index.md").is_file()
    assert (JIEBAN_DIR / "origin.md").is_file()
    assert (JIEBAN_DIR / "covenant.md").is_file()


def test_four_channels_present():
    text = (JIEBAN_DIR / "index.md").read_text(encoding="utf-8")
    for channel in ("知足", "恒与", "知和", "愈多"):
        assert channel in text


def test_four_channel_colors_defined():
    css = CSS_FILE.read_text(encoding="utf-8")
    for token in ("--zhizu", "--hengyu", "--zhihe", "--yuduo"):
        assert token in css


def _css_flat() -> str:
    """把样式表压成单行，便于按选择器做断言（多行选择器列表会被折行）。"""
    return re.sub(r"\s+", " ", CSS_FILE.read_text(encoding="utf-8"))


def test_buttons_lock_all_link_states():
    """按钮必须显式声明 :link/:visited/:visited:hover/:active。

    主题有两条会反噬控件配色的规则：
      `a:active,a:visited{color:var(--pst-color-link)}`     → (0,1,1)
      `a:visited:hover{color:var(--pst-color-link-hover)}`  → (0,2,1)
    前者高于 `.jb-btn-primary` 的 (0,1,0)，后者高于 `:hover` 的 (0,2,0)。
    两个状态都真实踩过坑：先是「深底色 + 朱砂红字」，补了 :visited 之后
    又漏掉 :visited:hover，导致已访问按钮悬停时文字不变白、朱砂底压深朱砂字。
    """
    css = _css_flat()
    for base in (
        ".jb-btn-primary",
        ".jb-btn-ghost",
        "article.bd-article .org-home .cta .btn-primary",
        "article.bd-article .org-home .cta .btn-ghost",
    ):
        for state in (":link", ":visited", ":visited:hover", ":active"):
            assert f"{base}{state}" in css, f"{base}{state} 未声明，链接态会反噬控件配色"


def test_surface_tokens_follow_theme_semantics():
    """`--pst-color-X` 是表面色，`--pst-color-on-X` 才是其上的文字色。

    主题默认 `--pst-color-on-background:#fff`（浅色主题）——变量名里的 “on”
    指的是「叠在页面背景之上的那张面」，而不是「背景之上的文字」。主题把
    `kbd`、`.bd-content .sd-card-body`、`.admonition`、`.bd-header`、表格斑马纹
    的 `background-color` 统统绑在它上面；一旦按字面赋成深墨，这些控件会成片变黑。
    实测踩坑：四频道卡片的卡体被刷成黑底，卡面文字直接不可读（`.jb-card` 的
    `background !important` 只盖住了卡片外壳，盖不住卡体）。

    这条断言守护根因，而不是禁止某个变量出现——之前 kbd 冒黑方块时打的是
    「kbd 不许用该变量」的治标补丁，结果同类黑块又从卡片、告示块上冒出来。
    """
    css = _css_flat()
    assert "--pst-color-on-background: var(--card)" in css, (
        "--pst-color-on-background 必须赋表面色；赋成 --ink 会让卡片体、kbd、"
        "告示块、表格斑马纹整体变黑"
    )
    assert "--pst-color-on-surface: var(--ink)" in css, (
        "--pst-color-on-surface 才是表面之上的文字色，不应与表面色混用"
    )


def test_prose_link_rules_do_not_capture_controls():
    """正文链接规则不得声明 color，且必须用 :not() 绕开控件按钮。

    色值已由 token 统一提供（主题基础规则 `a{color:var(--pst-color-link)}` →
    --cinnabar，`a:hover` → --cinnabar-deep），正文规则再声明一次就是纯冗余；
    而 `article.bd-article a` 带类型选择器 article，特异性 (0,2,1) 会压过所有
    单类组件规则 (0,2,0)——按钮前景色被抢（渲染出「朱砂底 + 深朱砂字」），
    卡片内链接的频道色也被盖成朱砂。此前两头都在打补丁（给按钮堆特异性、给正文
    规则加 :not()），删掉冗余 color 才是根治：组件配色按各自特异性自然各归其位。
    """
    css = re.sub(r"/\*.*?\*/", "", _css_flat(), flags=re.S)
    checked = 0
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        for sel in selectors.split(","):
            sel = sel.strip()
            if not sel.startswith("article.bd-article a"):
                continue
            checked += 1
            assert not re.search(r"(?<![\w-])color\s*:", body), (
                f"正文链接规则声明了 color，会以 (0,2,1) 压制组件配色：{sel}"
            )
            assert ":not(.jb-btn)" in sel, f"正文链接规则未排除控件按钮：{sel}"
            assert ":not(.btn)" in sel, f"正文链接规则未排除通用按钮：{sel}"
    assert checked >= 1, "未找到正文链接规则，断言形同虚设"


def test_visible_sidebar_toggles_get_bound():
    """可见的侧栏开关必须由 dao.js 补上行为。

    主题把两侧开关各渲染两份：`header.bd-header` 里一份（被主题自己的样式隐去，
    因为 book 主题把开关搬到了正文栏）、`.bd-header-article` 里一份（用户实际看到的）。
    两套主题脚本都用 `querySelector(".primary-toggle")` 只认 DOM 里第一个，也就是被
    隐去的那份——于是可见开关点不动：宽屏不折叠、窄屏不出抽屉，控制台还一片安静。
    这条缺陷无法在样式层断言，只能在行为层守护。
    """
    js = re.sub(r"/\*.*?\*/", "", JS_FILE.read_text(encoding="utf-8"), flags=re.S)
    assert "header.bd-header ." in js and ".bd-header-article ." in js, (
        "dao.js 未定位主题渲染的两份侧栏开关，可见开关会没有行为"
    )
    assert re.search(r"\bhidden\.click\(\)", js), (
        "dao.js 未把可见开关的点击转发给主题已绑定的节点"
    )
    for kind in ("primary", "secondary"):
        assert f'"{kind}"' in js, f"dao.js 未处理 {kind} 侧栏开关"


def test_behavior_script_waits_for_dom():
    """dao.js 在 <head> 里同步执行，取节点必须等 DOM 就绪，否则静默空跑。

    Sphinx 把 `html_js_files` 注入到 `<head>`（产物里在 `<meta name="viewport">`
    之前），且不带 defer：脚本执行时 `<body>` 尚未开始解析。此时 `querySelector`
    一律返回空——侧栏开关的绑定会走 `if (!hidden || !shown) return;` 短路；滚动淡入
    的 `querySelectorAll` 得到空集，连 `.jb-reveal` 类都不会挂上。两处都**不报错**，
    浏览器控制台一片干净，只有「点了没反应」「没有入场动效」这种哑症状。

    这条断言守护的是执行时机，而不是某个函数名：文件里的取节点动作必须都在函数
    体内（即挂在 DOM 就绪闸门下），且顶层不得再有裸跑的 IIFE。
    """
    js = re.sub(r"/\*.*?\*/", "", JS_FILE.read_text(encoding="utf-8"), flags=re.S)
    assert "DOMContentLoaded" in js, "dao.js 未等 DOM 就绪，取节点会全部落空"

    gated = len(re.findall(r"domReady\(function", js))
    assert gated >= 2, f"dao.js 只有 {gated} 个入口挂在就绪闸门下，滚动淡入与开关绑定都要挂"

    depths, depth = [], 0
    for i, ch in enumerate(js):
        if js.startswith("document.querySelector", i):
            depths.append(depth)
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
    assert depths and all(d > 0 for d in depths), (
        f"dao.js 存在裸在顶层执行的 querySelector（花括号深度 {depths}）——"
        "脚本在 <head> 里跑，取到的必是空集"
    )


def test_scroll_reveal_covers_org_home_cards():
    """组织主页卡片换了生成方式，滚动淡入的选择器必须跟着换。

    卡片从 `<a class="card">` 改成 sphinx-design 的 `{grid-item-card}`（DOM 上是
    `.sd-card`），而 dao.js 的 REVEAL_SEL 里写的是 `.org-home .card`。选择器落空
    不会报错：那 14 张卡照常可见、照常可点，只是**不再淡入**——一类哑失效。
    这条断言把「换了元素忘了动效」变成机器可拦截的约束。
    """
    home = (DOC_DIR / "index.md").read_text(encoding="utf-8")
    assert ":::{grid-item-card}" in home, "卡片未由指令生成，本断言的前提变了"
    js = re.sub(r"/\*.*?\*/", "", JS_FILE.read_text(encoding="utf-8"), flags=re.S)
    assert '".org-home .sd-card"' in js, (
        "dao.js 的淡入选择器未覆盖组织主页卡片的新类名 .sd-card，14 张卡会失去入场动效"
    )


def test_search_dependencies_include_jieba():
    """中文分词依赖必须列入构建依赖，否则中文内容静默不进索引。

    SearchChinese 把切词交给 jieba，未安装时 `cut_for_search` 返回空集：中文页面
    一个字都进不了 searchindex.js，构建期不报任何错，只是搜不到。依赖文件与 CI 安装
    步骤同源，锁住这里就锁住了 CI。
    """
    config_path = REPO_ROOT / "pyproject.toml"
    assert config_path.is_file(), "缺少统一依赖入口 pyproject.toml"
    config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    assert "jieba>=0.42" in config["dependency-groups"]["docs"], (
        "docs 组未列入 jieba，中文内容不会进入搜索索引"
    )


def test_dependency_groups_preserve_site_requirements():
    """迁移只改变依赖声明方式，不丢失或降低已有依赖下限。"""
    config_path = REPO_ROOT / "pyproject.toml"
    assert config_path.is_file(), "缺少统一依赖入口 pyproject.toml"
    config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    groups = config["dependency-groups"]
    assert set(groups["docs"]) == {
        "sphinx>=8.2",
        "myst-parser>=5.1",
        "sphinx-book-theme>=1.1",
        "sphinx-copybutton>=0.5",
        "sphinx-design>=0.6",
        "sphinxcontrib-mermaid>=1.0",
        "jieba>=0.42",
    }
    assert groups["test"] == ["pytest>=8.0"]
    assert groups["dev"] == [{"include-group": "docs"}, {"include-group": "test"}]
    assert not (REPO_ROOT / "requirements.txt").exists(), "旧依赖入口不应继续维护"


def test_pages_installs_dependency_groups():
    """两个 CI job 使用相同依赖源，缓存随该源变化。"""
    text = (REPO_ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    assert 'python -m pip install --group docs --group test' in text
    assert re.search(r"^\s+python -m pip install --group docs\s*$", text, re.M)
    assert text.count('python -m pip install "pip>=25.1"') == 2
    assert text.count("cache-dependency-path: pyproject.toml") == 2
    assert "hashFiles('doc/conf.py', 'pyproject.toml'," in text
    assert "requirements.txt" not in text


def test_python_sources_do_not_use_future_annotations():
    """项目使用现代 Python 注解语义，不引入 PEP 563 延迟字符串注解。"""
    for directory in (DOC_DIR, REPO_ROOT / "tests"):
        for path in directory.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            assert not any(
                isinstance(node, ast.ImportFrom)
                and node.module == "__future__"
                and any(alias.name == "annotations" for alias in node.names)
                for node in ast.walk(tree)
            ), f"{path.relative_to(REPO_ROOT)} 使用了 future annotations"


def test_search_stemmer_reference_is_valid():
    """`language_data.js` 里的 Stemmer 必须「有定义，且引用不落空」。

    Sphinx 生成该文件时按 language_name 拼全局名：中文站是 'Chinese' → 拼出
    `Stemmer = ChineseStemmer;`，而词干器文件里定义的是 EnglishStemmer。引用落空后
    window.Stemmer 为 undefined，searchtools.js 的 `new Stemmer()` 随即抛错——
    每页控制台报错，搜索框彻底打不开。conf.py 按词干器文件名推导真实名字改正这一行。

    ⚠️ 这条断言只在 Sphinx **真的**走 rawcode 分支时才成立，而这是分版本的：
    Sphinx 给不给 zh 设 js_stemmer_rawcode 并不一致（8.2.3 的 zh 就没设，继承基类
    的空串；只有 da/de/es/fi/fr/hu/it/nl/no/pt/ro/ru/sv/tr 设了）。rawcode 为空时
    get_js_stemmer_code 走 js_stemmer_code 分支，Stemmer 由那段代码自己定义，压根
    不产生引用行——搜索本来就是好的。这时若仍按「引用行叫什么」判定，就会把健康
    的版本判成坏的（曾经在本地 8.2.3 上误报，挡住 CI 的 gates job）。
    """
    from types import SimpleNamespace

    from sphinx.search.zh import SearchChinese

    conf = _load_conf()
    lang = SearchChinese({})
    code = conf.IndexBuilder.get_js_stemmer_code(SimpleNamespace(lang=lang))
    assigned = re.findall(r"(?:window\.)?Stemmer\s*=\s*(\w+Stemmer);", code)

    if not lang.js_stemmer_rawcode:
        # 未走 rawcode 分支：不该出现引用行，且 Stemmer 必须由该段代码自己定义。
        assert not assigned, f"未设 rawcode 时不该出现词干器引用行：{assigned}"
        assert re.search(r"\b(?:var\s+)?Stemmer\s*=\s*function|\bfunction\s+Stemmer\b", code), (
            "language_data.js 未定义 Stemmer，客户端搜索会抛 ReferenceError"
        )
        return

    expected = conf._derive_stemmer_global(lang.js_stemmer_rawcode)
    assert assigned == [expected], f"词干器引用名不对：{assigned}"
    for name in assigned:
        assert re.search(rf"\b{name}\s*=", code), (
            f"language_data.js 引用了未定义的 {name}，客户端搜索会抛 ReferenceError"
        )


def test_stemmer_patch_rewrites_mismatched_global_name():
    """补丁本身必须能把拼错的名字改回真名——不依赖当前 Sphinx 是否给 zh 设 rawcode。

    上一条在 rawcode 为空的 Sphinx 上走不到补丁分支，等于没验证补丁。这里直接拿
    conf.py 自己的正则与推导函数跑一次改写，保证「真出问题那天」补丁接得住。
    """
    conf = _load_conf()

    assert conf._derive_stemmer_global("english-stemmer.js") == "EnglishStemmer"
    assert conf._derive_stemmer_global("dutch_porter-stemmer.js") == "DutchPorterStemmer"

    broken = "var EnglishStemmer = function () {};\nStemmer = ChineseStemmer;\n"
    expected = conf._derive_stemmer_global("english-stemmer.js")
    fixed = conf._STEMMER_GLOBAL.sub(f"window.Stemmer = {expected};", broken)

    assert re.findall(r"(?:window\.)?Stemmer\s*=\s*(\w+Stemmer);", fixed) == [expected]
    assert re.search(rf"\b{expected}\s*=", fixed), f"改写后引用了未定义的 {expected}"


def test_stemmer_patch_is_wired_into_index_builder():
    """补丁必须真的接到 IndexBuilder 上（用一个自带 rawcode 的语言走通补丁分支）。"""
    from types import SimpleNamespace

    from sphinx.search.de import SearchGerman

    conf = _load_conf()
    lang = SearchGerman({})
    if not lang.js_stemmer_rawcode:
        pytest.skip("当前 Sphinx 版本未给 de 设 js_stemmer_rawcode")
    code = conf.IndexBuilder.get_js_stemmer_code(SimpleNamespace(lang=lang))
    expected = conf._derive_stemmer_global(lang.js_stemmer_rawcode)
    assigned = re.findall(r"(?:window\.)?Stemmer\s*=\s*(\w+Stemmer);", code)
    assert assigned == [expected], f"词干器引用名不对：{assigned}"
    assert re.search(rf"\b{expected}\s*=", code), f"引用了未定义的 {expected}"


def test_six_covenant_items_present():
    text = (JIEBAN_DIR / "covenant.md").read_text(encoding="utf-8")
    for item in (
        "真实",
        "善意",
        "不评判",
        "频道隔离 · 零收费导流",
        "隐私默认保护",
        "好好生活",
    ):
        assert item in text


def test_channel_pages_exist():
    for slug in CHANNEL_SLUGS:
        assert (JIEBAN_DIR / "channels" / f"{slug}.md").is_file()


def test_channel_pages_in_toctree():
    toc = (JIEBAN_DIR / "channels" / "index.md").read_text(encoding="utf-8")
    for slug in CHANNEL_SLUGS:
        assert f"\n{slug}\n" in toc


def test_channels_reachable_from_home():
    assert "channels/index" in (JIEBAN_DIR / "index.md").read_text(encoding="utf-8")


def test_no_pending_placeholder_left():
    """所有页面占位都应已填实，首页导航不应残留「待补」。"""
    for path in (JIEBAN_DIR / "index.md", JIEBAN_DIR / "origin.md",
                 JIEBAN_DIR / "covenant.md", JIEBAN_DIR / "channels" / "index.md",
                 JIEBAN_DIR / "jiaoyu.md"):
        text = path.read_text(encoding="utf-8")
        assert "（待补）" not in text, f"{path.name} 仍有未填内容"
        assert "TODO" not in text, f"{path.name} 仍有未填内容"


def test_top_pages_in_home_toctree():
    text = (JIEBAN_DIR / "index.md").read_text(encoding="utf-8")
    for page in ("origin", "covenant", "jiaoyu", "channels/index"):
        assert f"\n{page}\n" in text


# -- 家庭教育专题页 ---------------------------------------------------------


def test_family_education_page_exists():
    assert (JIEBAN_DIR / "jiaoyu.md").is_file()


def test_family_education_reachable_from_home_and_zhihe():
    """专题页必须可从三个入口抵达：首页、频道索引、知和频道页。

    僵尸页（无入口）等于没做——它既不会出现在导航里，也没人会找到。
    """
    home = (JIEBAN_DIR / "index.md").read_text(encoding="utf-8")
    assert "jiaoyu.md" in home, "首页未链接家庭教育专题页"

    channels = (JIEBAN_DIR / "channels" / "index.md").read_text(encoding="utf-8")
    assert "../jiaoyu.md" in channels, "频道索引未提及家庭教育专题页"

    zhihe = (JIEBAN_DIR / "channels" / "zhihe.md").read_text(encoding="utf-8")
    assert "../jiaoyu.md" in zhihe, "知和频道页未链接家庭教育专题页"


def test_family_education_is_not_a_fifth_channel():
    """专题页不是第五间屋子，也不对应任何群——四频道结构不得被撑破。

    结伴的「四词连读」是全站主张：多出一间带群的屋子，就等于多出一项业务。
    因此专题页须自我声明「不是第五间屋子、也没有对应的群」。
    """
    text = (JIEBAN_DIR / "jiaoyu.md").read_text(encoding="utf-8")
    assert "不是第五间屋子" in text, "专题页未声明自己不是第五个频道"
    assert "没有对应的群" in text, "专题页未声明自己没有对应的群"


def test_family_education_has_three_sections():
    """三块内容（亲子沟通 / 学习习惯 / 成长阶段）都要在。"""
    text = (JIEBAN_DIR / "jiaoyu.md").read_text(encoding="utf-8")
    for section in ("壹 · 亲子关系与沟通", "贰 · 学习习惯与自律", "叁 · 成长阶段与边界"):
        assert section in text, f"家庭教育页缺少小节：{section}"


def test_family_education_keeps_site_discipline():
    """专题页继承结伴站纪律：不诊断、不评判、不带货、不承诺、不碰孩子隐私。"""
    text = (JIEBAN_DIR / "jiaoyu.md").read_text(encoding="utf-8")
    for promise in ("不做个案诊断", "不评判", "不推荐、不带货", "不承诺结果", "不碰孩子的隐私"):
        assert promise in text, f"家庭教育页缺少边界声明：{promise}"
    assert "不设表单" in text, "家庭教育页未声明不设表单"


def test_internal_group_nicknames_not_on_site():
    """内部群昵称不上站点（含禁用词「变现」，以及官方机构误认风险）。"""
    forbidden = ("感恩小队", "民政局小分队", "玩转 AI 变现", "玩转AI变现")
    for md in DOC_DIR.glob("**/*.md"):
        text = md.read_text(encoding="utf-8")
        for name in forbidden:
            assert name not in text, f"{md.name} 出现内部群昵称：{name}"


def test_jieban_keeps_no_form_or_popup():
    """结伴站一期公开承诺「不设表单、不收集信息」——源码里不得有表单与弹窗标记。"""
    for md in JIEBAN_DIR.glob("**/*.md"):
        text = md.read_text(encoding="utf-8").lower()
        assert "<form" not in text, f"{md.name} 出现表单"
        assert "modal" not in text, f"{md.name} 出现弹窗标记"


# -- Read the Docs 构建契约 -------------------------------------------------


def test_readthedocs_config_points_at_site_source():
    """RTD 配置必须显式指向 doc/conf.py 并安装统一 docs 依赖组。

    RTD / Sphinx 只默认探测仓库根的 `conf.py` 与 `docs/`；本站源目录是 `doc/`
    （单数），不写死路径会被判成「无配置」，构建不产出任何东西。
    """
    text = (REPO_ROOT / ".readthedocs.yml").read_text(encoding="utf-8")
    assert "configuration: doc/conf.py" in text, "RTD 未指向 doc/conf.py"
    assert "pre_install:" in text, "RTD 未配置依赖安装步骤"
    assert 'python -m pip install "pip>=25.1"' in text, "RTD 的 pip 必须支持 --group"
    assert "python -m pip install --group docs" in text, "RTD 未安装本站 docs 组"
    assert "requirements.txt" not in text, "RTD 仍在使用旧依赖入口"
    assert re.search(r"fail_on_warning:\s*true", text), (
        "RTD 未开启 fail_on_warning，平台构建会比 CI 宽松——`-W` 是本站死守的硬约束"
    )


def test_rtd_language_guard_accepts_chinese_platform_code(monkeypatch):
    """平台侧 `zh-cn`（RTD 的简体中文码）与其内部映射结果同为 Sphinx 的 zh_CN。"""
    conf = _load_conf()
    monkeypatch.setenv("READTHEDOCS_LANGUAGE", "zh-cn")
    conf._check_rtd_language(None, None)  # 不抛异常即通过


def test_rtd_language_guard_accepts_legacy_platform_code(monkeypatch):
    """平台侧留旧码 `zh_CN` 也放行——归一化后与 conf.py 等价。"""
    conf = _load_conf()
    monkeypatch.setenv("READTHEDOCS_LANGUAGE", "zh_CN")
    conf._check_rtd_language(None, None)


def test_rtd_language_guard_rejects_non_chinese_platform_language(monkeypatch):
    """平台语言留在默认英文 = 中文分词静默失效，必须在构建期拦下。

    实测 `-D language=en` 全程无告警，`fail_on_warning` 拦不住这类哑失效，
    只能由本守卫兜底。
    """
    conf = _load_conf()
    monkeypatch.setenv("READTHEDOCS_LANGUAGE", "en")
    with pytest.raises(RuntimeError, match="Simplified Chinese"):
        conf._check_rtd_language(None, None)


def test_rtd_language_guard_is_inert_outside_rtd(monkeypatch):
    """本地与 GitHub Actions 构建不带 READTHEDOCS_LANGUAGE，守卫必须放行。"""
    conf = _load_conf()
    monkeypatch.delenv("READTHEDOCS_LANGUAGE", raising=False)
    conf._check_rtd_language(None, None)


def test_rtd_language_guard_is_wired_into_setup():
    """守卫必须真的挂到 `config-inited` 上，否则写了个永不触发的装饰品。"""
    conf = _load_conf()
    events: list[tuple[str, str]] = []

    class _App:
        def connect(self, event, handler):
            events.append((event, handler.__name__))

    conf.setup(_App())
    assert ("config-inited", "_check_rtd_language") in events


# -- 发布通道切换（GitHub Pages ↔ Read the Docs） --------------------------


def _switcher_entries() -> list[dict[str, str]]:
    return json.loads((DOC_DIR / "_static" / "switcher.json").read_text(encoding="utf-8"))


def test_switcher_manifest_is_wellformed():
    """每个条目都要有 url / version / name，缺一个 pydata 就会在构建期 warning。

    name 也一并断言：按钮上显示的正是它（pydata 前端 `btn.innerText = entry.name`），
    缺了会退化成显示 version 值，读者看到 "gh-pages" 这种内部代号。
    """
    entries = _switcher_entries()
    assert entries, "切换清单为空，按钮没有任何可跳转的通道"
    for entry in entries:
        assert entry.get("url"), f"条目缺少 url：{entry}"
        assert entry.get("version"), f"条目缺少 version：{entry}"
        assert entry.get("name"), f"条目缺少 name（按钮正文取的就是它）：{entry}"


def test_switcher_covers_both_channels():
    """两条通道都要在清单里，且基址各指一域、以 / 结尾。

    pydata 前端把目标地址拼成 `entry.url + 当前页路径`（pydata-sphinx-theme.js
    `populateVersionSwitcher`），基址漏掉结尾的 `/` 会拼出
    `https://daoapps.github.iojieban/index.html` 这种坏 URL。

    域名是 RTD 上的**既成事实**，不是可以随手填的占位：RTD 的 slug 由仓库名
    `daoapps.github.io` 自动派生为 `daoappsgithubio`。曾经按「daoapps」写入，
    实测打开是 404 Project not found——改这里之前请先在浏览器确认可达。

    RTD 侧平台 URL versioning scheme 是 Single version without translations，
    所以基址就是根域、不带 `/zh-cn/latest/` 路径段；带上旧前缀会让「基址 + 当前页
    路径」拼出 404。scheme 切回多版本方案时必须同步把路径前缀补回来。
    """
    by_version = {e["version"]: e for e in _switcher_entries()}
    assert set(by_version) == {"gh-pages", "rtd"}, f"清单未覆盖双通道：{set(by_version)}"
    assert by_version["gh-pages"]["url"] == "https://daoapps.github.io/"
    assert by_version["rtd"]["url"] == "https://daoappsgithubio.readthedocs.io/", (
        "RTD 基址必须是不带语言/版本路径段的根域（单版本无翻译 scheme）"
    )
    for entry in by_version.values():
        assert entry["url"].endswith("/"), f"基址未以 / 结尾，会拼出坏 URL：{entry['url']}"


def test_switcher_json_url_is_relative():
    """数据源必须走相对路径读本地文件。

    换成 http(s) 绝对 URL 后，pydata 会在构建期对它发 requests.get 校验，读不到
    即 warning——本站 -W（RTD 侧 fail_on_warning）会让构建直接失败；且首次部署前
    该文件还不存在，必然形成自举死锁。相对路径则改为读 app.srcdir 下的本地文件。
    """
    url = _load_conf().html_theme_options["switcher"]["json_url"]
    assert not url.startswith(("http://", "https://")), f"不能是绝对 URL：{url}"
    assert (DOC_DIR / url).is_file(), f"相对路径未指向真实文件：{url}"


def test_version_match_follows_build_channel(monkeypatch):
    """同一份 HTML 部署到两条通道，只有构建期环境变量能区分该高亮谁。"""
    monkeypatch.setenv("READTHEDOCS", "True")
    assert _load_conf().html_theme_options["switcher"]["version_match"] == "rtd"

    monkeypatch.delenv("READTHEDOCS", raising=False)
    conf = _load_conf()
    assert conf.html_theme_options["switcher"]["version_match"] == conf._CHANNEL_GH_PAGES


def test_version_match_names_a_manifest_entry():
    """version_match 必须落在清单里，否则按钮找不到当前通道、显示不出名字。"""
    conf = _load_conf()
    versions = {e["version"] for e in _switcher_entries()}
    assert conf.html_theme_options["switcher"]["version_match"] in versions, (
        f"version_match={conf.html_theme_options['switcher']['version_match']!r} 不在清单 {versions} 中"
    )


def test_version_switcher_mounted_in_sidebar_end():
    """按钮必须真挂进侧栏底部。

    主题默认的 `primary_sidebar_end` 是 `["sidebar-ethical-ads"]`，不覆盖它按钮
    根本不会渲染；而覆盖时要把伦理广告位显式带上，免得顺手砍掉 RTD 侧的既有行为。
    """
    end = _load_conf().html_theme_options["primary_sidebar_end"]
    assert "version-switcher" in end, "未把 version-switcher 挂进 primary_sidebar_end"
    assert "sidebar-ethical-ads" in end, "覆盖 primary_sidebar_end 时丢了伦理广告位"


# -- 构建期守卫：版本身份证 ------------------------------------------------


def test_version_guard_accepts_current_pages():
    _load_conf()._check_version_labels(None, None)


def test_version_guard_rejects_unlabelled_quote(tmp_path, monkeypatch):
    conf = _load_conf()
    monkeypatch.setattr(conf, "DOC_DIR", tmp_path)
    (tmp_path / "bad.md").write_text("既以予人矣，己愈多。", encoding="utf-8")
    with pytest.raises(RuntimeError, match="帛书乙本"):
        conf._check_version_labels(None, None)


def test_version_guard_tolerates_emphasis_markers(tmp_path, monkeypatch):
    """版本名被加粗排版包裹（帛书**乙本**）不应被误判为缺标注。"""
    conf = _load_conf()
    monkeypatch.setattr(conf, "DOC_DIR", tmp_path)
    (tmp_path / "ok.md").write_text(
        "帛书**乙本**《老子》：「既以予人矣，己愈多。」", encoding="utf-8"
    )
    conf._check_version_labels(None, None)


def test_version_guard_rejects_unlabelled_jia_ben_quote(tmp_path, monkeypatch):
    conf = _load_conf()
    monkeypatch.setattr(conf, "DOC_DIR", tmp_path)
    (tmp_path / "bad.md").write_text("和曰常，知和曰明。", encoding="utf-8")
    with pytest.raises(RuntimeError, match="帛书甲本"):
        conf._check_version_labels(None, None)


# -- 页脚分层 --------------------------------------------------------------


def _footer_for(pagename: str) -> str:
    conf = _load_conf()
    context: dict[str, object] = {}
    conf._inject_footer(None, pagename, None, context, None)
    return str(context["theme_extra_footer"])


def test_footer_has_org_links_on_every_page():
    for pagename in ("index", "jieban/index"):
        footer = _footer_for(pagename)
        assert "github.com/daoApps" in footer
        assert 'href="/jieban/"' in footer


def test_compliance_line_only_on_jieban_pages():
    """合规声明属于结伴站，不能出现在组织主页上。"""
    assert "婚恋中介" not in _footer_for("index")
    assert "婚恋中介" in _footer_for("jieban/index")
    assert "婚恋中介" in _footer_for("jieban/covenant")
