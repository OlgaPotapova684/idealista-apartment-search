#!/usr/bin/env python3
"""
Обработка выгрузки Idealista:
- Основная таблица с рейтингом по локации + столбец "почему такая оценка" (рус.).
- Отдельная таблица: только дома новой постройки, без нижнего этажа.

Критерии «новый фонд» (таблица новостроек):
  • Прямые: new building, nuevo edificio, obra nueva, new construction,
    primera ocupación, год постройки 20xx, new development.
  • Закрытая территория (как MasterQuart): recinto cerrado, urbanización privada.
  • Качество/свежий ремонт: suelo radiante, domótica, estrenar.
  • Спорт в ЖК (признак современного комплекса): gimnasio, pádel, padel.
  • Паркинг/гараж, trastero.
  • Энергоэффективность A/B/C — признак новостройки или капремонта; E/F/G — старый фонд (в отборе не исключаем, но в описании часто видно).
  • Нижний и первый этаж отфильтровываются (остаются только 2-й и выше).
"""

import csv
import html
import os
import re

# Путь к выгрузке (можно передать аргументом)
DEFAULT_CSV = "/Users/olgapotapova/Desktop/idealista.csv"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# База развёрнутых отзывов по районам (по критериям из my_profile)
# Сарагоса — здесь; Барселона, Валенсия, Аликанте, Ла-Корунья, Малага — в area_reviews_data.py
AREA_DETAILED_REVIEWS = {
    "residencial paraiso": """Этот адрес — отличный выбор, который почти идеально соответствует твоим критериям. Residencial Paraíso — это один из самых престижных и узнаваемых жилых комплексов в центре Сарагосы.

**Вот детальный разбор по твоим пунктам:**

**1. Район и безопасность**
- **Безопасность:** Улица Paseo Sagasta и прилегающий комплекс Residencial Paraíso считаются одними из самых безопасных и статусных в городе. Сарагоса в целом имеет очень низкий уровень преступности, а этот район — «тихая гавань» для состоятельных жителей и профессионалов.
- **Атмосфера:** Как интроверту, тебе понравится, что комплекс закрытый и довольно спокойный, несмотря на центральное расположение.

**2. Инфраструктура (магазины и ТЦ)**
- **Супермаркеты:** Прямо в самом комплексе или в 1–2 минутах ходьбы есть крупные супермаркеты (например, Mercadona или El Corte Inglés).
- **Торговые центры:** Ты будешь жить в главном торговом узле города. В шаговой доступности — флагманский универмаг El Corte Inglés (Sagasta) и множество бутиков на соседних улицах (San Ignacio de Loyola, Isaac Peral).

**3. Состояние жилья и тип застройки**
- **Тип застройки:** Residencial Paraíso — это современный по меркам центра Сарагосы комплекс (построен в конце XX века, но поддерживается в отличном состоянии). Это не типичный «ветхий старый фонд», а качественное жильё с консьержами, лифтами и часто подземным паркингом.
- **Состояние:** Квартиры здесь обычно просторные и светлые. Поскольку ты цифровой кочевник, важно, что в этом районе нет проблем с высокоскоростным интернетом.

**4. Природа и парки**
- **Парк:** Совсем рядом (около 10 минут пешком) находится Parque Grande José Antonio Labordeta — самый большой и красивый парк города, идеально подходящий для прогулок в одиночестве.

**На что обратить внимание:**
- **Этажность:** В комплексе много высотных зданий, так что найти вариант выше первого этажа (как ты и хочешь) будет легко.
- **Шум:** Хотя район элитный, Paseo Sagasta — оживлённая улица. Выбирай окна, выходящие во внутренний двор комплекса, чтобы сохранить тишину для работы.

Residencial Paraíso по уровню комфорта и инфраструктуры очень напоминает MasterQuart в Подгорице, но с более выраженным историческим и статусным контекстом Испании.""",
    "paseo sagasta": None,
}

try:
    from area_reviews_data import get_all_reviews, get_all_suggested_scores
    AREA_DETAILED_REVIEWS.update(get_all_reviews())
    AREA_SUGGESTED_SCORES = get_all_suggested_scores()
except ImportError:
    AREA_SUGGESTED_SCORES = {}

# Сарагоса: рекомендуемые оценки по разбору (совпадают с развёрнутым разбором)
AREA_SUGGESTED_SCORES["residencial paraiso"] = 9
AREA_SUGGESTED_SCORES["paseo sagasta"] = 9


