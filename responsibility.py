"""Route a measured deviation to a check, using only observable evidence."""
from dataclasses import dataclass, field


def percent(value, decimals=0):
    return f"{100 * value:.{decimals}f} %".replace(".", ",")


@dataclass
class Advice:
    owner: str = "unknown"
    evidence: list[str] = field(default_factory=list)
    hypotheses: list[str] = field(default_factory=list)
    needed: list[str] = field(default_factory=list)
    employer: str | None = None
    platform: str | None = None


def traffic_advice(obs, bench, details):
    a = Advice()
    v, q = obs.values, obs.quality
    def ratio_to_market(key):
        if details[key]["eligible"] and bench[key]:
            return v[key] / bench[key]
        return None
    imp = ratio_to_market("impressions_per_day")
    ctr = ratio_to_market("linked_ctr")
    delivery = ratio_to_market("delivery_rate")
    opportunities = ratio_to_market("opportunities_per_day")
    errors = v["serving_error_rate"]
    failure = (delivery is not None and delivery < 0.72 and details["serving_error_rate"]["eligible"]
               and errors >= max(0.08, bench["serving_error_rate"] + 0.05))
    demand = (q["previous_segment_days"] >= 14 and q["segment_days"] >= max(7, obs.age * 0.75)
              and q["previous_segment_sessions"] and q["segment_sessions"] <= 0.70 * q["previous_segment_sessions"])
    low_ctr = ctr is not None and ctr < 0.68
    missing_card_salary = obs.row.get("salary_shown_in_card") == "false"
    weak_preview = low_ctr and missing_card_salary
    if failure:
        a.owner = "platform"
        a.evidence.append(f"Карточку показали в {percent(v['delivery_rate'])} подходящих выдач при ориентире {percent(bench['delivery_rate'])}.")
        a.evidence.append(f"Ошибка выдачи зарегистрирована в {percent(errors)} возможностей показа.")
        a.platform = "Проверьте ошибки выдачи по источникам и восстановите доставку карточки."
        a.needed.append("Журналы ошибок поиска и рекомендаций по датам публикации.")
    if imp is not None:
        a.evidence.append(f"Показы за день — {v['impressions_per_day']:.0f}, у аналогов — {bench['impressions_per_day']:.0f}.")
    if ctr is not None:
        a.evidence.append(f"Связанный CTR — {percent(v['linked_ctr'], 1)}, у аналогов — {percent(bench['linked_ctr'], 1)}.")
    if weak_preview:
        a.owner = "shared"
        a.evidence.append("В превью отсутствует зарплата. Влияние этого поля на переходы пока неизвестно.")
        a.employer = "Сверьте зарплату в заполненной вакансии с тем, что видно в поиске."
        a.needed.append("Результаты сравнения вариантов превью в одинаковых источниках и аудиториях.")
    if low_ctr:
        a.hypotheses.extend(["На выбор карточки могут влиять заголовок, вилка и формат в превью.",
                             "Категория выдачи или аудитория рекомендаций могут расходиться с профилем роли."])
        if not weak_preview:
            a.employer = "Сверьте заголовок, вилку и формат в превью с условиями вакансии."
        if not failure:
            a.platform = ("Проверьте, как зарплата из вакансии отображается в поиске." if weak_preview else
                          "Сверьте рубрику и аудиторию показов в поиске и рекомендациях.")
        a.needed.append("CTR по позиции показа, запросу и профилю аудитории.")
    if demand:
        a.evidence.append(f"В сегменте {q['segment_sessions']:.0f} сессий в типичный день, до публикации — {q['previous_segment_sessions']:.0f}.")
        healthy_delivery = delivery is not None and delivery >= 0.85
        if (not failure and not low_ctr and ctr is not None and ctr >= 0.8 and healthy_delivery
                and opportunities is not None and opportunities < 0.7):
            a.owner = "external"
            a.evidence.insert(0, a.evidence.pop())
            a.employer = "Сверьте срок подбора с текущим спросом в сегменте."
            a.platform = "Проверьте динамику сессий сегмента за следующую полную неделю."
        a.hypotheses.append("Сезонность или изменение числа активных кандидатов может ограничивать охват.")
    if a.owner == "unknown" and not low_ctr:
        a.platform = "Сверьте показы, переходы и доступные показы по источникам."
    if imp is None or ctr is None:
        if not a.evidence:
            views = v["views_per_day"]
            a.evidence.append(f"Просмотры за день — {views:.1f}. Причина слабого трафика неизвестна."
                              if views is not None else "Данных для сравнения показов и переходов пока мало.")
        a.needed.append("Показы и связанные переходы по источнику и дню, сопоставимые по роли, грейду, городу и возрасту вакансии.")
    if not low_ctr:
        a.hypotheses.append("Возможны ограниченный спрос, настройки подбора аудитории или потери при выдаче.")
    if not demand and not low_ctr and not failure:
        a.needed.append("Сессии сегмента до и после публикации, возможности показа и ошибки доставки.")
    if weak_preview:
        openings = f"Карточку открыли после {percent(v['linked_ctr'], 1)} показов, у аналогов — {percent(bench['linked_ctr'], 1)}."
        coverage = f" Показы состоялись в {percent(v['delivery_rate'])} подходящих выдач вместо {percent(bench['delivery_rate'])}." if failure else " Зарплата в превью не видна."
        a.evidence.insert(0, openings + coverage)
    return a


