# Soma Server 1.0.0-preview.21 · локальная проверка на Windows x64

Installed applications use the chosen local folder. The training launcher and regular console server use loopback. Only the managed service enables HTTPS for other computers. See [Setup](SETUP.md) for service access. Earlier example paths below describe a development workspace and are optional.


## Working with preview.21

- Press F8 to hide or restore the side panels. A project switch clears the previous inspector.
- In Viewer, open Details and follow a record link. Use Back to return to the previous card and then to the selected table row.
- In Queue, validate the sources and select Details to inspect one record at a time. Review the previous and new values before applying. Readers can close the preview without creating a project.
- Use the aspect register to inspect the backing list and dependent fields. Template metadata does not override the validation policy.

- Matrix reports include every filtered row across pages, with the supplying class, assignment and stable keys. Choose CSV or Excel and narrow the filter for more than 1,048,575 rows. For a complete published standard use the Synapse export.
- In the permissible attribute form, add other eligible classes to assign the same constraints. Existing direct assignments are protected. In the library, opt in to update matching constraints. Local labels and changed constraint groups stay local. Check the preview before saving.
- Check maturity uses the selected class cycle. The nearest permissible assignment supplies the property. Document requirements follow the standard's inheritance setting. Stage requirements stay independent.

- Check out a standard to edit it privately. Use Undo and Redo across multiple commands, even after a restart. Check in to share the result. A new edit clears redo. If check-in is interrupted, refresh and retry before editing.
- Catalogue shows older changes below the first 200. Use Move shortcut for keyboard navigation. Administrators can select existing standards in a folder branch. The selection does not follow later additions. Folder and shortcut permissions control locations independently of access to the standard.
- In Reference data choose Configuration schemas and Design form. Use arrows or drag to reorder fields. Enter sizes or drag the corner. Activate a configuration in the revision view. Change schema previews the affected records and matches names within the same namespace. Keep a backup and use Undo before check-in to revert.
- When the Excel and CSV queue reports competing source cells, choose the earlier or incoming value and validate the queue again. Empty cells retain the prior value. Use `{null}` to clear a field and `Delete` in `_ACTION` to remove a record.
- Open Validation rules to filter results by module. Right-click a table heading or press Shift+F10 to filter columns. Filters affect the current table view only.

## Reviewing a standard

- In Favourites, open Selection report and choose the published revision. Download the visible list as an Excel sheet or a single CSV file. Missing records keep their position with available set to no. The report cannot be loaded as a Synapse standard.
- To reorder a shared template, open it under Reference data or on the class tagging tab. Move occurrences with the arrows or drag a row. Review the impact before saving. All classes that use this template see its order.
- Validation history shows up to 50 recorded runs, their effective policies and counts. Checks on a private working copy remain personal. Run validation on the shared copy after check-in for a shared result.

## Export a published standard to Synapse

1. In Profiles choose the exchange schema and check the draft. Set ECMAScript, a limit up to 2048 characters and the class and attribute mappings.
2. Publish the revision. In Full standard select the publication and schema. Check the inventory. The default Installed option uses 1.0.0 and blocks extended records. Isolated copy uses 2.0.0 and lists templates that cannot run in the receiver. Review these limitations before transfer.
3. Download Excel or extract the CSV ZIP to an empty folder. Select the workbook or the whole folder in the matching receiver. Version 1 has 22 tables. Version 2 has 27 and requires the separate local Synapse lab.
4. Check the active revision, class, discipline and stage again after restart. In the synthetic R1 example, 1140-UP-001 matches the pump rule and 1140-EM-001 belongs to a different class.
5. To convert a file, open the package and choose CSV or Excel. Filters do not change the exported standard. Save copy creates a new editable draft from effective requirements without the original approvals or live library links.

The lab only validates supported expressions. It does not reserve sequence numbers. Keep lab files and projects separate from the installed portal.

## Preview.10 · Composing standards

Open Revisions → Composition. Choose published revisions from the catalogue. Lower rows win for the same record ID. Preview compares the previous base, the new base and the current project. Choose a result for each conflict. Check out the project before applying, then check in to make the result visible. Creators may save a separate copy. The abstract flag marks fragments for reuse. The current exchange schema cannot export these extra definitions.

Use Compare packages for one Excel workbook or 22 CSV files against another package, a publication or the current compatible model. Files stay outside the catalogue. Save differences in the composition panel produces a CSV decision report for review.

## Interface language

The server and CLI default to English. Use `SomaServer.exe --language ru ROOT serve` for Russian as the default or put `--language ru` before the installation path for another command. In the browser choose **Settings → Interface language → Save**. The local browser preference takes precedence over the server default. API clients can request English or Russian with `X-Soma-Language` set to `en` or `ru`. Codes, uploaded data and exchange contracts remain unchanged.