def get_detailed_review(address, link, floor, summary):
    """Возвращает развёрнутый разбор по критериям пользователя или краткую заглушку."""
    a = (address or "").lower()
    for key, text in AREA_DETAILED_REVIEWS.items():
        if key in a and text:
            return text
    return (
        "Развёрнутого разбора по этому адресу пока нет. "
        "Оценка локации в таблице дана по общим признакам (связь с центром, тип района). "
        "Можешь добавить описание района в базу AREA_DETAILED_REVIEWS в process_idealista.py."
    )


def get_suggested_location_score(address):
    """Если адрес совпадает с районом из базы разборов — возвращаем рекомендуемую оценку (1–10), иначе None."""
    a = (address or "").lower()
    for key, score in AREA_SUGGESTED_SCORES.items():
        if key in a:
            return score
    return None


def parse_idealista_csv(path):
    """Парсит CSV с многострочными полями."""
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        current = None
        for raw in r:
            if len(raw) >= 2 and raw[0].strip().startswith(("Flat ", "Studio ", "Penthouse ")):
                if current is not None:
                    rows.append(current)
                current = raw
            elif current is not None and raw:
                current[-1] = (current[-1] if len(current) > 0 else "") + "\n" + (raw[-1] if raw else "")
        if current is not None:
            rows.append(current)
    while rows and len(rows[0]) < 8:
        rows[0].append("")
    return header, rows


def is_ground_or_first_floor(floor_text, desc):
    """Исключаем нижний и первый этаж — смотрим только 2-й и выше."""
    t = ((floor_text or "") + " " + (desc or "")).lower()
    # Нижний этаж
    if (
        "ground floor" in t or "street-level" in t or "street level" in t
        or "planta baja" in t or "bajo" in t or "semi-basement" in t
    ):
        return True
    # Первый этаж (1st floor, planta primera)
    if "1st floor" in t or "first floor" in t or "planta primera" in t or "1ª planta" in t or "1a planta" in t:
        return True
    # Цифра 1 в контексте этажа: "floor 1", "planta 1 " (но не 10, 11, 12…)
    if re.search(r"\b(floor|planta|piso)\s*1\b", t) or re.search(r"\b1\s*(st|er|ª|a)\s*floor", t):
        return True
    return False


def is_new_build(title, desc, tags, detail_1="", detail_2="", detail_3=""):
    """
    Признаки новой постройки (не просто ремонт).
    Учитываются: прямые формулировки про здание + паркинг/гараж (часто только в новом фонде).
    Проверяются также колонки с деталями (item-detail), где на Idealista может быть паркинг.
    """
    t = (
        (title or "") + " " + (desc or "") + " " + (tags or "")
        + " " + (detail_1 or "") + " " + (detail_2 or "") + " " + (detail_3 or "")
    ).lower()
    # Прямые признаки новостройки
    if "new building" in t or "nuevo edificio" in t or "en edificio nuevo" in t:
        return True
    if "new construction" in t or "nueva construcción" in t or "obra nueva" in t:
        return True
    if "first occupancy" in t or "primera ocupación" in t:
        return True
    if re.search(r"built 20\d{2}|construido 20\d{2}|from 20\d{2}", t):
        return True
    if "new development" in t or "promoción de obra nueva" in t:
        return True
    # Закрытая территория (как MasterQuart)
    if "recinto cerrado" in t or "urbanización privada" in t or "urbanizacion privada" in t:
        return True
    # Признаки качественного/свежего жилья
    if "suelo radiante" in t or "domótica" in t or "domotica" in t or "estrenar" in t:
        return True
    # Спорт в ЖК — почти всегда современный комплекс
    if "gimnasio" in t or "pádel" in t or "padel" in t:
        return True
    # Энергоэффективность A, B или C — новостройка или капремонт (E/F/G — старый фонд, в отборе не используем)
    if re.search(r"certificado\s+energ[eé]tico\s*[abc]\b", t):
        return True
    if re.search(r"(clase|letra)\s*[abc]\b", t):
        return True
    if re.search(r"energy\s*(efficiency)?\s*(class)?\s*[abc]\b", t) or re.search(r"rating\s*[abc]\b", t):
        return True
    # Паркинг/гараж — в испанском рынке чаще в новом фонде
    if any(
        x in t
        for x in (
            "parking",
            "garage",
            "garaje",
            "plaza de garaje",
            "parking space",
            "garage space",
            "garage included",
            "con garaje",
            "con parking",
            "incluye garaje",
            "trastero",  # кладовая — часто в новостройках
        )
    ):
        return True
    return False


