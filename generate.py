"""Synthetic HR-market dataset for the Changellenge employer-dashboard prototype.

Standard library only. Overwrites the generated CSVs and README.

    python -X utf8 generate.py --size full
"""

from __future__ import annotations

import argparse
import csv
import heapq
import json
import math
import random
import sys
from collections import defaultdict
from collections.abc import Iterable
from contextlib import ExitStack
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from pathlib import Path

SEED = 42
AS_OF = date(2026, 11, 28)
PERIOD_START = date(2026, 6, 1)
AS_OF_DT = datetime(2026, 11, 28, 23, 59, 59)
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DEMO_ID = "c01"


@dataclass(frozen=True)
class DatasetSize:
    companies: int
    vacancies: int
    candidates: int
    feedback_factor: float


SIZES = {
    "small": DatasetSize(25, 400, 7_000, 0.55),
    "full": DatasetSize(150, 6_000, 100_000, 1.0),
}
DEMO_TRAFFIC_SCALE = 1.58
MARKET_TRAFFIC_SCALE = 1.67
DIRECT_VIEW_SHARE = 0.11


@dataclass(frozen=True, slots=True)
class TrafficChannel:
    source: str
    view_share: float
    delivery_rate: float
    click_rate: float
    session_scale: int


TRAFFIC_CHANNELS = (
    TrafficChannel("search", 0.62, 0.86, 0.12, 185),
    TrafficChannel("recommendation", 0.27, 0.79, 0.085, 135),
)
DEMAND_SLUMP_SEGMENT = ("Тестировщик", "middle", "Казань")
DEMAND_SLUMP_START = date(2026, 9, 28)
MarketDemand = dict[tuple[str, str, str, date, str], int]

ROLES = [
    "Аналитик данных",
    "Продакт-менеджер",
    "Python-разработчик",
    "Тестировщик",
    "HR-менеджер",
    "Менеджер по продажам",
]
VAC_GRADES = ["junior", "middle", "senior"]
CAND_GRADES = ["intern", "junior", "middle", "senior"]
CITIES = ["Москва", "Санкт-Петербург", "Казань", "Екатеринбург"]
CITY_SALARY_K = {
    "Москва": 1.00,
    "Санкт-Петербург": 0.85,
    "Казань": 0.68,
    "Екатеринбург": 0.70,
}
# Monthly gross RUB, Moscow base. Other cities use CITY_SALARY_K.
MOSCOW_SALARY = {
    "Аналитик данных": {"junior": 100_000, "middle": 170_000, "senior": 250_000},
    "Продакт-менеджер": {"junior": 120_000, "middle": 210_000, "senior": 320_000},
    "Python-разработчик": {"junior": 140_000, "middle": 240_000, "senior": 370_000},
    "Тестировщик": {"junior": 90_000, "middle": 160_000, "senior": 230_000},
    "HR-менеджер": {"junior": 80_000, "middle": 130_000, "senior": 190_000},
    "Менеджер по продажам": {"junior": 80_000, "middle": 120_000, "senior": 170_000},
}
GRADE_RANK = {"intern": 0, "junior": 1, "middle": 2, "senior": 3}
EXP_BAND = {
    "intern": (0, 0),
    "junior": (0, 2),
    "middle": (2, 5),
    "senior": (5, 12),
}
BASE_APPLY = {
    "Аналитик данных": 0.078,
    "Продакт-менеджер": 0.074,
    "Python-разработчик": 0.064,
    "Тестировщик": 0.086,
    "HR-менеджер": 0.096,
    "Менеджер по продажам": 0.104,
}
ROLE_VIEW = {
    "Аналитик данных": 1.12,
    "Продакт-менеджер": 0.95,
    "Python-разработчик": 1.32,
    "Тестировщик": 0.88,
    "HR-менеджер": 0.72,
    "Менеджер по продажам": 1.05,
}
CITY_VIEW = {
    "Москва": 13.5,
    "Санкт-Петербург": 9.0,
    "Казань": 6.2,
    "Екатеринбург": 6.0,
}
REMOTE_P = {
    # remote, hybrid, office
    "Python-разработчик": (0.68, 0.20, 0.12),
    "Аналитик данных": (0.60, 0.22, 0.18),
    "Продакт-менеджер": (0.36, 0.32, 0.32),
    "Тестировщик": (0.32, 0.30, 0.38),
    "HR-менеджер": (0.20, 0.28, 0.52),
    "Менеджер по продажам": (0.10, 0.18, 0.72),
}
PROBLEM_ORDER = [
    "salary_below_market",
    "salary_mismatch",
    "no_remote",
    "weak_text",
    "inflated_requirements",
    "slow_recruiter",
    "hr_ignores",
    "low_company_rating",
    "misleading_text",
    "screening_filter_too_strict",
    "low_status_coverage",
    "low_visibility",
    "platform_delivery_failure",
    "low_search_demand",
    "low_listing_ctr",
    "insufficient_exposure_data",
    "recently_published",
    "withdrawn_requisition",
    "low_conversion_unattributed",
]
EVENT_FUNNEL = {
    "applied": "applies",
    "invited": "invites",
    "interviewed": "interviews",
    "offered": "offers",
    "hired": "hires",
    "rejected_screening": "rejects_by_company",
    "rejected_interview": "rejects_by_company",
    "offer_declined": "rejects_by_candidate",
    "withdrawn": "rejects_by_candidate",
}
EVENT_STATUS = {
    "applied": "new",
    "viewed_by_hr": "viewed",
    "interviewed": "interview",
    "offered": "offer",
}
STACK_SENTENCE = {
    "Python-разработчик": "Стек: Python, FastAPI, PostgreSQL и Docker.",
    "Аналитик данных": "Стек: SQL, Python, pandas и Power BI.",
    "Продакт-менеджер": "В работе пригодятся SQL, A/B-тесты и CustDev.",
    "Тестировщик": "Инструменты: Pytest, Postman, SQL и Jira.",
    "HR-менеджер": "Работаем в Huntflow и на hh.ru.",
    "Менеджер по продажам": "Ведём сделки в CRM, основная система Bitrix24.",
}
STACK_TOKENS = {
    "Python-разработчик": ["python", "fastapi", "postgresql"],
    "Аналитик данных": ["sql", "pandas", "power bi"],
    "Продакт-менеджер": ["sql", "custdev"],
    "Тестировщик": ["pytest", "postman"],
    "HR-менеджер": ["huntflow", "hh.ru"],
    "Менеджер по продажам": ["crm", "bitrix24"],
}
SKILL_POOL = {
    "Аналитик данных": ["SQL", "Python", "pandas", "Power BI", "A/B-тесты", "Excel", "dbt"],
    "Продакт-менеджер": ["CustDev", "SQL", "A/B-тесты", "дорожные карты", "метрики продукта"],
    "Python-разработчик": ["Python", "Django", "FastAPI", "PostgreSQL", "Docker", "Git", "pytest"],
    "Тестировщик": ["тест-дизайн", "SQL", "Postman", "Pytest", "Jira", "Chrome DevTools"],
    "HR-менеджер": ["подбор", "интервью", "Huntflow", "адаптация", "воронка найма"],
    "Менеджер по продажам": ["B2B", "CRM", "переговоры", "холодные письма", "Bitrix24"],
    "смежная": ["Excel", "отчётность", "коммуникация", "SQL", "Jira"],
}
GROWTH_SENTENCE = (
    "После испытательного срока подключаем ДМС, есть бюджет на обучение и ментор в команде."
)
TASKS = {
    "Аналитик данных": [
        "Собирать витрины и проверять, что цифры в отчёте сходятся с источником.",
        "Считать воронки и разрезы, которые менеджер реально открывает по понедельникам.",
        "Разбирать A/B-тесты: дизайн, длительность, что считаем провалом.",
        "Описывать, откуда взялась цифра, чтобы через месяц это мог прочитать другой человек.",
        "Ловить расхождения между продуктовой базой и тем, что уехало в BI.",
    ],
    "Продакт-менеджер": [
        "Вести один кусок продукта: проблема, метрика, что выкидываем из скоупа.",
        "Говорить с пользователями и приносить в команду цитаты, а не пересказ.",
        "Писать короткие спеки, по которым инженер может оценить задачу.",
        "Смотреть воронку после релиза и решать, откатывать или докручивать.",
        "Держать бэклог в актуальном виде и говорить нет без театра.",
    ],
    "Python-разработчик": [
        "Писать внутренние сервисы на Python: ручки, фоновые задачи, интеграции.",
        "Разбирать прод-инциденты и закрывать причину, а не симптом.",
        "Следить за PostgreSQL: миграции, индексы, медленные запросы.",
        "Покрывать основные сценарии тестами и не сливать ветку без ревью.",
        "Называть сроки на планировании без запаса на героизм.",
    ],
    "Тестировщик": [
        "Собирать тест-план на фичу до того, как она уехала на стенд.",
        "Проверять API и интерфейс, заводить баги с шагами, а не с настроением.",
        "Следить за регрессом перед релизом и говорить, что именно не успеваем.",
        "Уточнять у продакта ожидаемое поведение, если спека молчит.",
        "Описывать, как воспроизвести падение, так чтобы разработчик повторил с первого раза.",
    ],
    "HR-менеджер": [
        "Вести вакансии от заявки руководителя до выхода человека.",
        "Созваниваться с кандидатами и честно проговаривать вилку и формат.",
        "Возвращать руководителю воронку раз в неделю, а не в день дедлайна.",
        "Закрывать статусы в системе, а не оставлять их в личных сообщениях.",
        "Сопровождать оффер: сроки ответа, причины отказа, дата выхода.",
    ],
    "Менеджер по продажам": [
        "Вести входящие и тёплые лиды до оплаты, без серых обещаний.",
        "Фиксировать следующий шаг в CRM в тот же день, а не по памяти.",
        "Собирать возражения и приносить их в продукт, если они повторяются.",
        "Считать свою воронку: где сделки висят и почему.",
        "Готовить коммерческое предложение под задачу клиента, а не с общего слайда.",
    ],
}
BUREAU = [
    "Компания рассматривает кандидатов на позицию в действующем подразделении.",
    "Предстоит участвовать в рабочих процессах согласно утверждённым регламентам.",
    "Основные обязанности связаны с подготовкой материалов и согласованием промежуточных результатов.",
    "Сотрудник взаимодействует с внутренними заказчиками и фиксирует договорённости в учётной системе.",
    "Постановка задач происходит на регулярных планёрках, приоритеты определяет руководитель направления.",
    "Необходимо соблюдать сроки, принятые в подразделении, и своевременно сообщать о рисках срыва.",
    "Документы оформляются по внутренним шаблонам, отклонения согласуются отдельно.",
    "В работе много переписки, созвонов и комментариев к материалам коллег.",
    "Ожидается аккуратность, устойчивость к однотипным задачам и спокойное отношение к правкам.",
    "Кандидат сам собирает вводные, уточняет детали и доводит задачу до согласованного вида.",
    "Показатели эффективности обсуждаются индивидуально и могут меняться от периода к периоду.",
    "Испытательный срок нужен, чтобы сверить ожидания сторон и стиль взаимодействия.",
    "График обсуждается на встрече. Командировки возможны точечно, по запросу руководителя.",
    "Подчинённых на старте нет. Решения по людям остаются на руководителе функции.",
    "Ждём человека, которому комфортно работать в заданных рамках и доводить начатое до конца.",
    "Опыт в схожей функции рассматриваем, готовы обсуждать и смежный бэкграунд.",
    "На встречах поговорим о прошлых задачах, темпе и ожиданиях от руководителя.",
    "Откликнитесь, если готовы подключиться к текущему потоку задач без долгой раскачки.",
    "Финальное решение принимает руководитель после серии коротких встреч.",
    "Если отклик покажется подходящим, рекрутер напишет и предложит ближайший слот.",
    "Часть задач будет повторяться из недели в неделю, это нормальный режим для роли.",
    "Новые поручения приходят через руководителя, прямых внешних клиентов на старте нет.",
    "Нужно уметь держать несколько задач в работе и не терять обещанные даты.",
    "Формат взаимодействия внутри команды устоявшийся, менять его на старте не планируем.",
    "Итог каждого цикла фиксируется короткой запиской для руководителя направления.",
]


