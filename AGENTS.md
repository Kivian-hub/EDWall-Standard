# EDWall Standard

**Все каталоги и файлы проекта создавай внутри `D:\EDWall\Standard` в зоне действующей аренды.** Это относится и к временным файлам, кэшам, окружениям, зависимостям, тестовым данным, резервным копиям, журналам, отчётам, сборкам и выгрузкам. Перед запуском проверок настрой окружение через `. .\Use-LocalEnvironment.ps1` из корня проекта. Старые пути в исторических документах сопоставляй по README в корне. Сборку и публикацию GitHub-релизов веди из отдельной копии `.local\codex\release\publish` по поручению владельца.

Если переход в новый тред будет полезен, заранее сообщи Илье об этом и кратко объясни причину. Илья решает, остаться в текущем треде или перейти. До его явного решения продолжай работу здесь, новый тред самостоятельно не создавай и работу в него не переноси.

Перед работой прочитай [конституцию Soma](docs/CONCEPT.md) и учитывай статус её редакции. Для задач о классах, масках, наследовании и выгрузке правил сверяйся также со [сценариями проверки тегирования](docs/TAGGING.md). Для обмена стандартом используй [описание полного экспорта и критерии приёмки](docs/EXPORT.md).

Обсуждение конституции и подготовка документов сами по себе не запускают разработку. Отделяй требования к продукту от реализованных возможностей. В отчёте различай проверку примеров, испытания в Soma и подтверждение импорта во внешнем ПО.

Для разработки сверяй [текущее состояние](docs/STATUS.md) и соответствующий этап [плана](docs/ROADMAP.md). После проверки этапа записывай результат по [форме приёмки](docs/acceptance/README.md) и обновляй статус. Перед фиксацией изменений проверь состав Git и выполни `python -B tools/check.py`. Порядок подготовки выпусков описан в [RELEASES.md](docs/RELEASES.md).

Пиши Илье по-русски. Используй конкретные инженерные примеры и явно отмечай условные проектные данные.

## Product and development language

English is the primary language of Soma and its development, as directed by Ilya on 16 December 2026. Start in English by default. Offer Russian in Settings and persist the user's choice. Use English for new source code, UI source strings, developer documentation, tests and commit messages. Keep Russian UI translations separate and test both languages. Do not translate identifiers, project content, units, imported text, stored history or exchange contracts when switching UI languages. Continue speaking to Ilya in Russian.
