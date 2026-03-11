#!/usr/bin/env python3
"""
Скрипт для сбора объявлений об аренде с idealista.com по вашему поисковому URL.
Сохраняет результат в CSV и HTML — можно сортировать, фильтровать и открывать только нужные ссылки.
"""

import argparse
import csv
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

# Заголовки как у обычного браузера — снижают шанс блокировки
SESSION_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

# Пауза между запросами страниц (секунды) — не делайте слишком маленькой
DELAY_BETWEEN_PAGES = 2


def normalize_url(base: str, path: str) -> str:
    """Собрать полный URL объявления."""
    if path.startswith("http"):
        return path
    return urljoin(base, path)


def parse_search_page(html: str, base_url: str) -> list[dict]:
    """
    Парсит одну страницу результатов поиска idealista.
    Возвращает список объявлений с полями: title, link, price, details, description.
    """
    soup = BeautifulSoup(html, "lxml")
    results = []

    # Карточки объявлений: article с классом item (рекламные блоки помечены иначе)
    items = soup.select("article.item")
    if not items:
        # Альтернативные селекторы на случай смены вёрстки
        items = soup.select("div[data-adid]") or soup.select("article[class*='item']")

    for item in items:
        # Пропускаем рекламные блоки
        if item.select_one(".adv_txt, [class*='ad-'], [class*='advertisement']"):
            continue

        link_el = item.select_one("a.item-link, a[href*='/inmueble/']")
        if not link_el:
            continue

        href = link_el.get("href") or ""
        link = normalize_url(base_url, href)

        title_el = item.select_one(".item-link [title], a[href*='/inmueble/'] [title], .item-title")
        title = (title_el.get("title") if title_el and hasattr(title_el, "get") else None) or (
            title_el.get_text(strip=True) if title_el else ""
        )
        if not title and link_el.get("title"):
            title = link_el["title"]

        price_el = item.select_one(".item-price, [class*='item-price'] span, span[class*='price']")
        price_raw = price_el.get_text(strip=True) if price_el else ""
        price = ""
        if price_raw:
            digits = re.sub(r"[^\d]", "", price_raw)
            if digits:
                price = price_raw.strip()

        # Доп. характеристики: комнаты, м², этаж и т.д.
        detail_els = item.select(".item-detail-char span, [class*='item-detail'] span")
        details = " | ".join(d.get_text(strip=True) for d in detail_els if d.get_text(strip=True))

        desc_el = item.select_one(".item-description p, [class*='item-description']")
        description = (desc_el.get_text(strip=True)[:200] if desc_el else "").replace("\n", " ")

        results.append({
            "title": title or "",
            "link": link,
            "price": price,
            "details": details,
            "description": description,
        })

    return results