def score_location(title, desc, tags):
    t = (title + " " + desc + " " + tags).lower()
    score = 6
    if "botànic" in t or "botanic" in t or "jardín" in t or "park" in t or "viveros" in t or "green" in t:
        score += 1
    if "tranquil" in t or "quiet" in t or "calm" in t or "tranquilo" in t or "quiet area" in t:
        score += 1
    if "all services" in t or "well connected" in t or "well-connected" in t or "metro" in t or "bus" in t:
        score += 0.5
    if "en corts" in t or "patraix" in t or "morvedre" in t or "la raiosa" in t or "benicalap" in t or "el botànic" in t or "trinitat" in t or "mont-olivet" in t or "aiora" in t or "camins" in t or "la fontsanta" in t:
        score += 0.5
    if "malvarrosa" in t or "playa" in t:
        score += 0.5
    if "el mercat" in t or "central market" in t or "plaza del ayuntamiento" in t or "heart of the city" in t or "sant francesc" in t or "la seu" in t or "la xerea" in t:
        score -= 1
    if "student" in t or "erasmus" in t or "l'amistat" in t:
        score -= 1
    if "els orriols" in t or "orriols" in t:
        score -= 0.5
    return max(1, min(10, round(score)))


def location_reason_ru(title, desc, tags, score):
    """Краткое резюме на русском: почему такая оценка локации."""
    t = (title + " " + desc + " " + tags).lower()
    reasons = []
    if score >= 8:
        if "botànic" in t or "botanic" in t:
            reasons.append("район у ботанического сада, зелень и спокойствие")
        elif "fontsanta" in t or "la fontsanta" in t:
            reasons.append("спокойный жилой район, тихая зона, сервисы и транспорт рядом")
        elif "morvedre" in t:
            reasons.append("жилой район с хорошей связью и инфраструктурой")
        elif "trinitat" in t:
            reasons.append("спокойный район, хорошая транспортная доступность")
        else:
            reasons.append("хороший жилой район, связь и сервисы")
    elif score >= 7:
        if "benicalap" in t:
            reasons.append("практичный район Benicalap, хорошо связан с городом")
        elif "en corts" in t:
            reasons.append("район En Corts с сервисами и транспортом")
        elif "malvarrosa" in t or "playa" in t:
            reasons.append("близко к пляжу и университету, хороший транспорт")
        else:
            reasons.append("удобный район, есть связь с центром")
    elif score >= 6:
        if "el mercat" in t or "heart" in t or "center" in t:
            reasons.append("центр города, всё рядом, но оживлённо и шумнее")
        elif "student" in t or "erasmus" in t or "l'amistat" in t:
            reasons.append("студенческий район, оживлённо; удобная связь с центром")
        else:
            reasons.append("нормальная связь с центром, район средний по спокойствию")
    else:
        reasons.append("очень центр или шумный район, для спокойной жизни не идеально")
    return " ".join(reasons)


def long_short(tags, desc):
    t = (tags + " " + desc).lower()
    if "short-term" in t or "temporary rental" in t or "seasonal" in t or "monthly rental" in t or "minimum 3 months" in t or "max 5 months" in t:
        return "Краткосрочная"
    return "Долгосрочная"


def transport_note(title, desc):
    t = (title + " " + desc).lower()
    if "heart" in t or "center" in t or "centro" in t or "el mercat" in t or "plaza del ayuntamiento" in t:
        return "В центре, пешком"
    if "metro" in t or "bus" in t or "well connected" in t:
        return "Метро/автобус 10–20 мин"
    return "Общественный транспорт 10–25 мин"


def short_summary(title, d1, d2, floor, desc, tags):
    desc_short = (desc[:120] + "…") if len(desc) > 120 else desc
    return " | ".join(filter(None, [d1, d2, floor, tags, desc_short.replace("\n", " ")[:80]]))


