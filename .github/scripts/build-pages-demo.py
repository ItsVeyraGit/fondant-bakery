"""Package the public Fondant demo from a private storefront checkout."""

import html
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote

PAGES = ("index.html", "shop.html", "cakes.html", "specials.html", "about.html", "testimonials.html", "contact.html")
SCRIPTS = ("script.js", "shop.js", "search.js", "search-index.js", "feedback.js", "count-down.js", "scroll-position.js", "testimonials-slider.js")
STYLES = ("styles.css", "styles-shop.css", "styles-specials.css")
ASSET = re.compile(r"\bassets/[\w./%&-]+?\.(?:png|jpe?g|webp|gif|svg|ico|woff2?|ttf)(?![\w/])", re.I)
DEMO_PAGE = '''<main class="about-main" id="demo">
        <section class="about-hero">
          <h1>نسخهٔ نمایشی فوندانت</h1>
          <p>محصولات و مجموعه‌های فصلی را مرور کنید، جزئیات هر محصول را ببینید و یک سبد خرید نمونه بسازید.</p>
          <p>سبد خرید نمونه در همین مرورگر ذخیره می‌شود.</p>
          <a href="shop.html" class="shop-btn">مشاهدهٔ فروشگاه</a>
        </section>
      </main>'''


def require_change(text, old, new):
    if old not in text:
        raise ValueError(f"Expected a demo conversion target for {old!r}")
    return text.replace(old, new)


def demo_page(name, text):
    text = re.sub(r'\s*<script src="user-auth\.js" defer></script>', '', text)
    text = text.replace("Fondantalert2@11", "sweetalert2@11")
    text = re.sub(r'<a href="login\.html" class="auth-btn">.*?</a>', '<a href="contact.html#demo" class="auth-btn">راهنمای دمو</a>', text)
    text = re.sub(r'(?<=href=")[\w-]*(?:checkout|signup|password|profile|settings|orders|cart)\.html(?=")', 'contact.html#demo', text)
    if name == "index.html":
        marker = '<div class="text-box">'
        text = require_change(text, marker, marker + '\n          <p class="pages-demo-label">نسخهٔ نمایشی</p>')
    if name == "contact.html":
        text, sections = re.subn(r'<main class="contact-main">.*?</main>', DEMO_PAGE, text, count=1, flags=re.S)
        if sections != 1:
            raise ValueError("The contact page layout changed")
        text = re.sub(r'\s*<script\b(?=[^>]*\bsrc="(?:contact\.js|https://unpkg\.com/leaflet[^"\n]+)")[^>]*></script>', '', text)
        text = re.sub(r'\s*<link\b(?=[^>]*\bhref="https://unpkg\.com/leaflet[^"\n]+")[^>]*>', '', text)
    return text


def demo_script(text):
    text = require_change(text, '<a href="checkout.html" class="cart-action-btn cart-action-btn--primary">تسویه حساب</a>', '<span class="pages-cart-note">سبد خرید نمونه در این مرورگر ذخیره می‌شود.</span>')
    text = require_change(text, 'account.dataset.mobileLabel = "حساب";', 'account.dataset.mobileLabel = "راهنما";')
    return require_change(text, 'account.setAttribute("aria-label", "ورود یا عضویت");', 'account.setAttribute("aria-label", "راهنمای نسخهٔ نمایشی");')


def copy_asset(source, output, asset, by_name):
    if ".." in asset.parts:
        raise ValueError(f"Invalid local asset path: {asset}")
    original = by_name.get(asset.as_posix().casefold())
    if original is None:
        return False
    if not original.resolve().is_relative_to(source) or original.is_symlink():
        raise ValueError(f"Invalid local asset file: {asset}")
    target = output / asset
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(original, target)
    return True


def build(source, output):
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Build into an empty output folder")

    files = {}
    for name in (*PAGES, *SCRIPTS, *STYLES):
        file = source / name
        if file.is_symlink():
            raise ValueError(f"Unexpected link in the storefront: {name}")
        text = file.read_text(encoding="utf-8-sig")
        if name in PAGES:
            text = demo_page(name, text)
        if name == "script.js":
            text = demo_script(text)
        if name == "styles.css":
            text += "\n.pages-demo-label, .pages-cart-note { font-size: .9rem; font-weight: 600; }\n"
        files[name] = text
        (output / name).write_text(text, encoding="utf-8")

    by_name = {path.relative_to(source).as_posix().casefold(): path for path in (source / "assets").rglob("*") if path.is_file()}
    requested = {Path(unquote(html.unescape(asset))) for text in files.values() for asset in ASSET.findall(text)}
    missing = {asset for asset in sorted(requested) if not copy_asset(source, output, asset, by_name)}
    required = {
        Path(unquote(html.unescape(asset)))
        for name in PAGES
        for asset in re.findall(r'\b(?:src|href)="(assets/[^"\n]+)"', files[name])
    }
    if required & missing:
        raise ValueError(f"Missing page assets: {sorted(map(str, required & missing))}")
    (output / ".nojekyll").touch()
    print(f"Built {len(PAGES)} public demo pages and {len(requested - missing)} referenced assets")


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
