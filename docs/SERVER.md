# EDWall Standard Server on Windows

[Install and start Server](STANDARD.md#english) · [Первый запуск](STANDARD.md#russian) · [Team access](STANDARD.md#team-access) · [Доступ для команды](STANDARD.md#team-access-ru)

A plain `serve` command listens on this computer only. For colleagues on the same private network, use `serve --lan` with a trusted certificate and give each person a separate key and project permissions. Keep the data folder on the server.

По умолчанию сервер доступен только на компьютере, где он запущен. Для работы в локальной сети используйте `serve --lan` с доверенным сертификатом. Каждому сотруднику нужны свой ключ и доступ к проекту. Папку данных храните на сервере.

## Retry an action after a connection problem

After signing in again, open **Catalogue → Change log** for the model. Check the author, time and action. For review decisions open **Revisions → Decision history** and compare the revision and reason. An access refusal can follow a successful return to the author. If the model has left your list, ask an administrator to confirm the result before submitting another command. Share only the reference number and the details needed to identify the action. Keep your key private.


When a reply is missing or incomplete, check the project list, attachment list, background jobs or activity history for the result. Keep the same form open. To retry, submit the same details in that form. Standard checks your current access before returning an earlier result. If you change the details, start a new form, sign in again or reload the page, check the existing result before submitting. A new submission can create a separate item with the same name.

A full server backup includes records of confirmed actions. Keep the access database and project files together when restoring the installation.

### Как повторить действие после сбоя связи

Если ответ не пришёл или оборвался, проверьте список проектов, вложений, фоновых заданий или журнал действий. Оставьте форму открытой. Чтобы повторить действие, отправьте те же данные в этой форме. Перед выдачей прежнего результата Standard проверит ваши действующие права. Если изменили данные, открыли новую форму, вошли снова или обновили страницу, проверьте результат перед отправкой. Новая отправка может создать отдельную запись с тем же названием.

Полная резервная копия сервера содержит сведения о подтверждённых действиях. При восстановлении переносите базу доступа вместе с файлами проектов.

## Check a proposal after an interruption

Open the project catalogue and check the change log for **Proposal received for review**. Match the package, revision and subject when supplied. The entry identifies the signed-in sender and survives a server restart. Receiving a proposal leaves the published standard unchanged.

If the response was lost, send the same details again. The server returns the original receipt. A different proposal with the same package and revision requires a new revision. Include the project when you can edit more than one. The server stores up to 200 receipts in the local access database. A full server backup includes the receipts. A single project file does not include them.

### Как проверить предложение после обрыва связи

Откройте каталог проекта и найдите в журнале изменений запись **«Предложение получено для рассмотрения»**. Сверьте номер пакета, редакцию и предмет предложения, если они указаны. Запись содержит имя отправителя и сохраняется после перезапуска сервера. Для изменения опубликованного стандарта нужно отдельное решение.

Если ответ потерялся, повторно отправьте те же сведения. Сервер вернёт прежнюю квитанцию. Если изменили содержание пакета, укажите новую редакцию. Если вам доступны для редактирования несколько проектов, укажите нужный проект. Сервер хранит до 200 квитанций в локальной базе доступа. При переносе используйте резервную копию всего сервера. В отдельном файле проекта квитанций нет.

## Sending a model for review

Confirm that the assigned reviewer can still read the project. If access was withdrawn for that person or their group, ask the administrator to restore it or assign another reviewer before submitting. If you submitted the current revision, changing your role cannot authorise you to approve it. You can return it for changes. A separate reviewer can approve it.

### Отправка модели на согласование

Убедитесь, что согласующему по-прежнему доступен проект. Если у сотрудника или его группы отозвали право чтения, до отправки попросите администратора вернуть доступ или назначить другого согласующего. Если вы отправили текущую редакцию, после смены роли её можно вернуть на доработку. Для согласования нужен другой сотрудник.

## Find a rejected operation by reference number

If Standard shows a reference number, give that number to your local operator. Keep your personal key and documents private. If there was no reply, reconnect and check the latest saved values and history before repeating a change. If the sign-in form stays unavailable, reload the page once the connection is back.

An operator with access to the server folder can look up the number while Standard is running or after a restart. In PowerShell, open the folder containing the Server program and run the following commands.

~~~powershell
$folder = Read-Host "Server data folder"
$number = Read-Host "Reference number"
& .\EDWall-Standard-Server.exe --language en $folder support $number
~~~

Review the displayed version, reference, UTC time, action and reason before sharing them. The server keeps the latest 1,000 rejection records locally. Records exclude personal keys, project details, filenames, documents and message text. Nothing is sent automatically. The record stays with the original server folder and is excluded from project backups. A disconnected browser, a cancelled operation or unavailable local storage may leave no reference. Portable messages have a separate history in the files you choose to save.

### Как найти отказ по номеру обращения

Если Standard показал номер обращения, передайте его оператору сервера. Не передавайте личный ключ или документы. Если ответа не было, восстановите соединение и перед повтором проверьте последние сохранённые значения и историю. Если форма входа осталась недоступной, обновите страницу после восстановления соединения.

Оператор с доступом к папке данных сервера может проверить номер во время работы и после перезапуска. В PowerShell откройте папку программы и выполните следующие команды.

~~~powershell
$folder = Read-Host "Папка данных сервера"
$number = Read-Host "Номер обращения"
& .\EDWall-Standard-Server.exe --language ru $folder support $number
~~~

Перед передачей сведений проверьте версию, номер, время по UTC, действие и причину. Сервер хранит локально последние 1 000 отказов. В журнал не попадают личные ключи, сведения о проекте, имена файлов, документы или тексты сообщений. Автоматической отправки нет. Журнал остаётся в исходной папке сервера и не входит в резервные копии проектов. При обрыве связи, отмене операции или недоступности хранилища номера может не быть. В Portable обращения сохраняются отдельно в выбранных пользователем файлах.

## Verify a restored local server

Stop the original server before making a backup. Keep the archive checksum in a separate trusted record. Restore to a new folder and run the server check before using the recovered installation. Verify the project list, assignments, publication history, attachments, last completed job and any saved private checkout. Reapply key rotations and access changes made since the backup. Compare a fresh export with the saved publication before admitting users.

Interface and theme preferences belong to the browser profile. Moving the server to another address does not transfer those browser preferences. On the same address existing light, dark, Atlas and EIMS choices continue to work. An unknown theme follows the operating system. An unknown interface opens Atlas.

### Проверка восстановленной копии

Остановите исходный сервер перед резервным копированием. Храните контрольную сумму архива отдельно. Восстановите данные в новой папке. До открытия доступа сверьте проекты, права, публикации, вложения, последний результат фоновой задачи и сохранённые личные правки. Повторите отзывы доступа и замену ключей, сделанные после копирования. Сравните новую выгрузку с сохранённой публикацией.

Тема и интерфейс сохраняются в профиле браузера для конкретного адреса. При смене адреса выберите их заново. Известные настройки сохраняются. Если сохранённая тема неизвестна, приложение использует системную тему. Если не удалось определить интерфейс, откроется Atlas.


## Working with the editor

- Press F8 to hide or restore the side panels. A project switch clears the previous inspector.
- In Viewer, open Details and follow a record link. Use Back to return to the previous card and then to the selected table row.
- In Queue, validate the sources and select Details to inspect one record at a time. Review the previous and new values before applying. Readers can close the preview without creating a project.
- Use the aspect register to inspect the backing list and dependent fields. Template metadata does not override the validation policy.

- Matrix reports include every filtered row across pages, with the supplying class, assignment and stable keys. Choose CSV or Excel and narrow the filter for more than 1,048,575 rows. For a complete published standard, open **Export** and choose **Basic format**.
- In the permissible attribute form, add other eligible classes to assign the same constraints. Existing direct assignments are protected. In the library, opt in to update matching constraints. Local labels and changed constraint groups stay local. Check the preview before saving.
- Check maturity uses the selected class cycle. The nearest permissible assignment supplies the property. Document requirements follow the standard's inheritance setting. Stage requirements stay independent.

- Check out a standard to edit it privately. Use Undo and Redo across multiple commands, even after a restart. Check in to share the result. A new edit clears redo. If check-in is interrupted, refresh and retry before editing.
- Catalogue shows older changes below the first 200. Use Move shortcut for keyboard navigation. Administrators can select existing standards in a folder branch. The selection does not follow later additions. Folder and shortcut permissions control locations independently of access to the standard.
- In Reference data choose Configuration schemas and Design form. Use arrows or drag to reorder fields. Enter sizes or drag the corner. Activate a configuration in the revision view. Change schema previews the affected records and matches names within the same namespace. Keep a backup and use Undo before check-in to revert.
- When the Excel and CSV queue reports competing source cells, choose the earlier or incoming value and validate the queue again. Empty cells retain the prior value. Use `{null}` to clear a field and `Delete` in `_ACTION` to remove a record.
- Open Validation rules to filter results by module. Right-click a table heading or press Shift+F10 to filter columns. Filters affect the current table view only.

## Reviewing a standard

- In Favourites, open Selection report and choose the published revision. Download the visible list as an Excel sheet or a single CSV file. Missing records keep their position with available set to no. The report contains only your selection. To transfer the full standard, use **Export**.
- To reorder a shared template, open it under Reference data or on the class tagging tab. Move occurrences with the arrows or drag a row. Review the impact before saving. All classes that use this template see its order.
- Validation history shows up to 50 recorded runs, their effective policies and counts. Checks on a private working copy remain personal. Run validation on the shared copy after check-in for a shared result.

## Export a published standard

Choose a published revision and select **Basic format** in **Export**. Choose **Check inventory** and inspect the table list and the rule transfer report. Download the XLSX workbook or extract the entire CSV ZIP into an empty folder. Use the matching receiver. The default 1.0.0 format has 22 tables. The 2.0.0 profile has 27 and requires a separate compatible test receiver. [Compare exports and check restrictions](EXPORT.md)

## Composing standards

Open Revisions → Composition. Choose published revisions from the catalogue. Lower rows win for the same record ID. Preview compares the previous base, the new base and the current project. Choose a result for each conflict. Check out the project before applying, then check in to make the result visible. Creators may save a separate copy. The abstract flag marks fragments for reuse. The current exchange schema cannot export these extra definitions.

Use Compare packages for one Excel workbook or 22 CSV files against another package, a publication or the current compatible model. Files stay outside the catalogue. Save differences in the composition panel produces a CSV decision report for review.

## Interface language

The server and command line default to English. To start in Russian, run `.\EDWall-Standard-Server.exe --language ru DATA serve`, using your own data directory. In the browser choose **Settings → Interface language → Save**. The browser preference takes precedence over the server default. API clients can request English or Russian with `X-Soma-Language` set to `en` or `ru`. Project codes, uploaded data and exchange formats stay unchanged.

## Каталог и доступ

Роль определяет, какие операции доступны пользователю. Например, для пользователя `alex` выполните `.\EDWall-Standard-Server.exe DATA role alex Author` при остановленном сервере. Замените `DATA` путём к своей папке данных. Поддерживаются роли Reader, Author, Creator и Administrator. Назначайте доступ к конкретному проекту командой `grant`. [Пример настройки](STANDARD.md#team-access-ru)

В разделе «Доступ» администратор управляет группами, чтением, изменением и настройками получателя. Права применяются к перечисленным стандартам. Запрет имеет приоритет. Настройки получателя требуют отдельного разрешения для явных ролей. Согласование остаётся отдельным назначением grant reviewer. Системные папки нельзя удалить. Перетащите ярлык в другую папку или добавьте ярлык текущей модели кнопкой в папке. После удаления последнего ярлыка стандарт виден в «Без размещения».

«Взять в работу» создаёт личную копию. Подтверждённые команды сохраняются автоматически, поля незавершённого диалога в набор не входят. Можно отменить последнюю команду. «Принять правки» переносит изменения в общий проект, «Отбросить правки» удаляет набор. При снятии чужой блокировки администратор обязан дать имя архивной копии. Учитывайте место под проект, рабочую и предыдущую копии и архивы в access.sqlite. Общая серверная резервная копия включает все эти данные. Перенос отдельного файла проекта включает только принятые правки.

## Справочник и связи

Публичная поставка не содержит базу CFIHOS Extended. Если у вас есть права на её использование, [подключите свою копию](STANDARD.md#библиотека-и-резервные-копии). Пример модели работает и без этой базы.

В эталоне редактор нажимает «Использовать весь стандарт» для наследования действующей модели или «Выбрать часть» для набора классов, ветвей и отдельных атрибутов. В карточке класса доступна команда «В проект…». Укажите новый или существующий редактируемый проект. В последнем случае проверьте состав и укажите основание перед сохранением. При наследовании область правок ограничена проектными решениями. Независимый перенос даёт проектные идентификаторы, коды с суффиксом -LOCAL и изменяемые назначения. Исходная редакция доступна только для чтения. Обновления автоматически не применяются.

- Перейдите в «Классы» → «Схема», чтобы пройти от позиции к оборудованию, родителю, потомкам или документам. В «Матрице» выберите «Классы по строкам», стадию, дисциплину и ветвь.
- В «Атрибутах» редактор может сверить неразрешённые ссылки со справочниками CFIHOS Extended 2.0.0. Раскройте значения, отметьте проверенные пары для проекта, укажите основание и проверьте изменения перед сохранением. Источник открывается только для чтения. Локальные правки разбираются вручную.
- В «Редакциях» сравните публикацию с текущим сохранённым состоянием или второй публикацией того же проекта. Используйте поиск по коду и фильтры раздела и операции. В отчёт входят записи стандарта. Реквизиты проекта, история и вычисленные последствия не сравниваются.

## Работа в браузере

Откройте адрес, который показала команда `serve`, и введите личный ключ. Для завершения сеанса нажмите «Выйти».

- Читатель видит состояние проекта, текущий стандарт и журнал. В разделе «Полный стандарт» выберите публикацию и получателя, проверьте состав и сохраните XLSX или ZIP с CSV. Для импорта CSV распакуйте в новую папку.
- Редактор выбирает атрибут, меняет название, определение, длину или пример и указывает основание. Для унаследованного атрибута создаётся переопределение проекта. «Проверить изменения» показывает последствия для масок. «Сохранить изменения» записывает правку. После выпуска следующая правка открывает новый черновик.
- При конфликте скопируйте свой вариант, обновите данные, сверьте журнал и повторите нужную часть изменения. Записи сериализованы. Контроль версии относится ко всему проекту.
- «На согласование» блокирует правки. Согласующий нажимает «Обновить», проверяет редакцию, классы и журнал, указывает основание, выбирает «Вернуть» или «Согласовать». После исправления требуется повторная передача. Редактор публикует согласованную редакцию внутри проекта. Публикация не отправляет файлы получателям.

## Резервная копия и восстановление

Перед резервным копированием остановите сервер. Сохраните архив и отдельно его контрольную сумму. Для восстановления выберите новую папку. Восстанавливать данные поверх рабочего проекта нельзя. Перед открытием доступа сравните список проектов, права и историю, затем повторите изменения ключей и назначений, сделанные после создания копии. [Команды резервного копирования и проверки](../SUPPORT.md#test-backup)