def process_advice(obs, metric):
    a = Advice()
    q, f = obs.quality, obs.funnel
    reasons = q["withdrawal_reasons"]
    if metric in {"median_hours_to_first_action", "share_unprocessed_7d"}:
        late = reasons["withdrawn"].get("долго не отвечали", 0)
        a.evidence = [f"Первый разбор в кабинете зарегистрирован у {q['responses_observed']} из {f['applies']} откликов."]
        a.hypotheses = ["Возможны очередь у рекрутера, контакт по телефону или в другой системе, задержка передачи события."]
        a.employer = ("Сверьте очередь с перепиской и свяжитесь с теми, кто ещё ждёт."
                      if q["observed_waiting_candidates"] else
                      "Сверьте время контакта в переписке и время первого действия в кабинете.")

        a.platform = "Сверьте время событий кабинета и загрузки из системы подбора."
        a.needed = ["Время первого контакта в почте, телефонии и системе подбора."]
        if late:
            a.owner = "employer"
            a.evidence.append(f"В {late} случаях при снятии отклика кандидат указал, что долго ждал ответа.")
        return a
    if metric in {"screening_quality_gap", "relevant_invite_rate"}:
        a.evidence = [f"Зарегистрировано {q['screening_subgroups']['high']['decisions'] + q['screening_subgroups']['other']['decisions']} решений по совпадающим профилям с оценкой оформления."]
        a.hypotheses = ["На приглашение могут влиять рабочие навыки, критерии отбора и состав полученных резюме.",
                        "Группы различаются по признакам, которых нет в анкете. Для отклонённых кандидатов результат интервью неизвестен."]
        a.needed = ["Задокументированные критерии и независимая повторная оценка образца приглашений и отказов."]
        a.employer = "Сверьте причины приглашений и отказов с критериями роли."
        a.platform = "Проверьте, какие признаки резюме видны рекрутеру при скрининге."
        return a
    if metric == "offer_accept":
        a.evidence = [f"Известных решений по офферам — {q['observed_offer_decisions']}, зарегистрированных отказов — {f['offer_declined']}."]
        a.hypotheses = ["Возможны другой оффер, сроки решения или расхождение с обсуждёнными условиями."]
        a.employer = "Уточните у кандидатов причины отказов по завершённым офферам."
        a.needed = ["Причины отказов, условия письменного оффера и обещанные условия."]
        salary = reasons["offer_declined"].get("зарплата не та", 0)
        if salary:
            a.owner = "employer"
            a.evidence.append(f"В {salary} отказах от оффера кандидат указал расхождение по зарплате.")
            a.employer = "Сверьте условия этих офферов с суммой, которую обсуждали с кандидатами."
        return a
    return Advice(evidence=[f"Зрелых наблюдений с известным статусом — {obs.bases[metric]}."],
                  hypotheses=["Переход зависит от соответствия критериям, ожиданий кандидата, доступности слотов и качества связи.",
                              "Встреча или решение могли состояться вне кабинета."],
                  employer="Сверьте переписку, слоты и причины решений по последним интервью.",
                  platform="Сверьте доставку приглашений и передачу статусов встреч.",
                  needed=["Журналы доставки приглашений, отметки о встречах, критерии и причины отказов."])