Отдельная поставка для испытаний в рабочей папке на NTFS (исторически `D:\Soma`). Схема обмена 1.0.0. Сервер слушает только 127.0.0.1 на случайном порту. Для разных пользователей откройте отдельные окна браузера с разными ключами. Сборка не предназначена для сети организации. Нет TLS, SSO и защиты от администратора ПК. Только доверенные файлы и условные данные. Запускать из обычной PowerShell. Не передавайте ключи в аргументах команд, не записывайте их в журнал. Доступ к папкам установки, данных и копий должен быть только у администратора испытания. Архивы не зашифрованы.

В preview.7 личное избранное хранится в access.sqlite и попадает в общую резервную копию. Для читателя и редактора доступен временный просмотр пакета Soma 1.0.0 через «Открыть файл». Редактор может создать отдельный проект с действующими значениями. Входные XLSX и CSV до 47 МиБ разбираются во временном каталоге установки. Для испытаний используйте доверенные выгрузки.

## Каталог и доступ в preview.9

При остановленном сервере после создания пользователя команда `& $exe $root role alex Author` назначает единственную роль. Поддерживаются Reader, Author, Creator и Administrator. Для первого администратора также назначьте доступ к нужным проектам через grant. Старые установки без явных ролей сохраняют прежний порядок работы редактора и согласующего. Назначайте явные роли для обязательной блокировки перед правкой.

В разделе «Доступ» администратор управляет группами, чтением, изменением и настройками получателя. Права применяются к перечисленным стандартам. Запрет имеет приоритет. Настройки получателя требуют отдельного разрешения для явных ролей. Согласование остаётся отдельным назначением grant reviewer. Системные папки нельзя удалить. Перетащите ярлык в другую папку или добавьте ярлык текущей модели кнопкой в папке. После удаления последнего ярлыка стандарт виден в «Без размещения».

«Взять в работу» создаёт личную копию. Подтверждённые команды сохраняются автоматически, поля незавершённого диалога в набор не входят. Можно отменить последнюю команду. «Принять правки» переносит изменения в общий проект, «Отбросить правки» удаляет набор. При снятии чужой блокировки администратор обязан дать имя архивной копии. Учитывайте место под проект, рабочую и предыдущую копии и архивы в access.sqlite. Общая серверная резервная копия включает все эти данные. Перенос отдельного файла проекта включает только принятые правки.

## Подготовка

Сверьте Get-FileHash -Algorithm SHA256 для ZIP с SHA256SUMS.txt рядом с ним. Распакуйте в новый каталог `.local\preview`. Внутри SomaServer находятся EXE, _internal, README.md и VERSION.txt с ревизией. Оставьте их вместе. Закройте Desktop. Подготовьте отдельную проверенную копию одного учебного проекта с классами, атрибутами и профилем Synapse в `.local\input`. Сохраните исходное имя файла из 32 символов идентификатора и .soma.sqlite. Пример использует новые папки. Остановитесь при любой ошибке команды.

```powershell
# Выполняйте из корня установки EDWall-Standard (например, D:\EDWall\Standard)
$env:TEMP = "$pwd\.local\tmp"
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
$exe = "$pwd\.local\preview\SomaServer\SomaServer.exe"
$root = "$pwd\.local\team"
$files = @(Get-ChildItem .local\input -Filter *.soma.sqlite -File)
if ($files.Count -ne 1) { throw "Нужна одна копия проекта" }
& $exe $root init
$id = & $exe $root import $files[0].FullName
& $exe $root issue alex
& $exe $root issue bob
& $exe $root issue guest
& $exe $root issue ira
& $exe $root grant $id alex editor
& $exe $root grant $id bob editor
& $exe $root grant $id guest reader
& $exe $root grant $id ira reviewer
& $exe $root check
& $exe $root serve
```

Каждая команда issue однократно выводит ключ своего пользователя. Сохраните его в защищённом месте. В базе прав остаётся SHA-256 случайного ключа. Замена ключа выполняется командой rotate вместо issue. Для снятия прав укажите none вместо роли. На один проект назначается один согласующий. Назначение действует для всех его следующих редакций до смены прав. Для другого проекта повторите import и grant с его идентификатором. По умолчанию доступ отсутствует. Менять права, переносить данные и создавать копии можно при остановленном сервере. Для остановки нажмите Ctrl+C в окне сервера и дождитесь возврата командной строки. Не открывайте папку projects сервера через Desktop.

## Изменения веб-редактора

У класса без атрибутов на вкладке «Свойства» показаны связанные классы и число атрибутов у каждого. Нажмите «Открыть свойства», затем «Назад» для возврата с сохранением поиска. Для проверки выберите в эталоне оборудование CFIHOS-30000350. У связанной позиции четыре атрибута.

Эта локальная поставка включает проверенную базу CFIHOS Extended 2.0.0. Не распространяйте архив. Эталон появляется первым в списке у редактора и читателя после назначения прав хотя бы на один проект в соответствующей роли. Согласующему доступны только переданные ему редакции. Для работы с «Условной станцией» выберите её в списке проектов.

В эталоне редактор нажимает «Использовать весь стандарт» для наследования действующей модели или «Выбрать часть» для набора классов, ветвей и отдельных атрибутов. В карточке класса доступна команда «В проект…». Укажите новый или существующий редактируемый проект. В последнем случае проверьте состав и укажите основание перед сохранением. При наследовании область правок ограничена проектными решениями. Независимый перенос даёт проектные идентификаторы, коды с суффиксом -LOCAL и изменяемые назначения. Исходная редакция доступна только для чтения. Обновления автоматически не применяются.

