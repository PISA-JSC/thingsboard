#!/usr/bin/env python3
"""
Apply PISA branding to a ThingsBoard ui-ngx folder (server repo or Edge repo, version 4.3.x).

  python3 apply_branding.py ../../ui-ngx                     # ThingsBoard server UI
  python3 apply_branding.py ~/Documents/work/thingsboard-edge/ui-ngx --edge

Safe to run many times (idempotent). Prints what it changed and warns when a pattern
is not found (e.g. after an upstream upgrade), so nothing is changed silently.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent

# Original ThingsBoard value -> PISA value
COLORS_CONSTANTS = [
    ("$tb-primary-color: #305680;", "$tb-primary-color: #3f5c00; // PISA"),
    ("$tb-secondary-color: #527dad;", "$tb-secondary-color: #5a7d1a; // PISA"),
    ("$tb-hue3-color: #a7c1de;", "$tb-hue3-color: #c8d9a3; // PISA"),
    ("$tb-dark-primary-color: #9fa8da;", "$tb-dark-primary-color: #a9c46e; // PISA"),
    ("$tb-primary-color-light: #7986cb;", "$tb-primary-color-light: #7f9c45; // PISA"),
]
PALETTE_THEME = [  # indigo palette entries in theme.scss -> PISA green shades
    ("50: #e8eaf6,", "50: #eef3e3,"), ("100: #c5cae9,", "100: #d5e2b8,"), ("200: #9fa8da,", "200: #b9cd8a,"),
    ("300: #7986cb,", "300: #93b356,"), ("400: #5c6bc0,", "400: #5f8020,"), ("700: #303f9f,", "700: #354e00,"),
    ("800: #283593,", "800: #2b4000,"), ("900: #1a237e,", "900: #1c2a00,"), ("A200: #536dfe,", "A200: #8fbf2a,"),
    ("A400: #3d5afe,", "A400: #76a812,"), ("A700: #304ffe,", "A700: #5e8a00,"),
]

# ThingsBoard Edge re-declares its own blue colours at the top of theme.scss
COLORS_EDGE_THEME = [
    ("$tb-primary-color: #2260a7;", "$tb-primary-color: #3f5c00; // PISA"),
    ("$tb-secondary-color: #4c81bd;", "$tb-secondary-color: #5a7d1a; // PISA"),
    ("$tb-hue3-color: #98bee7;", "$tb-hue3-color: #c8d9a3; // PISA"),
    ("$tb-dark-primary-color: #9aa6e8;", "$tb-dark-primary-color: #a9c46e; // PISA"),
]

changed, warnings = [], []


def patch(path: Path, pairs, label=None, required=True):
    if not path.exists():
        warnings.append(f"không có file {path}")
        return
    text = original = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old in text:
            text = text.replace(old, new)
        elif new not in text and required:
            warnings.append(f"{path.name}: không tìm thấy '{old[:60]}'")
    if text != original:
        path.write_text(text, encoding="utf-8")
        changed.append(label or str(path))


PLACEHOLDER = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")
ICU_VAR = re.compile(r"\{\s*(\w+)\s*,\s*plural\s*,")


def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flatten(v, prefix + k + "."))
        else:
            out[prefix + k] = v
    return out


def apply_vietnamese(src: Path, default_vi: bool):
    """Build assets/locale/locale.constant-vi_VN.json from i18n/vi_VN.tsv, keyed on this repo's en_US file.
    Untranslated keys are left out, so ThingsBoard falls back to English for them."""
    locale_dir = src / "assets" / "locale"
    en_path = locale_dir / "locale.constant-en_US.json"
    en = flatten(json.loads(en_path.read_text(encoding="utf-8")))

    vi_flat, skipped = {}, []
    for line in (KIT / "i18n" / "vi_VN.tsv").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        key, raw = line.split("\t", 1)
        value = json.loads(raw)
        if key not in en and key != "language.locales.vi_VN":
            continue  # key does not exist in this ThingsBoard version
        if key in en:
            src_text = str(en[key])
            if set(PLACEHOLDER.findall(src_text)) != set(PLACEHOLDER.findall(value)) or \
               set(ICU_VAR.findall(src_text)) != set(ICU_VAR.findall(value)):
                skipped.append(key)
                continue
        vi_flat[key] = value

    nested = {}
    for key, value in vi_flat.items():
        node = nested
        parts = key.split(".")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
            if not isinstance(node, dict):
                break
        else:
            node[parts[-1]] = value
    target = locale_dir / "locale.constant-vi_VN.json"
    text = json.dumps(nested, ensure_ascii=False, indent=4) + "\n"
    if not target.exists() or target.read_text(encoding="utf-8") != text:
        target.write_text(text, encoding="utf-8")
        changed.append(f"tiếng Việt: {len(vi_flat)}/{len(en)} chuỗi (phần còn lại hiện tiếng Anh)")
    for k in skipped:
        warnings.append(f"bỏ qua bản dịch '{k}' vì sai placeholder so với tiếng Anh")

    # "Tiếng Việt" in the language picker of the English UI
    t = en_path.read_text(encoding="utf-8")
    if '"vi_VN"' not in t:
        m = re.search(r'("language":\s*\{[^{}]*?"locales":\s*\{\n)(\s*)', t)
        if m:
            t = t[:m.end(1)] + f'{m.group(2)}"vi_VN": "Tiếng Việt",\n' + t[m.end(1):]
            en_path.write_text(t, encoding="utf-8")
            changed.append("thêm 'Tiếng Việt' vào danh sách ngôn ngữ")
        else:
            warnings.append("không tìm thấy language.locales trong en_US")

    # Vietnamese by default when the user has not chosen a language (instead of the browser language)
    if default_vi:
        patch(src / "app/core/settings/settings.utils.ts",
              [("    targetLang = translate.getBrowserCultureLang();",
                "    targetLang = 'vi_VN'; // PISA: Vietnamese by default")],
              "mặc định giao diện tiếng Việt")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ui_ngx", help="path to the ui-ngx folder")
    ap.add_argument("--edge", action="store_true", help="Edge UI: title 'PISA IoT Edge' + EDGE chip")
    ap.add_argument("--app-title", default=None, help="override app title")
    ap.add_argument("--no-default-vi", action="store_true",
                    help="do not make Vietnamese the default language (users can still pick it)")
    args = ap.parse_args()

    ui = Path(args.ui_ngx).expanduser().resolve()
    src = ui / "src"
    if not (src / "theme.scss").exists():
        sys.exit(f"{ui} không phải thư mục ui-ngx của ThingsBoard")
    title = args.app_title or ("PISA IoT Edge" if args.edge else "PISA IoT")

    # 1. logos + favicon
    for name, dest in [("logo_title_white.svg", src / "assets"), ("logo_white.svg", src / "assets"),
                       ("thingsboard.ico", src)]:
        target = dest / name
        if not target.exists() or target.read_bytes() != (KIT / "assets" / name).read_bytes():
            shutil.copyfile(KIT / "assets" / name, target)
            changed.append(f"logo/favicon: {target.relative_to(ui)}")
    # Edge uses its own logo file name
    edge_logo = src / "assets" / "logo_title_white_edge.svg"
    if edge_logo.exists() and edge_logo.read_bytes() != (KIT / "assets" / "logo_title_white.svg").read_bytes():
        shutil.copyfile(KIT / "assets" / "logo_title_white.svg", edge_logo)
        changed.append("logo Edge: src/assets/logo_title_white_edge.svg")

    # 2. colours
    patch(src / "scss" / "constants.scss", COLORS_CONSTANTS, "màu chủ đạo (constants.scss)")
    patch(src / "theme.scss", PALETTE_THEME, "bảng màu (theme.scss)")
    patch(src / "theme.scss", COLORS_EDGE_THEME, "màu riêng của Edge (theme.scss)", required=False)

    # 3. titles
    for env in ("environment.ts", "environment.prod.ts"):
        p = src / "environments" / env
        if p.exists():
            t = p.read_text(encoding="utf-8")
            t2 = re.sub(r"appTitle: '[^']*'", f"appTitle: '{title}'", t)
            if t2 != t:
                p.write_text(t2, encoding="utf-8"); changed.append(f"tiêu đề ứng dụng ({env})")
    p = src / "index.html"
    t = p.read_text(encoding="utf-8")
    t2 = re.sub(r"<title>[^<]*</title>", f"<title>{title}</title>", t, count=1)
    if t2 != t:
        p.write_text(t2, encoding="utf-8"); changed.append("tiêu đề tab (index.html)")

    # 4. remove ThingsBoard links / badges that do not belong in a company product
    patch(src / "app/modules/home/home.component.html",
          [('        <tb-github-badge class="lt-md:!hidden"></tb-github-badge>\n', "")],
          "ẩn nút GitHub Star (home.component.html)")
    patch(src / "app/modules/login/pages/login/login.component.html",
          [('<tb-logo link="https://thingsboard.io" target="_blank" class="login-logo"></tb-logo>',
            '<tb-logo class="login-logo"></tb-logo>')],
          "logo trang đăng nhập không còn link thingsboard.io")
    patch(src / "app/modules/home/components/dashboard-page/dashboard-page.component.html",
          [('<span>Powered by <a href="https://thingsboard.io" target="_blank">ThingsBoard v.{{ thingsboardVersion }}</a></span>',
            f'<span>{title}</span>')],
          "chân trang dashboard", required=False)
    patch(src / "app/modules/home/pages/admin/two-factor-auth-settings.component.ts",
          [("issuerName = [{value: 'ThingsBoard', disabled: true}", f"issuerName = [{{value: '{title}', disabled: true}}")],
          "tên hiển thị trong app xác thực 2 lớp", required=False)

    # 5. global polish stylesheet
    scss = (KIT / "pisa-branding.scss").read_text(encoding="utf-8")
    if args.edge:
        scss = "$pisa-is-edge: true;\n" + scss
    target = src / "scss" / "pisa-branding.scss"
    if not target.exists() or target.read_text(encoding="utf-8") != scss:
        target.write_text(scss, encoding="utf-8"); changed.append("scss/pisa-branding.scss")
    styles = src / "styles.scss"
    t = styles.read_text(encoding="utf-8")
    if "pisa-branding" not in t:
        styles.write_text(t.rstrip("\n") + "\n\n@import './scss/pisa-branding';\n", encoding="utf-8")
        changed.append("styles.scss import pisa-branding")

    # 6. dev proxy target configurable (TB_PROXY_TARGET), default unchanged
    patch(ui / "proxy.conf.js",
          [('const forwardUrl = "http://localhost:8080";',
            'const forwardUrl = process.env.TB_PROXY_TARGET || "http://localhost:8080";'),
           ('const wsForwardUrl = "ws://localhost:8080";',
            'const wsForwardUrl = forwardUrl.replace(/^http/, "ws");')],
          "proxy.conf.js đọc TB_PROXY_TARGET", required=False)

    # 7. Vietnamese UI
    apply_vietnamese(src, default_vi=not args.no_default_vi)

    print(f"PISA branding -> {ui}  ({'Edge' if args.edge else 'Server'}, tiêu đề '{title}')")
    for c in changed:
        print("  ✓", c)
    if not changed:
        print("  (không có gì cần đổi - đã áp dụng từ trước)")
    for w in warnings:
        print("  ⚠", w)


if __name__ == "__main__":
    main()
