// Работа с КриптоПро ЭЦП в браузере (cadesplugin).
// Документация: https://docs.cryptopro.ru/cades/plugin

/**
 * Проверяет, установлен ли плагин КриптоПро.
 */
export function isCadesPluginAvailable() {
  return typeof window.cadesplugin !== 'undefined'
}

/**
 * Ждёт готовности плагина. cadesplugin_api.js делает window.cadesplugin
 * Promise-подобным объектом (с .then) — он резолвится после инициализации.
 * Возвращает Promise, который резолвится, когда плагин можно использовать.
 */
export function ensureCadesPlugin() {
  return new Promise((resolve, reject) => {
    const resolveIfReady = () => {
      const cades = window.cadesplugin
      if (!cades) return false
      // Если это обещание — дожидаемся резолва.
      if (typeof cades.then === 'function') {
        cades.then(() => resolve(cades), reject)
      } else {
        resolve(cades)
      }
      return true
    }

    if (resolveIfReady()) return

    // Скрипт мог ещё не догрузиться — ждём до 6 секунд.
    let attempts = 0
    const check = () => {
      attempts++
      if (resolveIfReady()) return
      if (attempts > 30) {
        reject(new Error(
          'Плагин КриптоПро не обнаружен. Проверьте: 1) сайт открыт на localhost ' +
          '(http://localhost:5173), 2) расширение КриптоПро включено в браузере, ' +
          '3) localhost есть в списке разрешённых сайтов в настройках расширения.',
        ))
        return
      }
      setTimeout(check, 200)
    }
    check()
  })
}

/**
 * Обёртка: навешивает на ошибку название шага, чтобы сразу было видно,
 * какой именно вызов плагина упал (store.Open, Certificates, Count и т.п.).
 */
async function step(name, fn) {
  try {
    return await fn()
  } catch (err) {
    throw new Error(`${name}: ${err.message || err}`)
  }
}

// Один Store на всю страницу: CryptoPro в native-messaging режиме капризничает
// при повторном CreateObjectAsync (прокси начинает зацикливаться)
// — «Maximum call stack size exceeded». Поэтому создаём и открываем Store
// единожды и переиспользуем между кликами.
let storePromise = null

function getStore() {
  if (storePromise) return storePromise
  storePromise = (async () => {
    const cades = window.cadesplugin
    const store = await step('CreateObject', () =>
      cades.CreateObjectAsync('CAdESCOM.Store'),
    )
    // store.Open(2, 'My', 0) — числа явные, эквиваленты констант CAPICOM_
    // (CAPICOM_CURRENT_USER_STORE = 2, CAPICOM_STORE_OPEN_READ_ONLY = 0).
    await step('store.Open(My)', () => store.Open(2, 'My', 0))
    console.info('[ЭЦП] хранилище My открыто')
    return store
  })()
  return storePromise
}

/**
 * Получает сертификат пользователя через плагин.
 * Возвращает серийный номер (строкой) или выбрасывает ошибку.
 */
export async function getUserCertificateSerial() {
  try {
    await ensureCadesPlugin()
    const store = await getStore()

    const certs = await step('store.Certificates', () => store.Certificates)
    const count = await step('certs.Count', () => certs.Count)
    console.info('[ЭЦП] сертификатов в личном хранилище:', count)

    if (count === 0) {
      throw new Error('В личном хранилище сертификатов нет ни одного сертификата')
    }

    // Берём первый сертификат (в MVP — без диалога выбора).
    const cert = await step('certs.Item(1)', () => certs.Item(1))
    const serial = await step('cert.SerialNumber', () => cert.SerialNumber)
    console.info('[ЭЦП] серийный номер получен:', serial)

    return serial
  } catch (err) {
    console.error('Ошибка получения сертификата:', err)
    throw new Error(`Сертификат не читается: ${err.message || err}`)
  }
}

/**
 * Полный вход через ЭЦП: получает серийник и возвращает его.
 * Вход на бэкенд делается отдельно через auth.loginByCertificateSerial.
 */
export async function getCertificateSerialForLogin() {
  return getUserCertificateSerial()
}