- Перейдите в «Классы» → «Схема», чтобы пройти от позиции к оборудованию, родителю, потомкам или документам. В «Матрице» выберите «Классы по строкам», стадию, дисциплину и ветвь.
- В «Атрибутах» редактор может сверить неразрешённые ссылки со справочниками CFIHOS Extended 2.0.0. Раскройте значения, отметьте проверенные пары для проекта, укажите основание и проверьте изменения перед сохранением. Источник открывается только для чтения. Локальные правки разбираются вручную.
- В «Редакциях» сравните публикацию с текущим сохранённым состоянием или второй публикацией того же проекта. Используйте поиск по коду и фильтры раздела и операции. В отчёт входят записи стандарта. Реквизиты проекта, история и вычисленные последствия не сравниваются.

## Работа в браузере

Откройте напечатанный адрес и введите ключ. Закрытие страницы или «Выйти» завершает работу в этом окне. При сохранении выгрузок выбирайте папку внутри рабочей директории. Настройте браузер на запрос расположения загрузок.

- Читатель видит состояние проекта, текущий стандарт и журнал. В разделе «Полный стандарт» выберите публикацию и получателя, проверьте состав и сохраните XLSX или ZIP с CSV. Для импорта CSV распакуйте в новую папку.
- Редактор выбирает атрибут, меняет название, определение, длину или пример и указывает основание. Для унаследованного атрибута создаётся переопределение проекта. «Проверить изменения» показывает последствия для масок. «Сохранить изменения» записывает правку. В условной R1 попробуйте изменить длину UNIT с 4 до 5 и пример с 1140 до 01140. После выпуска следующая правка открывает новый черновик.
- При конфликте скопируйте свой вариант, обновите данные, сверьте журнал и повторите нужную часть изменения. Записи сериализованы. Контроль версии относится ко всему проекту.
- «На согласование» блокирует правки. Согласующий нажимает «Обновить», проверяет редакцию, классы и журнал, указывает основание, выбирает «Вернуть» или «Согласовать». После исправления требуется повторная передача. Редактор публикует согласованную редакцию внутри проекта. Публикация не отправляет файлы получателям.

Веб-клиент поддерживает создание моделей, классов, атрибутов, матрицы, связей, документов, блоков, масок и профилей. Редактор может создать новую модель с нуля, от текущей публикации или из локальной CFIHOS Extended 2.0.0. В обычной установке права на новый проект изначально есть только у создателя. Назначьте согласующего через grant после остановки сервера. В учебной установке SomaStart три роли доступны автоматически. Один проект переносится как независимая копия, автоматического слияния нет. Журнал правок остаётся в проекте, Desktop отображает свой журнал согласования. В этой локальной сборке эталон хранится в _internal и отделён от данных пользователей и резервных копий. Для новых моделей с расширенными единицами CFIHOS и наследованием свойств используйте текущий Server. Совместимость этих расширений со старым Desktop не подтверждена.

## Возврат на Desktop и резервирование

После остановки сервера выполните нужные команды. Для Desktop укажите отдельную пустую папку, затем используйте восстановление проекта в Desktop. При совпадении идентификатора перезапись отклоняется.

```powershell
& $exe $root export $id "$pwd\.local\return"
$zip = "$pwd\.local\team-backup.zip"
$sha = & $exe $root backup $zip
if ($LASTEXITCODE -ne 0 -or (Get-FileHash -Algorithm SHA256 $zip).Hash -ne $sha) { throw "Ошибка копии" }
$sha
```

Сохраните полученную сумму отдельно от архива. В копии находятся проекты, история, публикации и база прав. Создание копии включает пробное восстановление. Для отката используйте сохранённую версию поставки и совместимую копию. Не перезаписывайте прежнюю установку.

## Восстановление

Распакуйте проверенную поставку в новый каталог. В PowerShell задайте пути и введите сохранённую сумму из доверенной записи. Восстановление не требует init. При ошибке остановитесь и проверьте, что выбран правильный архив и новый каталог.

```powershell
# Выполняйте из корня установки EDWall-Standard
$exe = "$pwd\.local\recovery\SomaServer\SomaServer.exe"
$zip = "$pwd\.local\team-backup.zip"
$sha = Read-Host "Сохранённая SHA-256"
$new = "$pwd\.local\recovered"
& $exe $new restore $zip $sha
if ($LASTEXITCODE -ne 0) { throw "Восстановление не выполнено" }
& $exe $new check
if ($LASTEXITCODE -ne 0) { throw "Проверка не пройдена" }
& $exe $new serve
```

До запуска сверьте показанные идентификаторы и права со списком на дату копии. Учтите, что восстановятся старые ключи и назначения. Повторите последующие отзывы и замены при необходимости. После запуска проверьте вход каждой роли, историю и обе выгрузки прежней публикации. Оставьте исходную установку остановленной.