def get_total_pages(html: str) -> int:
    """Оценивает количество страниц по тексту вида 'X homes' / 'X viviendas'."""
    soup = BeautifulSoup(html, "lxml")
    # Заголовок с числом результатов
    h1 = soup.select_one("h1#h1-container, h1[class*='search-title']")
    if not h1:
        return 1
    text = h1.get_text()
    match = re.search(r"[\d,.\s]+", text)
    if not match:
        return 1
    total_str = match.group(0).replace(",", "").replace(" ", "").replace(".", "")
    try:
        total = int(total_str)
        return min(max(1, (total + 29) // 30), 60)  # 30 объявлений на страницу, макс 60 страниц
    except ValueError:
        return 1


def scrape_search(
    search_url: str,
    max_pages: int = 5,
    delay: float = DELAY_BETWEEN_PAGES,
    session: requests.Session | None = None,
) -> list[dict]:
    """
    Собирает объявления с поиска idealista по URL.
    search_url — полный URL страницы поиска (со всеми вашими фильтрами).
    max_pages — сколько страниц результатов скачать (по 30 объявлений).
    """
    session = session or requests.Session()
    session.headers.update(SESSION_HEADERS)

    parsed = urlparse(search_url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    # Убираем пагинацию из URL, если есть
    path = parsed.path.rstrip("/")
    if re.search(r"pagina-\d+", path):
        path = re.sub(r"/pagina-\d+\.htm$", "", path) or path
    first_url = f"{base}{path}" if path.startswith("/") else urljoin(base, path)
    if not first_url.endswith("/"):
        first_url += "/"

    all_ads = []
    try:
        r = session.get(first_url, timeout=15)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"Ошибка загрузки страницы: {e}", file=sys.stderr)
        if getattr(r, "status_code", None) == 403:
            print("Сайт вернул 403 — возможна блокировка. Попробуйте позже или используйте VPN.", file=sys.stderr)
        return []

    page1_ads = parse_search_page(r.text, base)
    all_ads.extend(page1_ads)
    total_pages = get_total_pages(r.text)
    pages_to_fetch = min(max_pages, total_pages)

    for page_num in range(2, pages_to_fetch + 1):
        time.sleep(delay)
        page_url = f"{first_url}pagina-{page_num}.htm"
        try:
            r = session.get(page_url, timeout=15)
            r.raise_for_status()
        except requests.RequestException as e:
            print(f"Страница {page_num}: {e}", file=sys.stderr)
            continue
        ads = parse_search_page(r.text, base)
        all_ads.extend(ads)
        print(f"Страница {page_num}/{pages_to_fetch}, всего объявлений: {len(all_ads)}")

    return all_ads


def save_csv(ads: list[dict], path: str) -> None:
    """Сохраняет объявления в CSV."""
    if not ads:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["title", "link", "price", "details", "description"])
        w.writeheader()
        w.writerows(ads)
    print(f"CSV сохранён: {path}")


def save_html_report(ads: list[dict], path: str) -> None:
    """Сохраняет HTML-отчёт с таблицей и кликабельными ссылками."""
    rows = []
    for a in ads:
        rows.append(
            f"""
            <tr>
                <td><a href="{a['link']}" target="_blank" rel="noopener">Открыть</a></td>
                <td>{a['price']}</td>
                <td>{a['details']}</td>
                <td title="{a['description'][:300]}">{a['title'][:80]}</td>
            </tr>
            """
        )
    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <title>Idealista — результаты поиска</title>
    <style>
        body {{ font-family: system-ui, sans-serif; margin: 1rem; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 0.5rem 0.75rem; text-align: left; }}
        th {{ background: #f5f5f5; }}
        a {{ color: #0066cc; }}
    </style>
</head>
<body>
    <h1>Найдено объявлений: {len(ads)}</h1>
    <table>
        <thead><tr><th>Ссылка</th><th>Цена</th><th>Детали</th><th>Название</th></tr></thead>
        <tbody>
            {"".join(rows)}
        </tbody>
    </table>
</body>
</html>
"""
    Path(path).write_text(html, encoding="utf-8")
    print(f"HTML-отчёт сохранён: {path}")


def main():
    parser = argparse.ArgumentParser(
        description="Сбор объявлений с idealista.com по URL поиска. Результат: CSV + HTML."
    )
    parser.add_argument(
        "url",
        nargs="?",
        help="URL страницы поиска idealista (со всеми фильтрами). Пример: https://www.idealista.com/en/alquiler-viviendas/barcelona/",
    )
    parser.add_argument(
        "-p", "--pages",
        type=int,
        default=5,
        help="Сколько страниц результатов скачать (по 30 объявлений). По умолчанию 5.",
    )
    parser.add_argument(
        "-o", "--output",
        default="idealista_results",
        help="Базовое имя файлов (без расширения). По умолчанию idealista_results.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DELAY_BETWEEN_PAGES,
        help=f"Пауза между запросами в секундах. По умолчанию {DELAY_BETWEEN_PAGES}.",
    )
    args = parser.parse_args()

    if not args.url:
        print("Укажите URL поиска idealista.", file=sys.stderr)
        print("Пример: python idealista_scraper.py 'https://www.idealista.com/en/alquiler-viviendas/barcelona/'")
        sys.exit(1)

    ads = scrape_search(args.url, max_pages=args.pages, delay=args.delay)
    if not ads:
        print("Объявлений не найдено. Проверьте URL и что сайт доступен.", file=sys.stderr)
        sys.exit(1)

    base = Path(args.output)
    save_csv(ads, str(base.with_suffix(".csv")))
    save_html_report(ads, str(base.with_suffix(".html")))
    print(f"Готово. Откройте {base.with_suffix('.html')} в браузере для удобного просмотра и перехода по ссылкам.")


if __name__ == "__main__":
    main()