def route(obs, metric, bench, details, context, status):
    q, f = obs.quality, obs.funnel
    if metric in {"opportunities_per_day", "impressions_per_day", "linked_ctr", "views_per_day"}:
        a = traffic_advice(obs, bench, details)
    elif metric == "view_to_apply":
        a = Advice(evidence=[f"На {obs.bases[metric]} просмотров приходится {q['applies_with_views']} откликов."],
                   hypotheses=["Возможны особенности условий, неподходящая аудитория или трудности при отправке формы."],
                   employer="Уточните у специалистов этой роли, что мешает откликнуться.",
                   platform="Проверьте доставку формы отклика и состав трафика.",
                   needed=["Начатые и завершённые формы по источникам, обратная связь читателей."])
        if context:
            a.owner = "employer"
            a.evidence.extend(item[1] for item in context)
            a.employer = context[0][2]
    elif metric == "share_relevant":
        other = obs.profile["share_other_role"]
        a = Advice(evidence=[f"Доля резюме другой профессии — {other:.0%} среди {obs.bases[metric]} заполненных профилей."],
                   hypotheses=["Состав откликов может отражать формулировку роли, рубрику, рекомендации или доступность специалистов на рынке."],
                   employer="Сверьте заголовок и задачи с профилем нужного специалиста.",
                   platform="Проверьте рубрику и источники резюме другой профессии.",
                   needed=["Роль и источник показа, состав доступной аудитории, обратная связь о названии роли."])
        if obs.row.get("grade") == "junior" and "от 3 лет" in obs.row.get("description", "").lower():
            a.owner = "employer"
            a.evidence.append("В junior-вакансии указано требование от трёх лет опыта.")
            a.employer = "Согласуйте заявленный грейд и требование к стажу."
    elif metric:
        a = process_advice(obs, metric)
    elif status == "normal":
        a = Advice(evidence=["Среди измеренных этапов значимого отклонения от ориентиров не обнаружено."],
                   employer="Повторите сравнение после следующей полной недели.")
    else:
        a = Advice(evidence=[f"Измерено {q['days_observed']} из {obs.age} дней просмотров, зрелых откликов — {q['mature_applications']}."],
                   hypotheses=["Короткое окно наблюдений и пропуски событий ограничивают сравнение."],
                   employer="Сверьте поступившие отклики со своей системой подбора.",
                   platform="Проверьте поступление показов, переходов и статусов.",
                   needed=["Полная неделя измерений и сопоставимая выборка по этапу."])
    coverage = q["post_invite_status_coverage"]
    if coverage is not None and coverage < 0.70:
        a.evidence.append(f"После приглашения видны статусы {coverage:.0%} откликов.")
        a.hypotheses.append("Обновления могут оставаться у работодателя или теряться при вводе и передаче статусов площадкой.")
        a.needed.append("Статусы вне кабинета, журнал синхронизации и доступность обновления статуса.")
        a.platform = a.platform or "Проверьте удобство обновления статуса и журнал синхронизации."
        a.employer = a.employer or "Сверьте отсутствующие статусы с фактическими решениями."
    def historical(action):
        if action and obs.row["status"] != "open":
            return "Для следующей публикации " + action[0].lower() + action[1:]
        return action
    a.employer, a.platform = historical(a.employer), historical(a.platform)
    platform_first = (a.owner == "platform" or (not a.employer) or
                      (a.owner == "unknown" and metric is None and status == "insufficient" and obs.coverage < 0.75))
    action = ("Площадке — " + a.platform if platform_first else "Работодателю — " + a.employer)
    return dict(responsibility=a.owner, responsibility_evidence=a.evidence, employer_action=a.employer,
                platform_action=a.platform, additional_data_required=a.needed, hypotheses=a.hypotheses,
                first_action=action)