@dataclass(slots=True)
class Company:
    company_id: str
    name: str
    industry: str
    size: str
    rating: float
    unknown_rate: float
    response_base: float
    low_rating: bool
    low_status: bool


@dataclass(slots=True)
class Cand:
    candidate_id: str
    role: str
    grade: str
    experience_years: int
    city: str
    remote_pref: str
    expected_salary: int
    skills: str
    resume_quality: int
    adjacent_role: str = ""
    resume_summary: str = ""


@dataclass(frozen=True, slots=True)
class ChannelTraffic:
    eligible_opportunities: int
    impressions: int | None
    linked_views: int | None
    serving_errors: int


@dataclass(frozen=True, slots=True)
class DailyTraffic:
    channels: tuple[ChannelTraffic, ...]
    direct_views: int | None

    @property
    def views(self) -> int | None:
        linked_views = [channel.linked_views for channel in self.channels if channel.linked_views is not None]
        if self.direct_views is None or len(linked_views) != len(self.channels):
            return None
        return sum(linked_views) + self.direct_views

    @property
    def impressions(self) -> int | None:
        impressions = [channel.impressions for channel in self.channels if channel.impressions is not None]
        return sum(impressions) if len(impressions) == len(self.channels) else None


@dataclass(slots=True)
class Vac:
    vacancy_id: str
    company_id: str
    role: str
    grade: str
    city: str
    remote: str
    published: date
    flags: set[str]
    view_mult: float = 1.0
    hide_salary: bool = False
    withdraw_on: date | None = None
    positions: int = 1
    salary_shown_in_card: bool = True
    salary_from: int = 0
    salary_to: int = 0
    description: str = ""
    has_salary_in_text: bool = False
    mentions_remote: bool = False
    mentions_stack: bool = False
    mentions_growth: bool = False
    description_len: int = 0
    apply_rate: float = 0.0
    traffic: dict[date, DailyTraffic] = field(default_factory=dict)
    closed_at: date | None = None
    status: str = "open"
    recruiter_hours: float | None = None
    apps: list[App] = field(default_factory=list)


@dataclass(slots=True)
class RawApp:
    cand: Cand
    applied_at: datetime
    view_at: datetime | None = None
    decision_at: datetime | None = None
    decision: str | None = None
    withdraw_at: datetime | None = None
    withdraw_reason: str | None = None
    interview_at: datetime | None = None
    interview_decision_at: datetime | None = None
    interview_pass: bool | None = None
    offer_at: datetime | None = None
    offer_decision_at: datetime | None = None
    offer_result: str | None = None
    decline_reason: str | None = None


@dataclass(slots=True)
class App:
    cand: Cand
    applied_at: datetime
    first_hr_action_at: datetime | None
    status: str | None
    status_updated_at: datetime | None
    status_is_known: bool
    withdrawn_reason: str | None
    events: tuple[tuple[str, datetime], ...]


def latent_salary(role: str, grade: str, city: str) -> int:
    g = "junior" if grade == "intern" else grade
    base = MOSCOW_SALARY[role][g]
    if grade == "intern":
        base = int(base * 0.55)
    return int(round(base * CITY_SALARY_K[city] / 1000.0) * 1000)


def round_k(value: float) -> int:
    return int(round(value / 1000.0) * 1000)


