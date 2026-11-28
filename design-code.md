# Дизайн-код Changellenge для B2B HR-дашборда

Снято 28.11.2026 с живого сайта [changellenge.com](https://changellenge.com/), страниц `/for-students/`, `/vacancy/` и `/vacancy/junior-ai-product-manager/`, плюс официального UI-kit:

- `https://changellenge.com/local/templates/new/assets/css/ui-kit/tokens.css`
- `ui-kit/font.css`, `buttons.css`, `tags.css`, `chips.css`, `cards.css`, `tables.css`, `progress.css`
- шрифт: `/local/templates/new/assets/fonts/Factor-A/stylesheet.css`
- главная: `.../main-page-ai/new-main.css`
- студенты: `.../news.list/students/styles.css`
- меню/футер: `.../content/templates/menu/style.css`, `footer/style.css`

Все hex и размеры ниже — из CSS/HTML. Если значение не из UI-kit tokens, это помечено. Ничего не подобрано «на глаз», кроме палитры графиков (там явно разделены брендовые и подобранные).

Для вёрстки дашборда используй `changellenge-tokens.css` и шаблон `dashboard-sample.html`.

---

## 1. Палитра

### Светлая тема (основная для продукта и дашборда)

Берётся из `:root, [data-theme="light"]` в `ui-kit/tokens.css`.

| Токен | Hex | Где используется |
|---|---|---|
| `--bg-brand-base` / `--text-brand` / `--stroke-brand` / `--icon-brand` | `#BD0C1E` | Кнопки «Перейти», primary-кнопки, акцентные обводки тегов, прогресс `_brand`, ссылки в ответах Жени |
| `--bg-brand-on_click` / `--text-brand-on_click` | `#900513` | Hover/active красной кнопки |
| `--bg-brand-disabled` | `#A3A3A3` | Disabled primary |
| `--text-black` / `--text-primary-inverse` | `#121217` | Основной текст, логотип в шапке, hover красной кнопки на `/for-students/` |
| `--text-primary` / `--text-primary-on-color` | `#FFFFFF` | Текст на красной кнопке и на тёмном фоне |
| `--text-secondary` / `--icon-secondary` | `#626262` | Подписи, KPI-лейблы, плейсхолдеры поиска |
| `--text-tertiary` / `--icon-tertiary` / `--bg-components-light` | `#9D9D9D` | Второстепенные подписи, зарплата в ui-kit карточках |
| `--bg-primary` / `--bg-white` / `--bg-component-primary` | `#FFFFFF` | Фон карточек, кнопок secondary, тегов |
| `--bg-secondary` / `--bg-component-secondary` / `--stroke-primary` | `#F2F2F2` | Фон страницы продукта, шапка таблицы, обводка карточек/тегов/кнопок, трек прогресса |
| `--bg-secondary-grey` / `--stroke-grey` | `#E7E7E7` | Более тёмный серый (клик secondary, обводка) |
| `--bg-success` / `--text-success` | `#F7FDF9` / `#00A02D` | Чип успеха |
| `--bg-green` / `--green-on_click` | `#03C73A` / `#008A27` | Яркий зелёный акцент (токен есть, на публичных страницах почти не встретился) |
| `--bg-yellow` / `--text-yellow` | `#FFFBF3` / `#FFAE00` | Чип предупреждения |
| `--bg-error` / `--text-error` / `--stroke-error` | `#FFF9F9` / `#FF453A` | Чип ошибки |
| `--content-emphasis` | `#374151` | Токен «прочего» акцента (в UI-kit есть, как заливка почти не используется) |

Тени из tokens.css:

- `--shadow-base-light`: `0 0 8px rgba(157, 157, 157, 0.2)`
- `--shadow-base-dark`: `0 0 30px rgba(0, 0, 0, 0.42)`
- `--shadow-base-red`: `0 0 8px rgba(189, 12, 30, 0.24)`
- `--shadow-base-blue`: `0 0 15px 0 rgba(108, 179, 204, 0.502)` → внутри синий `#6CB3CC`

### Тёмная тема UI-kit (`[data-theme="dark"]`)

Фон страницы `#010101`, поверхности `#121217` / `#1A1A23`, обводка `#2F2F2F`, вторичный текст `#9D9D9D`. Бренд `#BD0C1E` не меняется. Для B2B-дашборда лучше светлая тема (как ЛК, вакансии, `/for-students/`).

### Цвета с сайта, которых нет в `tokens.css`

| Hex | Где найден | Комментарий |
|---|---|---|
| `#F8F8F8` | футер (`.main-footer`), фон блоков ЛК на `/for-students/` | Мягче, чем `--bg-secondary` `#F2F2F2` |
| `#0B0B0B` | фон главной (`.nmp`) | Чуть светлее тёмного токена `#010101` |
| `#131313` | hero и KPI-статы на главной (`.nmp-hero`, `.nmp-stat`) | |
| `#191919` | фон пилюль на тёмных карточках вакансий | |
| `#2F2F2F` | обводка тёмных карточек на главной | Совпадает с `--stroke-primary` тёмной темы |
| `#AEAEB2` | «Привет» в hero главной | |
| `#AAB4B6` | зарплата на тёмной карточке; копирайт футера; hover логотипа | |
| `#CDCDCF` | обводка legacy-кнопки `.btn-second` | Нет в tokens |
| `#B2B2B2` | текст disabled legacy-кнопок; мета на `.main-card` | |
| `#27272C` | цвет текста `.page` в `styles.css` | Legacy, почти `#121217` |
| `#19202C` | цвет ссылок `.page .link` | Legacy |
| `rgba(0, 79, 107, 0.40)` | тень поисковой строки на главной | Голубой `#004F6B` только в тени |

---

## 2. Типографика

**Фирменный шрифт: Factor A** (`font-family: "Factor A", sans-serif`).

Начертания с сайта (`/local/templates/new/assets/fonts/Factor-A/stylesheet.css`): 300 Light, 400 Regular, 500 Medium, 700 Bold, 800 Extrabold, 900 Black. Курсива нет.

Шрифт коммерческий, на Google Fonts его нет. Для тестового (и если Factor A не подключится с их CDN из-за CORS) используй ближайший бесплатный аналог:

> **Onest** — [fonts.google.com/specimen/Onest](https://fonts.googleapis.com/css2?family=Onest:wght@300;400;500;700;800;900&display=swap)  
> Геометрический гротеск, кириллица, те же веса 300–900.

В стеке: `"Factor A", "Onest", ui-sans-serif, system-ui, sans-serif`.

На сайте ещё встречаются legacy-семейства (GT Walsheim Pro, PT Sans только 700, Futura PT) — **для дашборда их не использовать**. Актуальный продукт и UI-kit сидят на Factor A. `body` и `.page` в `styles.css` уже объявлены как Factor A.

### Размеры (из `ui-kit/font.css`, если не указано иное)

| Роль | Размер / вес / line-height | Transform | Источник |
|---|---|---|---|
| Заголовок секции (`h1`, `.title`; «ЛИЧНЫЙ КАБИНЕТ CHANGELLENGE >>») | 34px / 700 / 41px | uppercase в UI-kit `h1`; на `/for-students/` текст уже написан капсом, у `h2` transform нет | `font.css`, `students/styles.css` |
| Крупный hero на `/for-students/` | 48px / 500 / 100% | нет | students |
| KPI-число на главной (`.nmp-stat__val`) | 34px / 500 / 41px | нет | `new-main.css` |
| Заголовок 24 uppercase | 24px / 700 / 1 | uppercase | `uikit-type_bold-24` |
| Заголовок 24 medium | 24px / 500 / 1.25 | uppercase | `uikit-type_medium-24` |
| Заголовок карточки вакансии | 24px / 400 / 32px, letter-spacing −0.04em | нет | `uikit-card_vacancy` |
| Заголовок 20 | 20px / 500 / 25px (или 1.0 в uikit-type) | нет | students h3, uikit |
| Текст 16 | 16px / 400 / 21px (в UI-kit p указан weight 300 / 21px — расхождение, на студенческих страницах и кнопках фактически 400) | нет | students, buttons |
| Подпись / KPI-лейбл | 14px / 400 / 16px | нет | `.nmp-stat__lbl` |
| Мелкий тег («Москва», «Нет опыта») | 12px / 400 / 16px, padding 3px 8px 4px (светлый) или 4px 8px 3px (тёмный на главной) | нет | `.tag_small`, `.nmp-tag` |
| Кнопки | 16px / 400 / 16px | нет | `buttons.css` |
| Логотип + подпись «карьерная платформа» | 14px / 300 / 100%, колонка, gap 4px, цвет `#121217` | нет | `.desktop-menu__logo` |

---

## 3. Скругления, отступы, тени

Из `tokens.css`:

| Токен | Значение | Куда |
|---|---|---|
| `--radius-small` | 8px | икон-кнопки, логотип в карточке, скругление ячеек таблицы |
| `--radius-base` | 16px | кнопки, теги, пилюли, карточки UI-kit, таблица, KPI, инпуты, поиск на главной |
| `--radius-large` | 24px | карточки вакансий на главной, светлые плитки ЛК на `/for-students/` |
| `--radius-xlarge` | 32px | hero-блок на главной |
| `--radius-full` | 800px | прогресс-бар, круглые pagination/icon small |

Отступы: `--space-2xs` 4px, `--xs` 8px, `--s` 16px, `--m` 24px, `--large` 32px, `--l` 48px, `--xl` 64px, `--2xl` / `--3xl` оба 72px (в tokens так и задано, это не ошибка выписки).

Контентная ширина продукта: `.page .container` `max-width: 1260px`; блоки на `/for-students/` — до 1270px.

Тени у новых карточек почти нет (только 1px `--stroke-primary`). Тень `0 0 8px rgba(157,157,157,.2)` — если нужна глубина. На главной у тёмных карточек hover: `0 16px 40px rgba(0,0,0,.5)` — для светлого дашборда это слишком тяжело, не копировать оптом.

---

## 4. Логотип

Официальный SVG-вордмарк «CHANGELLENGE >>»:

`https://changellenge.com/local/templates/new/assets/img/logo.svg`  
(197×32, `fill="white"` — рассчитан на тёмный фон)

Локальные копии:

- `logo-changellenge.svg` — как на сайте, белый
- `logo-changellenge-dark.svg` — тот же файл, заливка заменена на `#121217` для светлого хедера (это единственная правка; исходник белый)

В шапке сайта логотип — Vue-компонент `<icon-logo>` + подпись «карьерная платформа» (`.desktop-menu__logo`: колонка, gap 4px, 14px / 300, цвет `#121217`, сам SVG высотой 12px). Отдельного публичного URL у `<icon-logo>` нет, используй `logo.svg`.

Иконки: `/icons/favicon.png`, `/icons/changellenge-180.png`, OG `https://changellenge.com/local/templates/main/assets/images/icon-open-graph.png`.

На главной в hero есть отдельная белая пиктограмма двойной стрелки `>>` (inline SVG `.nmp-hero__logo`, 61×37).

---

## 5. Компоненты под дашборд

### KPI-карточка

Два реальных референса:

1. Светлая (рекомендуется для B2B): карточка UI-kit — фон `#FFFFFF`, обводка `1px #F2F2F2`, радиус 16px, паддинг 16–24px.
2. Тёмная с главной (`.nmp-stat`): фон `#131313`, радиус 16px, паддинг `16px 26px 26px 44px`. Число: 34px / 500 / 41px белым. Подпись: 14px / 400 / 16px `#626262`.

Для дашборда: светлая карточка + типографика статы с главной (число 34/500/41, лейбл 14/400/16 `#626262`). Дельту крась токенами `--text-success` / `--text-error`. Класс: `.cl-kpi`.

### Кнопка

Primary: высота 48px, радиус 16px, фон `#BD0C1E`, текст белый 16/400, hover `#900513`.  
Secondary: белый фон, обводка `1px #F2F2F2` (в UI-kit) или `#CDCDCF` (legacy `.btn-second`), текст `#121217` или `#BD0C1E`.  
На `/for-students/` hover primary — `#121217`, не `#900513`. Для дашборда держись UI-kit (`#900513`). Класс: `.cl-btn`.

### Тег-пилюля

Светлый (вакансии / UI-kit `.tag` / `.tag_small`): белый фон, обводка `#F2F2F2`, радиус 16px, текст `#121217`. Обычный 16px, padding `6px 16px 8px`; маленький 12px, padding `3px 8px 4px`.

Тёмный (главная, `.nmp-tag`): фон `#191919`, обводка `#2F2F2F`, радиус 999px, текст белый, 12px, padding `4px 8px 3px`. Акцент «рекомендовано» — `border-color: #BD0C1E`.

Для светлого дашборда — светлые пилюли (Москва, Нет опыта, Стажировка). Класс: `.cl-tag` / `.cl-tag--sm` / `.cl-tag--red`.

Статусы: чипы `.uikit-chip_success|warning|error` с парами `#F7FDF9/#00A02D`, `#FFFBF3/#FFAE00`, `#FFF9F9/#FF453A`.

### Таблица

Из `ui-kit/tables.css`: обводка `1px #F2F2F2`, радиус 16px, шапка `--bg-secondary` (`#F2F2F2`), ячейки padding 16px, шрифт 16/400 (шапка 500), между строками визуальный зазор `8px solid white`. Активная строка: фон `#F2F2F2` + inset `2px` слева цветом `#BD0C1E`. Класс: `.cl-table`.

### График / воронка

Готового chart-компонента в UI-kit нет (это честно). Ближайшие кирпичи:

- контейнер как `.cl-card` / `.cl-chart` (белый, радиус 16px, обводка `#F2F2F2`);
- прогресс: высота 8px, радиус 800px, трек `#F2F2F2`, заливка `#BD0C1E` (`.uikit-progress_brand`);
- сетка и подписи — `#E7E7E7` / `#626262`;
- серии — палитра ниже, не Tableau/Material по умолчанию.

---

## 6. Палитра для графиков (6 цветов)

| # | Hex | Статус | Откуда |
|---|---|---|---|
| 1 | `#BD0C1E` | брендовый | `--bg-brand-base` |
| 2 | `#121217` | брендовый | `--text-black` |
| 3 | `#00A02D` | брендовый | `--text-success` |
| 4 | `#FFAE00` | брендовый | `--text-yellow` |
| 5 | `#626262` | брендовый | `--text-secondary` |
| 6 | `#6CB3CC` | **подобран из бренда, не заливка** | канал RGB из `--shadow-base-blue` `rgba(108, 179, 204, 0.502)`. На сайте как заливка графиков не используется |

Дополнительно (если нужно больше рядов, тоже из токенов, не выдуманы): hover-красный `#900513`, error `#FF453A` (осторожно, близок к брендовому красному), акцент `#374151`.

Фон графика — `#FFFFFF`, сетка `#F2F2F2` или `#E7E7E7`, подписи `#626262`.

---

## 7. Что делать и чего не делать

**Делать**

- Светлая тема продукта: фон страницы `#F2F2F2` (или мягкий `#F8F8F8`), карточки белые, текст `#121217`, акцент только `#BD0C1E`.
- Factor A, а если не грузится — Onest. Заголовки секций — 34/700/41, можно капсом, как «ЛИЧНЫЙ КАБИНЕТ CHANGELLENGE >>».
- Радиусы 16 (кнопки, теги, KPI, таблица) и 24 (крупные блоки). Прогресс — «капсула» 800px.
- KPI: число 34/500, лейбл 14 `#626262`.
- Все цифры в тестовом шаблоне явно помечай как «примерные данные».
- В DataLens / Metabase / Superset вставь hex из раздела 8.

**Не делать**

- Не брать дефолтный синий Tableau / Material / Bootstrap (`#1F77B4`, `#4285F4`).
- Не придумывать другой красный (`#E31E24`, `#FF0000`, `#C8102E`). Фирменный — только `#BD0C1E`, hover `#900513`.
- Не использовать legacy-шрифты GT Walsheim / PT Sans / Futura как основной набор.
- Не ставить радиус 0 или 4px (это старые `.card.custom`). Новый UI — 8 / 16 / 24 / 32.
- Не вешать тяжёлые тени на каждую карточку. Базовая карточка — тонкая серая обводка, почти без тени.
- Не писать весь интерфейс капсом: uppercase только у секционных заголовков.
- Не смешивать тёмную маркетинговую главную (`#0B0B0B`) со светлым ЛК без задачи. Для работодательского дашборда — светлая тема; тёмный блок допустим как один hero/KPI-ряд, не как весь экран.

---

## 8. Hex для темы DataLens / Metabase / Superset

Вставь в тему цветов BI:

```
Основной (brand / primary):     #BD0C1E
Hover / pressed:                #900513
Текст:                          #121217
Вторичный текст:                #626262
Фон дашборда:                   #F2F2F2
Фон виджетов / карточек:        #FFFFFF
Обводка:                        #F2F2F2  (запасной серый #E7E7E7)
Успех:                          #00A02D
Предупреждение:                 #FFAE00
Ошибка:                         #FF453A
Серии графиков по порядку:      #BD0C1E, #121217, #00A02D, #FFAE00, #626262, #6CB3CC
```

В Metabase: Application color `#BD0C1E`, Lightbox / фон `#F2F2F2`.  
В DataLens: цвет чарта / акцента `#BD0C1E`, палитра серий — список выше.  
В Superset theme JSON: `brand`, `primary` и `alert` по этой же схеме.

Шестой цвет `#6CB3CC` в теме BI — подобранный (из тени UI-kit), не отдельный брендовый swatch.

---

## 9. Что было приблизительным

- Палитра графиков, цвет `#6CB3CC`: взят из тени, не из заливки.
- Замена `fill="white"` → `#121217` в `logo-changellenge-dark.svg` (официальный файл белый).
- Onest как бесплатная замена Factor A (сам Factor A с сайта, но CORS у woff2, скорее всего, не отдаёт шрифт в локальный HTML).
- Компонента «график» в UI-kit нет — контейнер и прогресс собраны из карточки + `.uikit-progress`.
- На `/for-students/` hover красной кнопки `#121217`, в UI-kit — `#900513`. Для дашборда выбран UI-kit.
- В `font.css` у `p, .text` вес 300, на реальных страницах и кнопках чаще 400. В токенах для дашборда — 400, как у кнопок и студенческих текстов.
