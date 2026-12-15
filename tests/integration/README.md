# Этап 04 · Проба PostgreSQL 17 на Windows

[Тест](postgres_04.py) загружает два синтетических пакета [DEMO-02](../fixtures/control/README.md) по [схеме 1.0.0](../../schemas/exchange/1.0.0/README.md) через Psycopg 3. Вход — [логические строки](../fixtures/demo_package.py), общие с проверкой этапа 03. Для запуска не нужны CSV, XLSX, установленная служба PostgreSQL или пользовательская база.

## Повтор на подготовленном ПК

В отдельном окне PowerShell из корня проверяемой копии под `D:\Soma` выполнить

```powershell
$env:TEMP = $env:TMP = $env:TMPDIR = 'D:\Soma\.local\tmp'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = 'D:\Soma\.local\qa\01\lib'
$env:SOMA_PG_BIN = 'D:\Soma\.local\qa\04\pgsql\bin'
python -B -m tests.integration.postgres_04
```

[Среда испытания](cluster_04.py) создаёт новый кластер в `.local/qa/04/run-*` внутри проверяемой копии. Только IPv4 `127.0.0.1` и свободный порт. Для подключения используется SCRAM-SHA-256 со случайными паролями на один прогон. До создания базы проверяется каталог данных. В штатном завершении и при ошибке теста сервер останавливается, временный каталог удаляется. Бинарные файлы остаются для повторного запуска. Проверка `python -B tools/check.py` работает без сервера и сторонних пакетов.

## Если локальных зависимостей нет

В основной папке `D:\Soma` создать отсутствующие каталоги `.local\tmp` и `.local\qa\04`, задать переменные выше. Использовать [архив для Windows](https://www.postgresql.org/download/windows/) из [каталога EDB](https://www.enterprisedb.com/download-postgresql-binaries). Для воспроизведения на пустом стенде зафиксированы [PostgreSQL 17.12-4 x64](https://get.enterprisedb.com/postgresql/postgresql-17.12-4-windows-x64-binaries.zip) и [опубликованная сумма](https://get.enterprisedb.com/postgresql/postgresql-17.12-4-windows-x64-binaries.zip.sha256).

Сохранить архив в `D:\Soma\.local\qa\04\pg17-4.zip`. Выполнить из корня основной папки до первого запуска. При наличии готовых зависимостей повторять подготовку не нужно.

```powershell
$zip = 'D:\Soma\.local\qa\04\pg17-4.zip'
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne 'A8CC32B7B87F849FE02F53A07A08F5F3FEA1941BD607D347F1454E0502806A08') {
    throw 'Ошибка проверки архива PostgreSQL'
}
python -B -c "import zipfile,sys; z=zipfile.ZipFile(sys.argv[1]); z.extractall('.local/qa/04', [n for n in z.namelist() if n.startswith(('pgsql/bin/','pgsql/share/','pgsql/lib/','pgsql/server_license.txt','pgsql/commandlinetools_3rd_party_licenses.txt'))])" $zip
$env:PIP_CONFIG_FILE = 'nul'
python -B -m pip --isolated --disable-pip-version-check --no-cache-dir install --no-input --only-binary=:all: --no-compile --target D:\Soma\.local\qa\04\lib 'psycopg[binary]==3.3.10'
$env:PYTHONPATH = 'D:\Soma\.local\qa\04\lib'
python -B -m tests.integration.postgres_04
```

При последующих запусках указывать `PYTHONPATH` именно того каталога, куда установлен Psycopg. Для исходного стенда использована библиотека с этапа 01. После подготовки тест выполняется локально.

## Что проверяет тест

1. Владелец готовит отдельную базу `soma_04`, схему `soma`, ключи и права. Загрузчик и второй наблюдающий сеанс работают под `soma_loader` без прав суперпользователя и создания объектов в схеме `soma`.
2. [Пробный адаптер](../../src/adapters/postgres.py) проверяет входной пакет. В одной транзакции он передаёт строки в 22 временные таблицы через `COPY FROM STDIN`, переносит их в связанные таблицы, читает обратно и сверяет с оригиналом до переключения. Ключи включают `package_id`. Прямые внешние ссылки проверяет также PostgreSQL. Ссылки с выбором таблицы, роли и соответствие словаря проверяет Python.
3. После R1 тест повторяет загрузку и сверяет число и содержимое строк через второе соединение. Запрос `PUMP_QUERY` различает FEED и РД. Код `PUMP` разрешается отдельно для позиции и агрегата. У агрегата нет назначения маски.
4. Подменённая R1, неверный профиль и отсутствие ClassRules отклоняются до переключения. Для корректной R2 тестовый триггер вызывает исключение после обновления активной редакции внутри транзакции. Он срабатывает только при наличии двух правил и пяти сопоставлений новой редакции. Второе соединение должно видеть неизменную R1, ни одной строки R2 и одну запись в реестре редакций.
5. После удаления тестового триггера повтор R2 должен пройти без очистки данных. Повтор уже известной R1 не переключает активную R2. Тест сравнивает обе редакции и проверяет 17 тегов по четырём извлечённым выражениям через Python `re.fullmatch`.

Этот адаптер предназначен для небольшого испытания. Он читает целый пакет в память и предполагает один загрузчик с отдельным соединением. Испытания производительности, одновременных загрузчиков, реальных файлов и собственного диалекта Regex PostgreSQL здесь не проводятся.