def money(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def words(text: str) -> int:
    return len(text.split())


def stochastic_round(rng: random.Random, value: float) -> int:
    if value <= 0:
        return 0
    base = int(value)
    if rng.random() < value - base:
        base += 1
    return base


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def weighted_indexes(rng: random.Random, weights: list[float], k: int) -> list[int]:
    keys: list[tuple[float, int]] = []
    for i, w in enumerate(weights):
        if w <= 0:
            continue
        u = max(rng.random(), 1e-12)
        keys.append((u ** (1.0 / w), i))
    if not keys or k <= 0:
        return []
    if len(keys) <= k:
        keys.sort(reverse=True)
        return [i for _, i in keys]
    top = heapq.nlargest(k, keys)
    top.sort(reverse=True)
    return [i for _, i in top]


def daterange(a: date, b: date):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


def season_mult(d: date) -> float:
    return {6: 0.92, 7: 0.76, 8: 0.80, 9: 1.20, 10: 1.06, 11: 0.98}[d.month]


def dow_mult(d: date) -> float:
    return [1.0, 1.06, 1.08, 1.04, 0.86, 0.42, 0.34][d.weekday()]


def pick(rng: random.Random, options: list[str], weights: list[float]) -> str:
    return rng.choices(options, weights=weights, k=1)[0]


def build_companies(rng: random.Random, count: int) -> list[Company]:
    demo = Company(
        DEMO_ID, "Вектор Групп", "ИТ", "201-1000", 4.2, 0.20, 16.0, False, False
    )
    # c02-c16 ordinary, c17-c21 sparse final statuses, c22-c25 low candidate rating.
    specs = [
        ("Лаборатория Норд", "ИТ", "51-200"),
        ("Поле и Ко", "финтех", "201-1000"),
        ("Сборка", "производство", "1001-5000"),
        ("Маршрут", "логистика", "201-1000"),
        ("Тихий док", "телеком", "5000+"),
        ("Бумажный кит", "ритейл", "1001-5000"),
        ("Октава", "ИТ", "51-200"),
        ("Плотная ткань", "ритейл", "201-1000"),
        ("Река Лимитед", "финтех", "51-200"),
        ("Сигнал 42", "ИТ", "1-50"),
        ("Третий цех", "производство", "201-1000"),
        ("Южный порт", "логистика", "1001-5000"),
        ("Клен и данные", "ИТ", "51-200"),
        ("Форма Б", "образование", "1-50"),
        ("Пятый квартал", "ритейл", "201-1000"),
        ("Нитка", "образование", "51-200", 0.42),
        ("Домкрат Digital", "ИТ", "201-1000", 0.50),
        ("Белая полка", "ритейл", "51-200", 0.55),
        ("Каретный ряд", "медицина", "201-1000", 0.63),
        ("Модуль 7", "телеком", "1001-5000", 0.70),
        ("Чайка Фудтех", "ритейл", "201-1000", None, 2.6),
        ("Орбита Ритейл", "ритейл", "5000+", None, 2.9),
        ("Северный контур", "производство", "1001-5000", None, 3.0),
        ("Слой", "ИТ", "51-200", None, 3.2),
    ]
    companies = [demo]
    for i, spec in enumerate(specs, start=2):
        name, industry, size = spec[0], spec[1], spec[2]
        unknown = spec[3] if len(spec) > 3 and spec[3] is not None else 0.08
        if len(spec) > 4:
            rating = float(spec[4])
        else:
            rating = round(rng.uniform(3.6, 4.8), 1)
        companies.append(
            Company(
                f"c{i:02d}",
                name,
                industry,
                size,
                rating,
                float(unknown),
                rng.uniform(10.0, 28.0),
                rating <= 3.2,
                float(unknown) >= 0.40,
            )
        )
    industries = ("ИТ", "финтех", "производство", "логистика", "телеком", "ритейл", "образование", "медицина")
    sizes = ("1-50", "51-200", "201-1000", "1001-5000", "5000+")
    names = ("Ритм", "Сфера", "Горизонт", "Линия", "Союз", "Каскад", "Маяк", "Спектр", "Круг", "Импульс")
    for i in range(len(companies) + 1, count + 1):
        industry = rng.choice(industries)
        rating = round(rng.uniform(2.5, 3.2) if rng.random() < 0.12 else rng.uniform(3.6, 4.8), 1)
        unknown = rng.uniform(0.42, 0.70) if rng.random() < 0.13 else rng.uniform(0.03, 0.14)
        companies.append(Company(
            f"c{i:02d}", f"{rng.choice(names)} {i:02d}", industry, rng.choice(sizes),
            rating, unknown, rng.uniform(10.0, 28.0), rating <= 3.2, unknown >= 0.40,
        ))
    return companies


def remote_for(rng: random.Random, role: str) -> str:
    r, h, o = REMOTE_P[role]
    return pick(rng, ["remote", "hybrid", "office"], [r, h, o])


def rand_published(rng: random.Random) -> date:
    u = rng.random()
    if u < 0.22:
        return date(2026, 9, 1) + timedelta(days=rng.randint(0, 29))
    if u < 0.35:
        return date(2026, 6, 1) + timedelta(days=rng.randint(0, 29))
    span = (date(2026, 11, 20) - PERIOD_START).days
    return PERIOD_START + timedelta(days=rng.randint(0, span))


def demo_specs() -> list[dict]:
    """Портфель Вектор Групп на фиксированную дату среза."""
    return [
        dict(role="Python-разработчик", grade="middle", city="Санкт-Петербург", remote="remote", published=date(2026, 10, 17), flags=set(), view_mult=1.15, positions=6),
        dict(role="Тестировщик", grade="middle", city="Казань", remote="hybrid", published=date(2026, 9, 28), flags=set(), view_mult=1.1),
        dict(role="Менеджер по продажам", grade="middle", city="Москва", remote="office", published=date(2026, 10, 6), flags={"low_listing_ctr"}, view_mult=1.1, salary_shown_in_card=False),
        dict(role="Аналитик данных", grade="junior", city="Москва", remote="hybrid", published=date(2026, 10, 3), flags={"salary_low"}, view_mult=1.05, positions=5),
        dict(role="Python-разработчик", grade="middle", city="Екатеринбург", remote="remote", published=date(2026, 9, 8), flags={"salary_low", "healthy_conversion"}, view_mult=1.0, hide_salary=True, positions=4),
        dict(role="Python-разработчик", grade="middle", city="Москва", remote="office", published=date(2026, 6, 15), flags={"platform_delivery_failure", "low_listing_ctr"}, view_mult=1.05, salary_shown_in_card=False),
        dict(role="Аналитик данных", grade="middle", city="Санкт-Петербург", remote="remote", published=date(2026, 9, 2), flags={"unattributed_attraction"}, view_mult=1.0, positions=8),
        dict(role="Продакт-менеджер", grade="middle", city="Москва", remote="hybrid", published=date(2026, 10, 4), flags={"weak_text", "salary_high"}, view_mult=1.15, positions=5),
        dict(role="Тестировщик", grade="junior", city="Москва", remote="hybrid", published=date(2026, 8, 17), flags={"inflated"}, view_mult=1.25, positions=4),
        dict(role="Продакт-менеджер", grade="middle", city="Санкт-Петербург", remote="remote", published=date(2026, 10, 1), flags={"slow"}, view_mult=1.05, positions=4),
        dict(role="HR-менеджер", grade="middle", city="Москва", remote="hybrid", published=date(2026, 10, 6), flags={"ignores"}, view_mult=1.2, positions=6),
        dict(role="Аналитик данных", grade="junior", city="Москва", remote="remote", published=date(2026, 10, 26), flags={"misleading"}, view_mult=4.2, positions=12),
        dict(role="Python-разработчик", grade="middle", city="Москва", remote="remote", published=date(2026, 9, 1), flags={"misleading"}, view_mult=3.6),
        dict(role="Продакт-менеджер", grade="junior", city="Казань", remote="office", published=date(2026, 8, 3), flags={"misleading", "slow", "status_gap"}, view_mult=4.8),
        dict(role="Аналитик данных", grade="middle", city="Москва", remote="hybrid", published=date(2026, 10, 23), flags={"strict"}, view_mult=4.0, positions=12),
        dict(role="Python-разработчик", grade="middle", city="Санкт-Петербург", remote="remote", published=date(2026, 7, 21), flags={"low_visibility"}, view_mult=0.22, positions=8),
        dict(role="Тестировщик", grade="senior", city="Екатеринбург", remote="hybrid", published=date(2026, 11, 26), flags={"missing_exposure", "recently_published"}),
        dict(role="Продакт-менеджер", grade="middle", city="Москва", remote="hybrid", published=date(2026, 11, 2), flags={"missing_exposure"}, withdraw_on=date(2026, 11, 13)),
    ]


def build_vacancies(rng: random.Random, companies: list[Company], count: int) -> list[Vac]:
    vacs: list[Vac] = []
    for i, spec in enumerate(demo_specs(), start=1):
        vacs.append(
            Vac(
                f"v{i:04d}",
                DEMO_ID,
                spec["role"],
                spec["grade"],
                spec["city"],
                spec["remote"],
                spec["published"],
                set(spec["flags"]),
                spec.get("view_mult", 1.0),
                spec.get("hide_salary", False),
                spec.get("withdraw_on"),
                spec.get("positions", 1),
                spec.get("salary_shown_in_card", True),
            )
        )

    market_cos = [c for c in companies if c.company_id != DEMO_ID]
    n = len(vacs)
    for role in ROLES:
        for grade in VAC_GRADES:
            for city in CITIES:
                for _ in range(4):
                    n += 1
                    vacs.append(_market_vac(rng, n, role, grade, city, market_cos))
    while len(vacs) < count:
        n += 1
        role = pick(rng, ROLES, [1.15, 0.9, 1.3, 0.85, 0.75, 1.05])
        grade = pick(rng, VAC_GRADES, [0.36, 0.50, 0.14])
        city = pick(rng, CITIES, [0.42, 0.26, 0.17, 0.15])
        vacs.append(_market_vac(rng, n, role, grade, city, market_cos))
    return vacs


def _market_vac(rng: random.Random, n: int, role: str, grade: str, city: str, companies: list[Company]) -> Vac:
    flags: set[str] = set()
    if grade == "junior" and rng.random() < 0.16:
        flags.add("inflated")
    if rng.random() < 0.12:
        flags.add("salary_low")
    if rng.random() < 0.07:
        flags.add("weak_text")
    if rng.random() < 0.045:
        flags.add("misleading")
    if rng.random() < 0.04:
        flags.add("strict")
    # Slow response and silence are alternative failure modes.
    if rng.random() < 0.035:
        flags.add("ignores")
    elif rng.random() < 0.09:
        flags.add("slow")
    behavioral = [f for f in ("salary_low", "weak_text", "inflated", "misleading", "strict", "slow", "ignores") if f in flags]
    if len(behavioral) > 2:
        rng.shuffle(behavioral)
        for extra in behavioral[2:]:
            flags.discard(extra)
    if "ignores" in flags and "slow" in flags:
        flags.discard("slow")
    if rng.random() < 0.045:
        flags.add("low_visibility")
    if rng.random() < 0.035:
        flags.add("missing_exposure")
    co = rng.choice(companies)
    published = rand_published(rng)
    withdraw_on = None
    if rng.random() < 0.10:
        scheduled = published + timedelta(days=rng.randint(8, 50))
        if scheduled <= AS_OF:
            withdraw_on = scheduled
    return Vac(
        f"v{n:04d}",
        co.company_id,
        role,
        grade,
        city,
        remote_for(rng, role),
        published,
        flags,
        view_mult=rng.uniform(0.18, 0.45) if "low_visibility" in flags else rng.uniform(0.75, 1.35),
        withdraw_on=withdraw_on,
        positions=1 if withdraw_on else rng.choices((1, 2, 4, 7), (0.28, 0.35, 0.24, 0.13), k=1)[0],
    )


def assign_salaries(rng: random.Random, vacs: list[Vac]) -> dict[tuple[str, str, str], float]:
    for v in vacs:
        base = latent_salary(v.role, v.grade, v.city)
        if "salary_low" in v.flags:
            mid = base * (0.78 if v.company_id == DEMO_ID and v.vacancy_id == "v0004" else 0.75 if v.company_id == DEMO_ID else rng.uniform(0.72, 0.80))
        elif "salary_high" in v.flags:
            mid = base * rng.uniform(1.16, 1.26)
        else:
            mid = base * (rng.uniform(0.98, 1.06) if v.company_id == DEMO_ID else rng.uniform(0.94, 1.10))
        v.salary_from = max(40_000, round_k(mid * 0.90))
        v.salary_to = max(v.salary_from + 10_000, round_k(mid * 1.12))

    def medians() -> dict[tuple[str, str, str], float]:
        buckets: dict[tuple[str, str, str], list[float]] = defaultdict(list)
        for v in vacs:
            buckets[(v.role, v.grade, v.city)].append((v.salary_from + v.salary_to) / 2)
        return {k: _median(vs) for k, vs in buckets.items()}

    med = medians()
    for _ in range(2):
        for v in vacs:
            if "salary_low" not in v.flags:
                continue
            target = 0.78 * med[(v.role, v.grade, v.city)]
            mid = (v.salary_from + v.salary_to) / 2
            if mid > target:
                v.salary_from = max(40_000, round_k(target * 0.90))
                v.salary_to = max(v.salary_from + 10_000, round_k(target * 1.12))
        med = medians()
        for v in vacs:
            if "salary_low" not in v.flags:
                continue
            cell = med[(v.role, v.grade, v.city)]
            mid = (v.salary_from + v.salary_to) / 2
            guard = 0
            while cell > 0 and mid > 0.82 * cell and guard < 12:
                v.salary_from = max(40_000, v.salary_from - 5_000)
                v.salary_to = max(v.salary_from + 10_000, v.salary_to - 5_000)
                mid = (v.salary_from + v.salary_to) / 2
                guard += 1
        med = medians()
    return med


def _median(xs: list[float]) -> float:
    ys = sorted(xs)
    n = len(ys)
    if n == 0:
        return 0.0
    if n % 2:
        return float(ys[n // 2])
    return (ys[n // 2 - 1] + ys[n // 2]) / 2.0


def percentile(xs: list[float], q: float) -> float:
    ys = sorted(xs)
    if not ys:
        return 0.0
    if len(ys) == 1:
        return float(ys[0])
    pos = (len(ys) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(ys) - 1)
    return ys[lo] + (ys[hi] - ys[lo]) * (pos - lo)


def remote_share(vacs: list[Vac]) -> dict[str, float]:
    counts: dict[str, list[int]] = {r: [0, 0] for r in ROLES}
    for v in vacs:
        counts[v.role][1] += 1
        if v.remote == "remote":
            counts[v.role][0] += 1
    return {r: counts[r][0] / counts[r][1] for r in ROLES}


def office_penalty(v: Vac, shares: dict[str, float]) -> bool:
    return v.remote == "office" and shares[v.role] > 0.50


def format_sentence(v: Vac) -> str:
    if v.remote == "office":
        return f"Формат работы: офис в городе {v.city}, удалёнку не рассматриваем."
    if v.remote == "hybrid":
        return f"Формат: гибрид, часть недели в офисе в городе {v.city}, часть удалённо."
    return f"Формат: полностью удалённая работа. Юридически оформляем через {v.city}."


def salary_sentence(v: Vac) -> str:
    return (
        f"Вилка: {money(v.salary_from)} - {money(v.salary_to)} ₽ до вычета НДФЛ. "
        "В оффере называем ту же сумму, что на карточке."
    )


def grade_line(v: Vac) -> str:
    if v.grade == "junior":
        return "Уровень junior: рядом будет человек, который разбирает первые задачи и ревью."
    if v.grade == "middle":
        return "Уровень middle: задачи можно вести самому, ревью по существу, не по форме."
    return "Уровень senior: ожидаем, что человек сам режет скоуп и подсказывает остальным."


def build_description(rng: random.Random, v: Vac) -> str:
    if "weak_text" in v.flags:
        lines = BUREAU[:]
        rng.shuffle(lines)
        chosen: list[str] = []
        n = 0
        for line in lines:
            if n >= 210:
                break
            chosen.append(line)
            n += words(line)
        text = " ".join(chosen)
        return text

    parts = [
        f"Ищем {v.grade} на роль «{v.role}».",
        grade_line(v),
    ]
    if "misleading" in v.flags:
        parts.append(
            f"В заголовке стоит {v.grade}, но круг задач шире и грейд на практике плавающий. "
            "Смотрим стажёров, junior, middle и точечно senior: отберём по разговору, не по строке в шапке."
        )
        parts.append(
            "Из-за этой формулировки на вакансию приходят люди с разным опытом. "
            "На скрининге часть отсекается, потому что задачи и ожидания не совпали."
        )
    if "inflated" in v.flags:
        parts.append(
            "Формальный уровень junior, при этом коммерческий опыт от 3 лет обязателен. "
            "Без этих трёх лет отклик, скорее всего, не пройдёт скрининг."
        )
    tasks = TASKS[v.role][:]
    rng.shuffle(tasks)
    parts.extend(tasks[:4])
    parts.append(STACK_SENTENCE[v.role])
    if not getattr(v, "hide_salary", False):
        parts.append(salary_sentence(v))
    else:
        parts.append("Деньги обсуждаем индивидуально после скрининга, в тексте вилку не публикуем.")
    parts.append(format_sentence(v))
    parts.append(GROWTH_SENTENCE)
    parts.append(
        "Если отклик близок по роли и уровню, рекрутер пишет с конкретным слотом, а не с общей ссылкой на календарь."
    )
    text = " ".join(parts)
    # Keep the brief's 80-250 word band without adding a second topic.
    extra = TASKS[v.role][:]
    rng.shuffle(extra)
    i = 0
    while words(text) < 90 and i < len(extra):
        text = text + " " + extra[i]
        i += 1
    return text


def apply_text_features(v: Vac) -> None:
    low = v.description.lower()
    v.has_salary_in_text = "₽" in v.description
    v.mentions_remote = any(tok in low for tok in ("удал", "гибрид", "офис"))
    v.mentions_stack = any(tok in low for tok in STACK_TOKENS[v.role])
    v.mentions_growth = any(tok in low for tok in ("дмс", "ментор", "обучение"))
    v.description_len = len(v.description)


def conversion(v: Vac, med: dict[tuple[str, str, str], float], shares: dict[str, float], rng: random.Random) -> float:
    """View to apply. Penalties are tied to flags the dashboard is supposed to recover."""
    rate = BASE_APPLY[v.role]
    mid = (v.salary_from + v.salary_to) / 2
    cell = med[(v.role, v.grade, v.city)]
    if cell > 0 and "salary_low" in v.flags and "healthy_conversion" not in v.flags:
        gap = max(0.0, (cell - mid) / cell)
        # About -35% applies when the fork sits 20% under the cell median.
        rate *= clamp(1.0 - 1.75 * gap, 0.40, 1.0)
    if office_penalty(v, shares):
        rate *= 0.80
    if "weak_text" in v.flags:
        rate *= 0.62
    elif not v.has_salary_in_text and "healthy_conversion" not in v.flags:
        rate *= 0.88
    if "inflated" in v.flags:
        rate *= 0.46
    if "misleading" in v.flags:
        rate *= 0.96
    if "unattributed_attraction" in v.flags:
        rate *= 0.52
    rate *= math.exp(rng.gauss(0.0, 0.035))
    return clamp(rate, 0.03, 0.15)


def build_candidates(rng: random.Random, n: int) -> list[Cand]:
    pool: list[Cand] = []
    role_options = ROLES + ["смежная"]
    role_w = [1.15, 0.9, 1.3, 0.9, 0.8, 1.05, 1.35]
    for i in range(1, n + 1):
        role = pick(rng, role_options, role_w)
        grade = pick(rng, CAND_GRADES, [0.08, 0.34, 0.40, 0.18])
        adjacent = pick(rng, ROLES, [1.15, 0.9, 1.3, 0.9, 0.8, 1.05]) if role == "смежная" else role
        city = pick(rng, CITIES, [0.40, 0.25, 0.18, 0.17])
        if role in ("Python-разработчик", "Аналитик данных", "Продакт-менеджер", "Тестировщик"):
            remote_pref = pick(rng, ["remote", "hybrid", "any", "office"], [0.46, 0.22, 0.20, 0.12])
        elif role == "Менеджер по продажам":
            remote_pref = pick(rng, ["office", "hybrid", "any", "remote"], [0.46, 0.24, 0.18, 0.12])
        elif role == "HR-менеджер":
            remote_pref = pick(rng, ["office", "hybrid", "any", "remote"], [0.36, 0.30, 0.20, 0.14])
        else:
            remote_pref = pick(rng, ["remote", "hybrid", "any", "office"], [0.34, 0.26, 0.22, 0.18])
        lo, hi = EXP_BAND[grade]
        years = 0 if grade == "intern" else rng.randint(lo, hi)
        if grade != "intern" and rng.random() < 0.08:
            years = min(15, years + rng.choice([2, 3]))
        pay_role = adjacent
        pay_grade = grade
        expected = latent_salary(pay_role, pay_grade, city)
        expected = max(35_000, round_k(expected * math.exp(rng.gauss(0.0, 0.10))))
        resume = rng.choices([1, 2, 3, 4, 5], weights=[10, 20, 34, 26, 10], k=1)[0]
        bag = SKILL_POOL[role][:]
        rng.shuffle(bag)
        selected_skills = bag[:rng.randint(3, min(5, len(bag)))]
        skills = ";".join(selected_skills)
        tools = ", ".join(selected_skills[:3])
        defaults = (
            f"Основная специализация — {adjacent.lower()}. В проектах применял {tools}.",
            f"Моя специализация — {adjacent.lower()}. Работаю с инструментами {tools}.",
            f"Развиваюсь в направлении «{adjacent}». Среди основных инструментов {tools}.",
        )
        experience = f"Опыт по профилю, лет: {years}." if years else "Ищу первый проект по специальности."
        summary = f"{defaults[i % len(defaults)]} {experience}"
        pool.append(
            Cand(
                f"k{i:05d}",
                role,
                grade,
                years,
                city,
                remote_pref,
                expected,
                skills,
                resume,
                adjacent,
                summary,
            )
        )
    return pool


def apply_weight(c: Cand, v: Vac) -> float:
    if c.role == v.role:
        dist = abs(GRADE_RANK[c.grade] - GRADE_RANK[v.grade])
        w = [7.0, 2.4, 0.8, 0.30][dist]
    elif c.role == "смежная" and c.adjacent_role == v.role:
        w = 1.6
    elif c.role == "смежная":
        w = 0.55
    else:
        w = 0.32
    if "misleading" in v.flags:
        if c.role == v.role and c.grade == v.grade:
            w *= 0.30
        elif c.role == v.role or (c.role == "смежная" and c.adjacent_role == v.role):
            w *= 3.4
    if c.city == v.city:
        w *= 1.35
    elif c.remote_pref in ("remote", "any") and v.remote == "remote":
        w *= 1.05
    elif c.remote_pref == "remote" and v.remote == "office":
        w *= 0.28
    elif c.remote_pref == "office" and v.remote == "remote":
        w *= 0.45
    else:
        w *= 0.70
    if c.expected_salary > v.salary_to * 1.12:
        if "salary_low" in v.flags or not v.has_salary_in_text:
            w *= 0.90
        else:
            w *= 0.38
    return w


def screen_p(c: Cand, v: Vac) -> float:
    relevant = profile_bucket(c, v) == "relevant"
    if "strict" in v.flags:
        if c.resume_quality <= 3:
            p = 0.20 if relevant else 0.05
        else:
            p = 0.74 if relevant else 0.12
    else:
        if relevant:
            p = 0.26 + 0.05 * c.resume_quality
        elif c.role == v.role:
            p = 0.10
        else:
            p = 0.06
        if "misleading" in v.flags and not relevant:
            p *= 0.75
    return clamp(p, 0.02, 0.90)


def offer_accept_p(c: Cand, v: Vac, company: Company) -> float:
    p = 0.62 + 0.08 * (company.rating - 3.2)
    if c.expected_salary > v.salary_to:
        p -= 0.12
    if "salary_low" in v.flags:
        p -= 0.08
    if "slow" in v.flags:
        p -= 0.06
    return clamp(p, 0.52, 0.88)


def simulate_raw(rng: random.Random, v: Vac, c: Cand, applied_at: datetime, company: Company) -> RawApp:
    raw = RawApp(c, applied_at)
    end = AS_OF_DT

    def add_hours(dt: datetime, hours: float) -> datetime:
        return dt + timedelta(hours=hours)

    if "ignores" in v.flags:
        # Most rows sit untouched or get a late look. The rest are decided after 8+ days,
        # so invite rate stays inside the funnel band while the 7-day backlog stays high.
        roll = rng.random()
        if roll < 0.34:
            return raw
        if roll < 0.48:
            raw.view_at = add_hours(applied_at, rng.uniform(180, 340))
            if raw.view_at > end:
                raw.view_at = None
            return raw
        if roll < 0.62:
            raw.withdraw_at = add_hours(applied_at, rng.uniform(24 * 7, 24 * 20))
            raw.withdraw_reason = "долго не отвечали"
            if raw.withdraw_at > end:
                raw.withdraw_at = None
                raw.withdraw_reason = None
            return raw
        delay = rng.uniform(192, 320)
    elif "slow" in v.flags:
        delay = rng.uniform(80, 130)
    else:
        delay = max(2.0, rng.gauss(company.response_base, 6.0))
        delay = clamp(delay, 2.0, 48.0)

    decision_at = add_hours(applied_at, delay)
    raw.view_at = add_hours(applied_at, delay * rng.uniform(0.93, 0.99))
    if decision_at > end:
        return raw
    raw.decision_at = decision_at
    if rng.random() > screen_p(c, v):
        raw.decision = "reject"
        return raw
    raw.decision = "invite"

    if "slow" in v.flags and rng.random() < 0.34:
        raw.withdraw_at = decision_at + timedelta(hours=rng.uniform(20, 70))
        raw.withdraw_reason = "нашёл другое"
        if raw.withdraw_at > end:
            raw.withdraw_at = None
            raw.withdraw_reason = None
        else:
            return raw

    raw.interview_at = decision_at + timedelta(days=rng.randint(7, 14), hours=rng.randint(10, 16))
    if raw.interview_at > end:
        return raw
    raw.interview_decision_at = raw.interview_at + timedelta(hours=rng.randint(4, 36))
    fit = rng.betavariate(2.4, 2.2)
    p_pass = clamp(0.08 + 0.85 * fit + (0.05 if profile_bucket(c, v) == "relevant" else -0.02), 0.05, 0.93)
    raw.interview_pass = rng.random() < p_pass
    if raw.interview_decision_at > end:
        raw.interview_pass = None
        raw.interview_decision_at = None
        return raw
    if not raw.interview_pass:
        return raw
    raw.offer_at = raw.interview_decision_at + timedelta(days=rng.randint(1, 3), hours=rng.randint(10, 16))
    if raw.offer_at > end:
        return raw
    raw.offer_decision_at = raw.offer_at + timedelta(days=rng.randint(1, 5), hours=rng.randint(11, 18))
    if raw.offer_decision_at > end:
        raw.offer_result = "pending"
        raw.offer_decision_at = None
        return raw
    if rng.random() < offer_accept_p(c, v, company):
        raw.offer_result = "accept"
    else:
        raw.offer_result = "decline"
        if c.expected_salary > v.salary_to or "salary_low" in v.flags:
            raw.decline_reason = "зарплата не та" if rng.random() < 0.75 else "нашёл другое"
        else:
            raw.decline_reason = "нашёл другое"
    return raw


def materialize(raw: RawApp, limit: datetime, rng: random.Random, unknown_rate: float) -> App | None:
    if raw.applied_at > limit:
        return None

    events = [("applied", raw.applied_at)]
    candidates = (
        ("viewed_by_hr", raw.view_at),
        ("invited" if raw.decision == "invite" else "rejected_screening", raw.decision_at),
        ("withdrawn", raw.withdraw_at),
        ("interviewed", raw.interview_at),
        ("rejected_interview", raw.interview_decision_at if raw.interview_pass is False else None),
        ("offered", raw.offer_at),
        ("hired" if raw.offer_result == "accept" else "offer_declined", raw.offer_decision_at),
    )
    events.extend((kind, at) for kind, at in candidates if at is not None and at <= limit)
    final_event, updated = events[-1]
    status = EVENT_STATUS.get(final_event, final_event)
    reason = raw.withdraw_reason if status == "withdrawn" else raw.decline_reason if status == "offer_declined" else None
    invite_index = next((i for i, (kind, _) in enumerate(events) if kind == "invited"), None)
    if status != "hired" and invite_index is not None and rng.random() < unknown_rate:
        events = events[:invite_index + 1]
        status = updated = reason = None
    first_action = next(
        (at for kind, at in events if kind in ("viewed_by_hr", "invited", "rejected_screening")), None
    )
    return App(raw.cand, raw.applied_at, first_action, status, updated, status is not None, reason, tuple(events))


def profile_bucket(c: Cand, v: Vac) -> str:
    """Relevant means same role, same grade, experience inside that grade's band.

    The inflated phrase «от 3 лет» is not part of this rule: it cuts volume,
    it does not redefine the grade. Misleading text is what pulls other grades in.
    """
    if c.role != v.role:
        return "other"
    lo, hi = EXP_BAND[v.grade]
    rank_c = GRADE_RANK[c.grade]
    rank_v = GRADE_RANK[v.grade]
    if rank_c > rank_v or (rank_c == rank_v and c.experience_years > hi):
        return "over"
    if rank_c < rank_v or (rank_c == rank_v and c.experience_years < lo):
        return "under"
    return "relevant"


def baseline_daily_views(v: Vac) -> float:
    remote_boost = 1.18 if v.remote == "remote" else 1.0
    scale = DEMO_TRAFFIC_SCALE if v.company_id == DEMO_ID else MARKET_TRAFFIC_SCALE
    return CITY_VIEW[v.city] * ROLE_VIEW[v.role] * remote_boost * scale


def session_baseline(role: str, grade: str, city: str, channel: TrafficChannel) -> float:
    grade_scale = {"junior": 1.1, "middle": 1.0, "senior": 0.55}
    return ROLE_VIEW[role] * CITY_VIEW[city] * grade_scale[grade] * channel.session_scale


def build_market_demand(rng: random.Random) -> MarketDemand:
    sessions = {}
    for role in ROLES:
        for grade in VAC_GRADES:
            for city in CITIES:
                segment = (role, grade, city)
                for channel in TRAFFIC_CHANNELS:
                    baseline = session_baseline(*segment, channel)
                    for day in daterange(PERIOD_START, AS_OF):
                        scale = 0.24 if segment == DEMAND_SLUMP_SEGMENT and day >= DEMAND_SLUMP_START else 1.0
                        sessions[(*segment, day, channel.source)] = stochastic_round(
                            rng, baseline * season_mult(day) * dow_mult(day) * scale * rng.uniform(0.88, 1.12)
                        )
    return sessions


def plan_traffic_and_applies(rng: random.Random, v: Vac, demand: MarketDemand) -> list[tuple[date, DailyTraffic, int]]:
    days = list(daterange(v.published, v.withdraw_on or AS_OF))
    segment = (v.role, v.grade, v.city)
    volume = baseline_daily_views(v)
    delivery_multiplier = 1.0
    if "low_visibility" in v.flags:
        delivery_multiplier = v.view_mult
    else:
        volume *= v.view_mult
        if "platform_delivery_failure" in v.flags:
            delivery_multiplier = 0.38
    click_multiplier = rng.uniform(0.90, 1.10)
    if not v.salary_shown_in_card:
        click_multiplier *= 0.86
    if "low_listing_ctr" in v.flags:
        click_multiplier *= 0.27
    calendar = [season_mult(day) * dow_mult(day) for day in days]
    volume = min(volume, 7000.0 / sum(calendar))
    opportunity_shares = [
        volume * channel.view_share / (
            session_baseline(*segment, channel) * channel.delivery_rate * channel.click_rate
        )
        for channel in TRAFFIC_CHANNELS
    ]
    plan = []
    for day, calendar_factor in zip(days, calendar):
        channels = []
        for channel, share in zip(TRAFFIC_CHANNELS, opportunity_shares):
            sessions = demand[(*segment, day, channel.source)]
            opportunities = stochastic_round(rng, sessions * min(1.0, share * rng.uniform(0.82, 1.18)))
            selected = stochastic_round(rng, opportunities * channel.delivery_rate)
            errors = stochastic_round(rng, selected * (1 - delivery_multiplier))
            impressions = selected - errors
            linked_views = stochastic_round(rng, impressions * channel.click_rate * click_multiplier)
            channels.append(ChannelTraffic(opportunities, impressions, linked_views, errors))
        direct_views = stochastic_round(rng, volume * calendar_factor * DIRECT_VIEW_SHARE * rng.uniform(0.8, 1.2))
        traffic = DailyTraffic(tuple(channels), direct_views)
        applies = stochastic_round(rng, (traffic.views or 0) * v.apply_rate)
        plan.append((day, traffic, applies))
    return plan


def company_map(companies: list[Company]) -> dict[str, Company]:
    return {c.company_id: c for c in companies}


def simulate_market(seed: int, vacs: list[Vac], companies: list[Company], pool: list[Cand], demand: MarketDemand) -> None:
    by_id = company_map(companies)
    for v in vacs:
        rng = random.Random(f"{seed}:{v.vacancy_id}")
        plan = plan_traffic_and_applies(random.Random(f"{seed}:{v.vacancy_id}:traffic"), v, demand)
        slots = [day for day, _, applies in plan for _ in range(applies)]
        company = by_id[v.company_id]
        # A fresh proposal sample keeps candidate selection proportional to the
        # planned applications instead of scanning the whole market per vacancy.
        shortlist = rng.sample(pool, min(len(pool), max(480, 10 * len(slots)))) if slots else []
        indexes = weighted_indexes(rng, [apply_weight(c, v) for c in shortlist], len(slots))
        raws = []
        for index, day in zip(indexes, slots):
            applied = datetime(day.year, day.month, day.day, rng.randint(9, 20), rng.randint(0, 59), rng.randint(0, 59))
            raws.append(simulate_raw(rng, v, shortlist[index], applied, company))

        limit = datetime.combine(v.withdraw_on, time(23, 59, 59)) if v.withdraw_on else AS_OF_DT
        hires = [
            r.offer_decision_at for r in raws
            if r.offer_result == "accept" and r.offer_decision_at is not None and r.offer_decision_at <= limit
        ]
        if len(hires) >= v.positions:
            limit = sorted(hires)[v.positions - 1]
            v.status = "closed"
        elif v.withdraw_on:
            v.status = "withdrawn"
        v.closed_at = limit.date() if v.status != "open" else None
        unknown_rate = 0.78 if "status_gap" in v.flags else company.unknown_rate
        v.apps = [a for raw in raws if (a := materialize(raw, limit, rng, unknown_rate)) is not None]
        v.apps.sort(key=lambda a: (a.applied_at, a.cand.candidate_id))
        v.traffic = {day: traffic for day, traffic, _ in plan if day <= limit.date()}
        if "missing_exposure" in v.flags:
            missing = 1.0 if "recently_published" in v.flags else 0.82
            for day, traffic in v.traffic.items():
                if rng.random() < missing:
                    first = day.day % 2
                    channels = tuple(
                        replace(channel, impressions=None) if index == first else replace(channel, linked_views=None)
                        for index, channel in enumerate(traffic.channels)
                    )
                    v.traffic[day] = DailyTraffic(channels, traffic.direct_views if first else None)
        v.recruiter_hours = response_hours(v)


def response_hours(v: Vac) -> float | None:
    samples = [
        (a.first_hr_action_at - a.applied_at).total_seconds() / 3600.0
        for a in v.apps if a.first_hr_action_at is not None
    ]
    return sum(samples) / len(samples) if samples else None


def problem_labels(v: Vac, company: Company, shares: dict[str, float]) -> list[str]:
    labels: list[str] = []
    if "salary_low" in v.flags:
        labels.extend(["salary_below_market", "salary_mismatch"])
    if office_penalty(v, shares):
        labels.append("no_remote")
    if "weak_text" in v.flags:
        labels.append("weak_text")
    if "inflated" in v.flags:
        labels.append("inflated_requirements")
    if "slow" in v.flags:
        labels.append("slow_recruiter")
    if "ignores" in v.flags:
        labels.append("hr_ignores")
    if company.low_rating:
        labels.append("low_company_rating")
    if "misleading" in v.flags:
        labels.append("misleading_text")
    if "strict" in v.flags:
        labels.append("screening_filter_too_strict")
    if company.low_status or "status_gap" in v.flags:
        labels.append("low_status_coverage")
    if "low_visibility" in v.flags:
        labels.append("low_visibility")
    if v.flags & {"low_visibility", "platform_delivery_failure"}:
        labels.append("platform_delivery_failure")
    if (v.role, v.grade, v.city) == DEMAND_SLUMP_SEGMENT and sum(
        day >= DEMAND_SLUMP_START for day in v.traffic
    ) * 2 >= len(v.traffic):
        labels.append("low_search_demand")
    if "low_listing_ctr" in v.flags:
        labels.append("low_listing_ctr")
    if "missing_exposure" in v.flags:
        labels.append("insufficient_exposure_data")
    if "recently_published" in v.flags:
        labels.append("recently_published")
    if v.status == "withdrawn":
        labels.append("withdrawn_requisition")
    if "unattributed_attraction" in v.flags:
        labels.append("low_conversion_unattributed")
    return [label for label in PROBLEM_ORDER if label in labels]


def b(value: bool) -> str:
    return "true" if value else "false"


def f4(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.4f}"


def f1(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.1f}"


def dt(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.strftime("%Y-%m-%dT%H:%M:%S")


TABLE_FIELDS = {
    "companies": ("company_id", "name", "industry", "size", "rating"),
    "vacancies": (
        "vacancy_id", "company_id", "role", "grade", "city", "remote",
        "salary_from", "salary_to", "published_at", "closed_at", "status",
        "description", "has_salary_in_text", "mentions_remote", "mentions_stack",
        "mentions_growth", "description_len", "recruiter_avg_response_hours", "positions", "salary_shown_in_card",
    ),
    "candidates": (
        "candidate_id", "role", "grade", "experience_years", "city", "remote_pref",
        "expected_salary", "skills", "resume_quality", "adjacent_specialization", "resume_summary",
    ),
    "applications": (
        "application_id", "vacancy_id", "candidate_id", "applied_at",
        "first_hr_action_at", "status", "status_updated_at", "status_is_known", "withdrawn_reason",
    ),
    "application_events": ("application_id", "event_type", "event_at"),
    "vacancy_daily": ("vacancy_id", "date", "views", "impressions"),
    "vacancy_traffic_daily": (
        "vacancy_id", "date", "source", "eligible_opportunities", "impressions", "linked_views", "direct_views",
        "serving_errors",
    ),
    "market_demand_daily": ("role", "grade", "city", "date", "source", "sessions"),
    "funnel_daily": (
        "vacancy_id", "date", "views", "applies", "invites", "interviews", "offers",
        "hires", "rejects_by_company", "rejects_by_candidate", "impressions",
    ),
    "vacancy_applicant_profile": (
        "vacancy_id", "n_applies", "share_relevant", "share_overqualified",
        "share_underqualified", "share_salary_above_range", "share_unprocessed_7d",
        "median_hours_to_first_action", "share_status_known",
    ),
    "candidate_feedback": ("vacancy_id", "date", "stage", "rating", "text", "candidate_id"),
    "market_benchmarks": (
        "role", "grade", "city", "median_salary", "p25", "p75", "median_view_to_apply",
        "median_apply_to_invite", "median_offer_accept", "median_days_to_close",
        "vacancies", "companies", "view_to_apply_sample_size", "apply_to_invite_sample_size",
        "offer_accept_sample_size", "days_to_close_sample_size",
    ),
    "ground_truth": ("vacancy_id", "injected_problems", "realized_signals"),
}


def vacancy_row(v: Vac) -> tuple:
    return (
        v.vacancy_id, v.company_id, v.role, v.grade, v.city, v.remote, v.salary_from, v.salary_to,
        v.published, v.closed_at, v.status, v.description, b(v.has_salary_in_text),
        b(v.mentions_remote), b(v.mentions_stack), b(v.mentions_growth), v.description_len,
        f1(v.recruiter_hours), v.positions, b(v.salary_shown_in_card),
    )


def daily_events(v: Vac) -> dict[date, dict[str, int]]:
    daily: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for app in v.apps:
        for kind, at in app.events:
            if kind in EVENT_FUNNEL:
                daily[at.date()][EVENT_FUNNEL[kind]] += 1
    return daily


def build_benchmarks(vacs: list[Vac]) -> Iterable[tuple]:
    grouped: dict[tuple[str, str, str], list[Vac]] = defaultdict(list)
    for v in vacs:
        if v.company_id != DEMO_ID and v.status != "withdrawn":
            grouped[(v.role, v.grade, v.city)].append(v)
    for group_key, group in sorted(grouped.items()):
        mids, v2a, a2i, accepted, days = [], [], [], [], []
        for v in group:
            mids.append((v.salary_from + v.salary_to) / 2)
            measured_days = {day: traffic.views for day, traffic in v.traffic.items() if traffic.views is not None}
            views = sum(measured_days.values())
            measured_applies = sum(app.applied_at.date() in measured_days for app in v.apps)
            invites = sum(any(kind == "invited" for kind, _ in app.events) for app in v.apps)
            known_offers = [app for app in v.apps if app.status in ("hired", "offer_declined")]
            if views >= 40:
                v2a.append(measured_applies / views)
            if len(v.apps) >= 8:
                a2i.append(invites / len(v.apps))
            if len(known_offers) >= 3:
                accepted.append(sum(app.status == "hired" for app in known_offers) / len(known_offers))
            if v.closed_at:
                days.append((v.closed_at - v.published).days)
        yield (
            *group_key, round(_median(mids)), round(percentile(mids, 0.25)), round(percentile(mids, 0.75)),
            f4(_median(v2a)) if v2a else None, f4(_median(a2i)) if a2i else None,
            f4(_median(accepted)) if accepted else None, f1(_median(days)) if days else None,
            len(group), len({v.company_id for v in group}), len(v2a), len(a2i), len(accepted), len(days),
        )


def profile_row(v: Vac) -> tuple:
    n = len(v.apps)
    if not n:
        return (v.vacancy_id, 0, None, None, None, None, None, None, None)

    buckets = [profile_bucket(a.cand, v) for a in v.apps]
    above = sum(a.cand.expected_salary > v.salary_to for a in v.apps)
    end_at = datetime.combine(v.closed_at or AS_OF, time(23, 59, 59))
    seven_days = timedelta(days=7)
    eligible = [a for a in v.apps if end_at - a.applied_at >= seven_days]
    unprocessed = sum(
        not any(
            kind in ("invited", "rejected_screening") and at - a.applied_at <= seven_days
            for kind, at in a.events
        )
        for a in eligible
    )
    action_hours = [
        (a.first_hr_action_at - a.applied_at).total_seconds() / 3600.0
        for a in v.apps if a.first_hr_action_at is not None
    ]
    return (
        v.vacancy_id, n, f4(buckets.count("relevant") / n), f4(buckets.count("over") / n),
        f4(buckets.count("under") / n), f4(above / n),
        f4(unprocessed / len(eligible)) if eligible else None,
        f1(_median(action_hours)) if action_hours else None, f4(sum(a.status_is_known for a in v.apps) / n),
    )


def realized_signals(v: Vac, profile: tuple) -> str:
    measured = {day: traffic.views for day, traffic in v.traffic.items() if traffic.views is not None}
    views = sum(measured.values())
    measured_applies = sum(app.applied_at.date() in measured for app in v.apps)
    invites = [app for app in v.apps if any(kind == "invited" for kind, _ in app.events)]
    expected_views = baseline_daily_views(v) * sum(season_mult(day) * dow_mult(day) for day in measured)
    return json.dumps({
        "observed_view_days": len(measured),
        "active_days": len(v.traffic),
        "views_vs_simulated_baseline": round(views / expected_views, 4) if expected_views else None,
        "observed_view_to_apply": round(measured_applies / views, 4) if views else None,
        "observed_applies": len(v.apps),
        "observed_invites": len(invites),
        "observed_hires": sum(app.status == "hired" for app in v.apps),
        "share_relevant": float(profile[2]) if profile[2] is not None else None,
        "share_unprocessed_7d": float(profile[6]) if profile[6] is not None else None,
        "avg_hours_to_first_action": round(v.recruiter_hours, 1) if v.recruiter_hours is not None else None,
        "post_invite_status_coverage": round(sum(app.status_is_known for app in invites) / len(invites), 4)
        if invites else None,
    }, separators=(",", ":"))


def build_feedback(
    rng: random.Random, vacs: list[Vac], by_company: dict[str, Company], factor: float,
) -> Iterable[tuple]:
    catalog = {
        "slow": ("скрининг", 2, [
            "Долго не отвечали после отклика.",
            "Приглашение пришло почти через неделю, я уже вышел в другое место.",
            "На письмо пришлось напоминать самому.",
            "Слот на интервью предложили, когда я уже принял другой оффер.",
        ]),
        "ignores": ("отклик", 1, [
            "Отклик висит без ответа вторую неделю.",
            "Долго не отвечали, снял отклик.",
            "Написал повторно, тишина.",
            "Вакансия открыта, но рекрутер так и не вышел на связь.",
        ]),
        "salary": ("оффер", 2, [
            "Зарплата не та, что в вакансии.",
            "На звонке вилка оказалась ниже цифр на карточке.",
            "Оффер ниже того, на что я откликался.",
            "Вилка заметно ниже рынка по этой роли.",
        ]),
        "inflated": ("отклик", 2, [
            "Для junior просят опыт от 3 лет.",
            "В заголовке junior, в требованиях три года коммерции.",
            "Уровень не сходится с требованиями.",
        ]),
        "misleading": ("скрининг", 2, [
            "По заголовку ждал один грейд, на созвоне задачи другие.",
            "Текст размытый: непонятно, junior это или middle.",
            "Требования не совпали с заголовком.",
        ]),
        "weak": ("отклик", 2, [
            "Из текста непонятно, чем вообще заниматься.",
            "Длинное описание без стека, зарплаты и формата.",
            "Канцелярит, по вакансии нельзя понять условия.",
        ]),
        "rating": ("оффер", 2, [
            "Отказался от оффера: по отзывам в компании текучка.",
            "На интервью нормально, но рейтинг работодателя смутил.",
            "Почитал отзывы кандидатов и не стал принимать оффер.",
        ]),
        "remote": ("отклик", 3, [
            "Для этой роли нет удалёнки, из-за этого не пошёл дальше.",
            "Офис каждый день, хотя по рынку роль уже удалённая.",
        ]),
        "good": ("интервью", 5, [
            "Рекрутер ответил на следующий день.",
            "Задачи на интервью совпали с текстом вакансии.",
            "Вилка на созвоне та же, что в карточке.",
            "Короткий скрининг и понятный следующий шаг.",
        ]),
    }
    catalog.update({
        "visibility": ("отклик", 3, [
            "Нашёл позицию только через поиск по названию компании.",
            "Вакансию прислал знакомый. В подборке по моей роли она не появлялась.",
            "Не видел эту роль в рекомендациях, хотя подписан на похожие вакансии.",
        ]),
        "strict": ("скрининг", 3, [
            "В форме просили приложить портфолио. У меня были примеры задач в резюме.",
            "Получил отказ после анкеты, до созвона не дошли.",
            "После отклика рекрутер попросил отдельно перечислить проекты из резюме.",
        ]),
        "closure": ("отклик", 3, [
            "Подал заявку и через несколько дней увидел, что набор остановили.",
            "Роль сняли из поиска. Пока жду, когда возобновят подбор.",
            "Получил письмо о паузе в наборе на эту позицию.",
        ]),
        "neutral": ("отклик", 4, [
            "Отклик отправился с первого раза, подтверждение пришло на почту.",
            "Уточнил у знакомого, на какую команду открыт набор.",
            "При отклике попросили заполнить короткую анкету.",
            "Ссылку на описание сохранил, чтобы сверить задачи перед звонком.",
        ]),
        "good_apply": ("отклик", 5, [
            "По описанию понял, какие задачи будут в первый месяц.",
            "Грейд и формат работы нашёл сразу в карточке.",
            "В описании привели пример задачи, мне такая работа знакома.",
        ]),
        "salary_apply": ("отклик", 2, [
            "Перед откликом сравнил вилки по этой роли. Здесь ожидал сумму выше.",
            "Уточнил вилку при отклике, но рассчитываю на более высокий оклад.",
            "Указал ожидания в анкете. Они выше условий по этой позиции.",
        ]),
    })
    stage_events = {
        "отклик": {"applied"},
        "скрининг": {"viewed_by_hr", "rejected_screening", "invited"},
        "интервью": {"interviewed"},
        "оффер": {"offered"},
    }
    flag_themes = {
        "slow": "slow", "ignores": "ignores", "salary_low": "salary",
        "inflated": "inflated", "misleading": "misleading", "weak_text": "weak",
        "no_remote_story": "remote", "strict": "strict", "low_visibility": "visibility",
    }
    for v in vacs:
        if not v.apps:
            continue
        themes = [theme for flag, theme in flag_themes.items() if flag in v.flags]
        if by_company[v.company_id].low_rating:
            themes.append("rating")
        # Voluntary participation varies by vacancy, stage and experience. These are
        # simulation assumptions, independent of employer identity and review quotas.
        propensity = rng.uniform(0.018, 0.074) * factor
        respondents = set()
        rows = []
        close = v.closed_at or AS_OF
        for app in v.apps:
            candidate_id = app.cand.candidate_id
            if candidate_id in respondents:
                continue
            stages = {stage: [at.date() for kind, at in app.events
                              if kind in events and at.date() <= close]
                      for stage, events in stage_events.items()}
            if not stages["отклик"]:
                continue
            probability = propensity * (1.4 if stages["интервью"] else 1.0)
            if rng.random() >= probability:
                continue
            ordinary = "good" if stages["интервью"] else "good_apply"
            options = []
            for theme in themes:
                if theme == "salary" and not stages["оффер"]:
                    theme = "salary_apply"
                if stages[catalog[theme][0]]:
                    options.append(theme)
            theme = rng.choice(options) if options and rng.random() < 0.52 else rng.choice((ordinary, "neutral"))
            stage, rating, texts = catalog[theme]
            start = rng.choice(stages[stage])
            when = start + timedelta(days=rng.randint(0, min(4, (close - start).days)))
            rating = int(clamp(rating + rng.choice((-1, 0, 0, 1)), 1, 5))
            rows.append((v.vacancy_id, when, stage, rating, rng.choice(texts), candidate_id))
            respondents.add(candidate_id)
        yield from sorted(rows)


def mark_remote_stories(vacs: list[Vac], shares: dict[str, float]) -> None:
    for v in vacs:
        if office_penalty(v, shares):
            v.flags.add("no_remote_story")


def validate(
    vacs: list[Vac], companies: list[Company], candidates: list[Cand], size: DatasetSize, demand: MarketDemand,
) -> list[str]:
    errors = []
    if (len(companies), len(vacs), len(candidates)) != (size.companies, size.vacancies, size.candidates):
        errors.append("dataset size differs from the selected preset")
    reached_companies = {v.company_id for v in vacs}
    if reached_companies != {c.company_id for c in companies}:
        errors.append("company missing from vacancy cohort")
    if sum(v.company_id == DEMO_ID for v in vacs) != len(demo_specs()):
        errors.append("demo cohort size differs from its specification")
    for v in vacs:
        end = v.closed_at or AS_OF
        if list(v.traffic) != list(daterange(v.published, end)):
            errors.append(f"{v.vacancy_id} exposure dates differ from the active period")
        if not 80 <= words(v.description) <= 250:
            errors.append(f"{v.vacancy_id} invalid vacancy description length")
        if len({a.cand.candidate_id for a in v.apps}) != len(v.apps):
            errors.append(f"{v.vacancy_id} duplicate candidate applications")
        hires = sum(a.status == "hired" for a in v.apps)
        if hires > v.positions or (v.status == "closed") != (hires == v.positions) or (v.status == "withdrawn" and hires):
            errors.append(f"{v.vacancy_id} vacancy status and recorded hires disagree")
        daily = daily_events(v)
        for day, traffic in v.traffic.items():
            views = traffic.views
            if views is not None and views < daily[day]["applies"]:
                errors.append(f"{v.vacancy_id} applies exceed the available views on {day}")
            for source, channel in zip(TRAFFIC_CHANNELS, traffic.channels, strict=True):
                sessions = demand[(v.role, v.grade, v.city, day, source.source)]
                if not 0 <= channel.eligible_opportunities <= sessions:
                    errors.append(f"{v.vacancy_id} invalid opportunities on {day} in {source.source}")
                if channel.impressions is not None:
                    if not 0 <= channel.impressions <= channel.eligible_opportunities - channel.serving_errors:
                        errors.append(f"{v.vacancy_id} invalid impressions on {day} in {source.source}")
                    if channel.linked_views is not None and not 0 <= channel.linked_views <= channel.impressions:
                        errors.append(f"{v.vacancy_id} invalid linked views on {day} in {source.source}")
        for a in v.apps:
            if a.events[0] != ("applied", a.applied_at):
                errors.append(f"{v.vacancy_id} application missing its opening event")
            if not v.published <= a.applied_at.date() <= end or a.events[-1][1].date() > end:
                errors.append(f"{v.vacancy_id} events extend beyond the active period")
            if any(right[1] < left[1] for left, right in zip(a.events, a.events[1:])):
                errors.append(f"{v.vacancy_id} event timestamps are out of order")
            if a.status_is_known != bool(a.status and a.status_updated_at):
                errors.append(f"{v.vacancy_id} unknown status leaks a final outcome")
    return errors


def write_dataset(
    output: Path, companies: list[Company], vacancies: list[Vac], candidates: list[Cand],
    shares: dict[str, float], rng: random.Random, feedback_factor: float, demand: MarketDemand,
) -> dict[str, int]:
    output.mkdir(parents=True, exist_ok=True)
    counts = dict.fromkeys(TABLE_FIELDS, 0)
    by_company = company_map(companies)
    with ExitStack() as files:
        writers = {}
        for table, fields in TABLE_FIELDS.items():
            file = files.enter_context((output / f"{table}.csv").open("w", encoding="utf-8", newline=""))
            writers[table] = csv.writer(file, lineterminator="\n")
            writers[table].writerow(fields)

        def emit(table: str, row: tuple) -> None:
            writers[table].writerow(row)
            counts[table] += 1

        for c in companies:
            emit("companies", (c.company_id, c.name, c.industry, c.size, f"{c.rating:.1f}"))
        for c in candidates:
            emit("candidates", (
                c.candidate_id, c.role, c.grade, c.experience_years, c.city, c.remote_pref,
                c.expected_salary, c.skills, c.resume_quality,
                c.adjacent_role if c.adjacent_role != c.role else None, c.resume_summary,
            ))
        for segment_day_source, sessions in demand.items():
            emit("market_demand_daily", (*segment_day_source, sessions))
        for v in vacancies:
            profile = profile_row(v)
            emit("vacancies", vacancy_row(v))
            emit("ground_truth", (
                v.vacancy_id, ";".join(problem_labels(v, by_company[v.company_id], shares)), realized_signals(v, profile),
            ))
            emit("vacancy_applicant_profile", profile)
            daily = daily_events(v)
            for day, traffic in v.traffic.items():
                views, impressions = traffic.views, traffic.impressions
                emit("vacancy_daily", (v.vacancy_id, day, views, impressions))
                for source, channel in zip(TRAFFIC_CHANNELS, traffic.channels, strict=True):
                    emit("vacancy_traffic_daily", (
                        v.vacancy_id, day, source.source, channel.eligible_opportunities, channel.impressions,
                        channel.linked_views, None, channel.serving_errors,
                    ))
                emit("vacancy_traffic_daily", (v.vacancy_id, day, "direct", None, None, None, traffic.direct_views, None))
                emit("funnel_daily", (
                    v.vacancy_id, day, views, *(daily[day].get(key, 0) for key in TABLE_FIELDS["funnel_daily"][3:-1]),
                    impressions,
                ))
            for app in v.apps:
                application_id = f"a{counts['applications'] + 1:07d}"
                emit("applications", (
                    application_id, v.vacancy_id, app.cand.candidate_id, dt(app.applied_at),
                    dt(app.first_hr_action_at), app.status, dt(app.status_updated_at),
                    b(app.status_is_known), app.withdrawn_reason,
                ))
                for kind, at in app.events:
                    emit("application_events", (application_id, kind, dt(at)))
        for row in build_benchmarks(vacancies):
            emit("market_benchmarks", row)
        for row in build_feedback(rng, vacancies, by_company, feedback_factor):
            emit("candidate_feedback", row)
    return counts


def write_readme(output: Path, mode: str, seed: int, counts: dict[str, int], vacancies: list[Vac]) -> None:
    details = {
        "companies": "Компании, размеры, отрасли и рейтинг работодателя.",
        "vacancies": "Условия, текст и даты вакансий. Среднее время реакции рассчитано по наблюдаемым действиям.",
        "candidates": "Синтетические анкеты кандидатов, включая тех, кто не подавал отклик.",
        "applications": "Связь кандидата с вакансией и последний известный статус отклика.",
        "application_events": "Наблюдаемые переходы воронки на уровне отклика. Время событий местное.",
        "vacancy_daily": "Суммарные показы и просмотры вакансии по дням между открытием и завершением включительно.",
        "vacancy_traffic_daily": "Дневные счётчики показов и просмотров по источнику. Данные сервера о доступных показах и сбоях.",
        "market_demand_daily": "Независимый счётчик сессий кандидатов по роли, грейду, городу и источнику до подбора вакансий.",
        "funnel_daily": "Показы и просмотры из vacancy_daily, дневные счётчики переходов из application_events.",
        "vacancy_applicant_profile": "Профиль откликнувшихся по данным анкет, откликов и событий.",
        "candidate_feedback": "Добровольные синтетические отзывы участников найма. Не более одного на кандидата и вакансию. Участие вероятностное, после интервью вероятность выше.",
        "market_benchmarks": "Распределение зарплаты и медианы показателей по комбинации роли, грейда и города.",
        "ground_truth": "Сценарии симуляции для оценки диагностики. Доступ только оценщику.",
    }
    table = "\n".join(f"| `{name}.csv` | {count:,} | {details[name]} |" for name, count in counts.items())
    statuses = {s: sum(v.status == s for v in vacancies) for s in ("open", "closed", "withdrawn")}
    text = f"""# Синтетический рынок Changellenge

Режим `{mode}`, seed {seed}, период с {PERIOD_START} по {AS_OF} включительно. Портфель «Вектор Групп» (`c01`) содержит 18 вакансий. В срезе {statuses['open']:,} открытых вакансий, {statuses['closed']:,} закрытых наймом и {statuses['withdrawn']:,} снятых работодателем.

```powershell
python -X utf8 generate.py --size full --seed 42
python -X utf8 generate.py --size small --out-dir data-small
```

| Файл | Строки | Данные |
| --- | ---: | --- |
{table}

CSV в UTF-8. Даты и время соответствуют ISO 8601. Суммы указаны в рублях за месяц до вычета налогов. Доли хранятся в диапазоне от 0 до 1. Пустая ячейка означает отсутствие наблюдения. Ноль означает, что зафиксировано отсутствие событий. Признаки хранятся как `true` и `false`.

## Связи и расчёт

- `vacancies.company_id` ссылается на `companies.company_id`. `applications` связывает вакансию и кандидата. `application_events.application_id` ссылается на отклик. Остальные таблицы вакансий связываются по `vacancy_id`.
- Поле `positions` хранит число открытых мест по заявке. Вакансия `open` может содержать наймы, пока остаются свободные места. Статус `closed` означает, что все места заполнены. `withdrawn` означает прекращение подбора без найма. Поле `closed_at` хранит дату завершения для обоих завершённых статусов.
- `salary_shown_in_card` показывает, видна ли вилка в карточке результатов поиска и рекомендаций. `has_salary_in_text` относится к полному описанию вакансии.
- `vacancy_traffic_daily` содержит одну строку на вакансию, день и источник. Для `search` и `recommendation` поля `eligible_opportunities` и `serving_errors` хранят подходящие для показа сессии и сессии с ошибкой выдачи. Поля `impressions` и `linked_views` хранят измеренные показы и связанные с ними просмотры. Один показ даёт максимум один связанный просмотр. Для `direct` применяется поле `direct_views`.
- Трекинг показов и связанных просмотров может терять события независимо. CTR делит сумму `linked_views` на сумму `impressions` по тем источникам и дням, где измерены оба счётчика. Доля доставки использует пары `impressions` и `eligible_opportunities` по тем же правилам. В `vacancy_daily` сумма показов требует двух счётчиков показов, а сумма просмотров требует двух счётчиков связанных просмотров и счётчика прямых просмотров.
- `market_demand_daily` содержит одну строку на роль, грейд, город, день и источник. `sessions` хранит число сессий кандидатов в этом сегменте до подбора вакансий. Доступны `search` и `recommendation`. Одна сессия может подходить для показа нескольких вакансий. Спрос на сегмент измеряет поле `sessions`.
- В истории отклика возможны `applied`, `viewed_by_hr`, `rejected_screening`, `invited`, `interviewed`, `rejected_interview`, `offered`, `offer_declined`, `hired` и `withdrawn`. При `status_is_known=false` история доступна до приглашения включительно. Поля `status`, `status_updated_at` и `withdrawn_reason` в таком отклике пустые.
- Релевантный кандидат соответствует роли и грейду. Для junior модель допускает опыт от 0 до 2 лет, для middle от 2 до 5, для senior от 5 до 12. Анкеты с другой ролью остаются в знаменателе. Метрика `share_unprocessed_7d` учитывает только заявки, которым к завершению вакансии или среза исполнилось семь дней. Просмотр анкеты без приглашения или отказа на скрининге считается необработанным откликом.
- `market_benchmarks` исключает «Вектор Групп» и снятые вакансии. В конверсии просмотров учитываются отклики на дни с измеренными просмотрами. Для конверсии в отклик нужно от 40 измеренных просмотров, для приглашения от 8 откликов, для принятия оффера от 3 известных решений. Численность выборки указана отдельно для каждой метрики.
- В `ground_truth.csv` поле `injected_problems` описывает причины, заданные при симуляции. Поле `realized_signals` содержит JSON с фактическими показателями и отношением измеренных просмотров к расчётным просмотрам для той же роли, формата и дат при обычном трафике. Используйте эти поля для оценки диагностики. Числовые показатели описывают то, что произошло в конкретном прогоне.
"""
    (output / "README.md").write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", choices=SIZES, default="full", help="dataset preset")
    parser.add_argument("--seed", type=int, default=SEED, help="random seed")
    parser.add_argument("--out-dir", type=Path, default=DATA, help="output directory")
    args = parser.parse_args()
    size = SIZES[args.size]
    rng = random.Random(args.seed)
    companies = build_companies(rng, size.companies)
    vacancies = build_vacancies(rng, companies, size.vacancies)
    medians = assign_salaries(rng, vacancies)
    shares = remote_share(vacancies)
    mark_remote_stories(vacancies, shares)
    card_rng = random.Random(f"{args.seed}:card")
    for v in vacancies:
        if v.company_id != DEMO_ID:
            v.salary_shown_in_card = card_rng.random() >= 0.12
        v.description = build_description(rng, v)
        apply_text_features(v)
        v.apply_rate = conversion(v, medians, shares, rng)

    candidates = build_candidates(rng, size.candidates)
    demand = build_market_demand(random.Random(f"{args.seed}:market-demand"))
    simulate_market(args.seed, vacancies, companies, candidates, demand)
    errors = validate(vacancies, companies, candidates, size, demand)
    if errors:
        for error in errors[:40]:
            print(error, file=sys.stderr)
        raise SystemExit(f"{len(errors)} validation errors")
    feedback_rng = random.Random(f"{args.seed}:feedback")
    counts = write_dataset(args.out_dir, companies, vacancies, candidates, shares, feedback_rng, size.feedback_factor, demand)
    write_readme(args.out_dir, args.size, args.seed, counts, vacancies)
    print(" ".join(f"{name}={count}" for name, count in counts.items()))
    print("validation ok")


if __name__ == "__main__":
    main()