def run(csv_path=None, output_name=None):
    """
    output_name: база имён файлов (например salamanka_1003) → salamanka_1003.csv, salamanka_1003_new_build.csv и т.д.
    """
    csv_path = csv_path or DEFAULT_CSV
    out_base = (output_name or "idealista_ranked").strip()
    header, rows = parse_idealista_csv(csv_path)

    base = "https://www.idealista.com"
    all_ads = []
    for r in rows:
        while len(r) < 8:
            r.append("")
        title = (r[0] or "").strip()
        link = (r[1] or "").strip()
        price = (r[2] or "").strip()
        d1, d2, d3 = (r[3] or "").strip(), (r[4] or "").strip(), (r[5] or "").strip()
        desc = (r[6] or "").strip()
        tags = (r[7] or "").strip()
        if is_ground_or_first_floor(d3, desc):
            continue
        detailed_review = get_detailed_review(title, link, d3, short_summary(title, d1, d2, d3, desc, tags))
        suggested_score = get_suggested_location_score(title)
        if suggested_score is not None:
            score = suggested_score
            reason_ru = "По развёрнутому разбору района (см. колонку «Разбор»)."
        else:
            score = score_location(title, desc, tags)
            reason_ru = location_reason_ru(title, desc, tags, score)
        all_ads.append({
            "link": link,
            "address": title,
            "location_score": score,
            "location_reason_ru": reason_ru,
            "разбор": detailed_review,
            "floor": d3,
            "long_short": long_short(tags, desc),
            "transport": transport_note(title, desc),
            "summary": short_summary(title, d1, d2, d3, desc, tags),
            "new_build": is_new_build(title, desc, tags, d1, d2, d3),
        })

    all_ads.sort(key=lambda x: -x["location_score"])

    # Основная таблица (развёрнутый разбор встроен в таблицу)
    main_fields = ["link", "address", "location_score", "location_reason_ru", "разбор", "floor", "long_short", "transport", "summary"]
    main_path = os.path.join(OUT_DIR, out_base + ".csv")
    with open(main_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=main_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(all_ads)
    print("Основная таблица:", main_path)

    # Таблица новостроек (без нижнего/первого этажа — уже отфильтровано выше)
    new_build_ads = [a for a in all_ads if a["new_build"]]
    new_build_path = os.path.join(OUT_DIR, out_base + "_new_build.csv")
    with open(new_build_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=main_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(new_build_ads)
    print("Новостройки:", new_build_path, "— записей:", len(new_build_ads))

    # HTML обеих таблиц
    def write_html(ads, out_name, title):
        path_html = os.path.join(OUT_DIR, out_name)
        thead = "<tr>" + "".join(("<th>%s</th>" % html.escape(h) for h in main_fields)) + "</tr>"
        trs = []
        if not ads:
            trs.append('<tr><td colspan="%d">В этой выгрузке нет объявлений в домах новой постройки.</td></tr>' % len(main_fields))
        else:
            for row in ads:
                cells = []
                for i, k in enumerate(main_fields):
                    val = row.get(k, "")
                    esc = html.escape(str(val))
                    if k == "link" and val.startswith("http"):
                        cells.append('<td><a href="%s" target="_blank" rel="noopener">Открыть</a></td>' % esc)
                    elif k == "разбор":
                        esc_br = esc.replace("\n", "<br>")
                        cells.append('<td style="max-width:420px;max-height:200px;overflow:auto;white-space:pre-wrap;font-size:0.9em">%s</td>' % esc_br)
                    else:
                        cells.append("<td>%s</td>" % esc)
                trs.append("<tr>%s</tr>" % "".join(cells))
        body = """<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title>%s</title>
<style>body{font-family:system-ui,sans-serif;margin:1rem;} table{border-collapse:collapse;width:100%%;} th,td{border:1px solid #ccc;padding:0.4rem 0.5rem;text-align:left;vertical-align:top;} th{background:#f0f0f0;} a{color:#06c;}
td:nth-child(3){text-align:center;}</style>
</head>
<body><h1>%s</h1><table><thead>%s</thead><tbody>%s</tbody></table></body>
</html>""" % (html.escape(title), html.escape(title), thead, "\n".join(trs))
        with open(path_html, "w", encoding="utf-8") as f:
            f.write(body)
        print("HTML:", path_html)

    write_html(all_ads, out_base + ".html", "Idealista — рейтинг по местоположению")
    write_html(new_build_ads, out_base + "_new_build.html", "Idealista — дома новой постройки")

    # Файл с развёрнутыми разборами по твоим критериям (район, безопасность, инфраструктура, парки)
    reviews_path = os.path.join(OUT_DIR, out_base + "_reviews.md")
    with open(reviews_path, "w", encoding="utf-8") as f:
        f.write("# Развёрнутые разборы по адресам\n\n")
        f.write("По критериям из my_profile: безопасность, инфраструктура (ТЦ/супермаркет), состояние жилья, парки.\n\n---\n\n")
        for ad in all_ads:
            addr = ad.get("address", "")
            link = ad.get("link", "")
            floor = ad.get("floor", "")
            summary = ad.get("summary", "")
            review = get_detailed_review(addr, link, floor, summary)
            f.write("## ")
            if link:
                f.write("[%s](%s)\n\n" % (addr.replace("|", " ")[:80], link))
            else:
                f.write(html.escape(addr) + "\n\n")
            f.write("**Этаж:** %s  \n\n" % (floor or "—"))
            f.write("%s\n\n---\n\n" % review)
    print("Развёрнутые отзывы:", reviews_path)

    return all_ads, new_build_ads


if __name__ == "__main__":
    import sys
    csv_path = sys.argv[1] if len(sys.argv) > 1 else None
    output_name = sys.argv[2] if len(sys.argv) > 2 else None
    run(csv_path, output_name)
