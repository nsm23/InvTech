// Единый справочник ролей: буква, короткое имя, полное имя, цвет (палитра ВТБ + отличимые)
export const ROLE_META = {
  ADMIN: { letter: 'А', short: 'Админ', title: 'Администратор', color: '#0033A0' },
  MOL: { letter: 'М', short: 'МОЛ', title: 'МОЛ', color: '#0070C0' },
  AUDITOR: { letter: 'АУ', short: 'Аудитор', title: 'Аудитор', color: '#0094D6' },
  INSPECTOR: { letter: 'П', short: 'Проверяющий', title: 'Проверяющий', color: '#2E9E5B' },
  VERIFIER: { letter: 'В', short: 'Верификатор', title: 'Проверяющий самоинвентаризации', color: '#E67E22' },
  OBSERVER: { letter: 'Н', short: 'Наблюдатель', title: 'Наблюдатель', color: '#78909C' },
  USER: { letter: 'П', short: 'Пользователь', title: 'Пользователь', color: '#90A4AE' },
};

export const ROLE_ORDER = ['ADMIN', 'MOL', 'AUDITOR', 'INSPECTOR', 'VERIFIER', 'OBSERVER'];
