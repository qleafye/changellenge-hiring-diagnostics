"use strict";

const vacancyDisplayCopy = (() => {
  const oneDecimal = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const percentage = new Intl.NumberFormat("ru-RU", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const integer = new Intl.NumberFormat("ru-RU");
  const plural = new Intl.PluralRules("ru-RU");
  const percentLabels = {
    "CTR поисковой выдачи и рекомендаций": "linked_ctr",
    "Отношение откликов к просмотрам": "view_to_apply",
    "Принятие офферов с известным решением": "offer_accept",
    "Доля резюме с нужными профессией, уровнем и опытом": "share_relevant",
    "Без решения в кабинете за неделю": "share_unprocessed_7d",
    "Доля приглашений среди рассмотренных совпадающих профилей": "relevant_invite_rate",
    "Интервью за 21 день после приглашения": "invite_to_interview",
    "Офферы за неделю после интервью": "interview_to_offer",
  };
  const screeningLabel = "Разница долей приглашений по оформлению резюме";
  const numberAndPercent = String.raw`\d+(?:[,.]\d+)?\s*%`;
  const numberAndPoints = String.raw`-?\d+(?:[,.]\d+)?\s*п\.\s*п\.`;

  // The public report carries both legacy prose and its numeric inputs.
  function actualValue(vacancy, metric) {
    const detail = vacancy.metric_details?.[metric];
    if (Number.isFinite(detail?.numerator) && Number.isFinite(detail.denominator) && detail.denominator > 0) {
      return detail.numerator / detail.denominator;
    }
    return vacancy.actual_metrics?.[metric];
  }

  function pair(vacancy, metric, format = percentage.format) {
    const values = [actualValue(vacancy, metric), vacancy.benchmark_metrics?.[metric]];
    return values.every(Number.isFinite) ? values.map(format) : null;
  }

  function replacePair(line, source, values) {
    if (!values) return line;
    const tokens = new RegExp(`${source}(, (?:медиана рынка — |ориентир — |у аналогов (?:— )?))${source}`, "u");
    return line.replace(tokens, (_, connector) => `${values[0]}${connector}${values[1]}`);
  }

  function replaceShare(line, value) {
    return Number.isFinite(value) ? line.replace(new RegExp(numberAndPercent, "u"), percentage.format(value)) : line;
  }

  function counted(value, forms) {
    const variant = { one: 0, few: 1, many: 2 }[plural.select(value)] ?? 2;
    return `${integer.format(value)} ${forms[variant]}`;
  }

  function firstActionCopy(vacancy) {
    const { responses_observed: observed, applications_without_action: missing, mature_without_action: mature } = vacancy.quality ?? {};
    const total = vacancy.funnel?.applies;
    const values = pair(vacancy, "median_hours_to_first_action", oneDecimal.format);
    if (!values || ![observed, missing, mature, total].every(Number.isFinite) || total <= 0) return null;
    let missingCopy = "";
    if (missing === 1) {
      missingCopy = `У одного отклика нет зарегистрированного первого действия. Он поступил ${mature ? "семь суток назад или раньше" : "меньше недели назад"}.`;
    } else if (missing > 0) {
      const count = missing === 3 ? "трёх" : integer.format(missing);
      const age = mature ? `Из них ${integer.format(mature)} поступили семь суток назад или раньше.` :
        `${missing === 3 ? "Все три" : "Все они"} поступили меньше недели назад.`;
      missingCopy = `У ${count} откликов нет зарегистрированного первого действия. ${age}`;
    }
    const coverage = `Первое действие зарегистрировано у ${integer.format(observed)} из ${integer.format(total)} откликов (${percentage.format(observed / total)}).`;
    const median = `Медиана времени до первого действия составила ${values[0]} ч при ориентире ${values[1]} ч.`;
    return { coverage, missingCopy, cause: [median, coverage, missingCopy].filter(Boolean).join(" ") };
  }

  return function vacancyDisplayCopy(vacancy) {
    const firstAction = vacancy.primary_metric === "median_hours_to_first_action" && firstActionCopy(vacancy);
    function narrative(line, metric) {
      if (typeof line !== "string") return line;
      if (firstAction && line.startsWith("Первое действие зарегистрировано по ")) return firstAction.coverage;
      if (firstAction?.missingCopy && line.startsWith("Без отметки о действии осталось ")) return firstAction.missingCopy;
      if (/^После приглашения (?:известны|видны) статусы /u.test(line)) {
        return replaceShare(line, vacancy.quality?.post_invite_status_coverage);
      }
      if (line.startsWith("Ошибка выдачи зарегистрирована в ")) return replaceShare(line, actualValue(vacancy, "serving_error_rate"));
      if (line.startsWith("Середина вилки ниже медианы сегмента на ")) {
        const salary = vacancy.actual_metrics?.salary_midpoint;
        const peer = vacancy.benchmark_metrics?.salary_midpoint;
        return Number.isFinite(salary) && Number.isFinite(peer) && peer > 0 ? replaceShare(line, 1 - salary / peer) : line;
      }
      if (line.startsWith("Вакансия офисная. У ")) return replaceShare(line, vacancy.benchmark_metrics?.remote_share);
      if (line.startsWith("Фактическим показом закончились ")) {
        const values = pair(vacancy, "delivery_rate");
        return values ? `Фактическим показом закончились ${values[0]} возможностей показа, у аналогов — ${values[1]}.` : line;
      }
      if (line.startsWith("Карточку открыли после ")) {
        const ctr = pair(vacancy, "linked_ctr");
        const delivery = pair(vacancy, "delivery_rate");
        return line.replace(new RegExp(`Карточку открыли после ${numberAndPercent} показов, у аналогов — ${numberAndPercent}\\.`, "u"),
          (original) => ctr ? `Карточку открыли после ${ctr[0]} показов, у аналогов — ${ctr[1]}.` : original)
          .replace(new RegExp(`Из всех возможностей показа реализовано ${numberAndPercent}, у аналогов — ${numberAndPercent}\\.`, "u"),
            (original) => delivery ? `Из всех возможностей показа реализовано ${delivery[0]}, у аналогов — ${delivery[1]}.` : original);
      }
      if (line.startsWith("Показы за день — ") && line.includes(", у аналогов — ")) {
        const values = pair(vacancy, "impressions_per_day", oneDecimal.format);
        return values ? `Показы за день — ${values[0]}, у аналогов — ${values[1]}.` : line;
      }
      if (line.startsWith(screeningLabel)) {
        return replacePair(line, numberAndPoints, pair(vacancy, "screening_quality_gap", (value) =>
          `${oneDecimal.format(value * 100)} п. п.`)).replace(/п\. п\.\.$/u, "п. п.");
      }
      if (line.startsWith("Совпали роль, уровень и опыт ")) return replacePair(line, numberAndPercent, pair(vacancy, "share_relevant"));
      const label = line.split(" — ", 1)[0];
      const comparison = metric ?? percentLabels[label];
      return comparison ? replacePair(line, numberAndPercent, pair(vacancy, comparison)) : line;
    }

    const headlineCopy = (line) => typeof line === "string" ?
      narrative(line.replace(/^За период наблюдения собрано мало данных(?=\.?$)/u, "Недостаточно данных за период наблюдения")) : line;
    let shortProblem = headlineCopy(vacancy.short_problem);
    let headline = headlineCopy(vacancy.headline);
    let cause = firstAction ? firstAction.cause : narrative(vacancy.cause_with_evidence);
    const responsibilityEvidence = vacancy.responsibility_evidence?.map((line) => narrative(line));
    if (vacancy.primary_metric === "view_to_apply") {
      const values = pair(vacancy, "view_to_apply");
      const { numerator, denominator } = vacancy.metric_details?.view_to_apply ?? {};
      if (values && [numerator, denominator].every(Number.isFinite)) {
        headline = `Отношение откликов к просмотрам составило ${values[0]} при медиане ${values[1]} у похожих вакансий`;
        shortProblem = `${headline}.`;
        const context = responsibilityEvidence?.find((line) => /^(В тексте не указаны|Для начинающего специалиста|Середина вилки|Вакансия офисная)/u.test(line));
        const responses = counted(numerator, ["отклик", "отклика", "откликов"]);
        const views = counted(denominator, ["просмотр", "просмотра", "просмотров"]);
        cause = context || `В расчёт вошли ${responses} и ${views} за дни, когда измерялись просмотры.`;
      }
    }

    return {
      ...vacancy,
      headline,
      short_problem: shortProblem,
      cause_with_evidence: cause,
      evidence: vacancy.evidence?.map((line) => narrative(line)),
      responsibility_evidence: responsibilityEvidence,
      limitations: vacancy.limitations?.map((line) => narrative(line)),
      secondary_signals: vacancy.secondary_signals?.map((signal) => ({ ...signal, evidence: narrative(signal.evidence, signal.metric) })),
    };
  };
})();
