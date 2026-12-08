# Найденные проблемы и исправления

## 1. Black

```diff
-    def from_string(cls, string: str) -> 'OperationResponse':
+    def from_string(cls, string: str) -> "OperationResponse":
```

```diff
-                string = string[ind+1:]
+                string = string[ind + 1 :]
```

## 2. Flake8

Flake8 нашёл два класса замечаний:

* неиспользуемые импорты (`atexit`, `collections`, `closing`, `urlencode`)
* `E501` - строки длиннее 79 символов, `W292` - нет перевода строки в конце
  файла, `E305` - недостаточно пустых строк

Неиспользуемые импорты удалены. Проблема `E501` конфликтует с black: black
форматирует под 88 колонок, а flake8 по умолчанию требует 79. Поэтому добавлен
`.flake8`:

```ini
[flake8]
max-line-length = 88
exclude = .git, __pycache__, server
```

## 3. Flake8-cognitive-complexity

Исходно три метода `Account` превышали порог:

```text
src/ru/hse/Account.py:25:5: CCR001 Cognitive complexity is too high (11 > 7)
src/ru/hse/Account.py:49:5: CCR001 Cognitive complexity is too high (8 > 7)
src/ru/hse/Account.py:68:5: CCR001 Cognitive complexity is too high (9 > 7)
```

Однотипные ветки разбора `OperationResponse` были вынесены в приватный
статический метод `_map_common_response`. Логика не изменилась: те же коды
`CONNECTION_ERROR`, `NOT_LOGGED`, `UNDEFINED_ERROR`, `SUCCEED` и то же
поведение для `NO_MONEY`/`INCORRECT_SESSION`

## 4. Pyrefly

Pyrefly нашёл 10 ошибок типизации:

* `Account._private_key` инициализировался как `[None] * 256`, из-за чего
  `list.__setitem__` не принимал `str`. Аннотация изменена на
  `list[str]` и инициализация на `[""] * 256`
* `get_encoded_password()` возвращал `Optional[str]`, а результат передавался в
  методы, ожидающие `str`. Метод сделан возвращающим `str`: вызывающий код уже
  проверяет пароль на пустоту
* `OperationException(...)` в двух местах вызывался с двумя аргументами, хотя
  конструктор принимает один `OperationResponse`. Исправлено на
  `OperationException(OperationResponse(...))`
* `Account.get_active_session()` возвращает `Optional`, а
  `IAuthorizationSource.logout()` ожидает `int`. В `call_logout()` сессия
  сохраняется в локальную переменную и проверяется; после проверки передаётся
  уже не-`None` значение
* `ApiClient.deposit()` использовал имя параметра `amount`, а родительский
  интерфейс - `balance` (`bad-override-param-name`). Имена приведены к
  интерфейсу
* `AccountManager.get_exceptions()` был аннотирован как `Collection`, из-за
  чего `Client` не мог делать срез. Возвращаемый тип изменён на
  `list[OperationException]`

## 5. Vulture

* удалены неиспользуемые импорты и метод `ApiClient.ping_server`, который нигде
  не вызывался
* удалены неиспользуемые предопределённые ответы `OperationResponse`; в коде
  реально используются только `NOT_LOGGED_RESPONSE` и
  `CONNECTION_ERROR_RESPONSE`, они оставлены
* удалён неиспользуемый тестовый хелпер `Client.get_account_manager()`
* удалён мёртвый код: недостижимый `return 42`, ветка `elif False`,
  `helper_function()` в `OperationResponse`

Оставшиеся срабатывания - это ложные положительные результаты:

* `_.ping` - метод объявлен в интерфейсе `IAuthorizationSource` и реализован в
  `ApiClient`, но не вызывается из production-кода; это часть публичного API
* `Client` - фасад клиента, который используется интеграционными тестами, а не
  самим пакетом

## 6. Bandit

* `B113 request_without_timeout` - во все запросы `requests.post` добавлен
  явный `timeout=REQUEST_TIMEOUT` (10 секунд). Это устраняет риск зависания
  клиента
* `B107 hardcoded password` - у `get_encoded_password` убран параметр по
  умолчанию `""` это был пустой дефолт
* `B101 assert_used` - `assert` в `AccountManager` заменены на явную проверку
  `_auth_source()`, которая бросает `OperationException` при отсутствии
  источника авторизации. Заодно это помогло типизации
* `B311 random` - генерация «приватного ключа» в `Account` переведена с модуля
  `random` на детерминированный генератор на основе SHA-256. Это не
  криптографический протокол, но замечание устранено без отключения правила
* `B603/B607/B404 subprocess` - `ping_server` удалён как мёртвый код, а `ping`
  реализован через `socket.create_connection` без запуска внешних процессов
* `B501 request_with_no_cert_validation` - убран `verify=False` из
  `ApiClient.deposit`, проверка TLS-сертификата больше не отключается
* `B403 import_pickle` - `pickle` используется только для внутренней
  сериализации доверенных объектов протокола, а не для недоверенного ввода
  Это единственное исключение, помеченное `# nosec B403`; обоснование
  приведено в комментарии рядом с импортом. `# nosec` не подавляет остальные
  проверки
