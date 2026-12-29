# SomaStart · Existing Windows installations

This guide covers the older preview.21 launcher. New users can [download EDWall Standard Portable](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip), extract the ZIP and open EDWall-Standard Portable.html. The current Server instructions are in the Server archive.

## Working with preview.21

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

1. In Profiles choose the exchange schema and check the draft. Set ECMAScript, a limit up to 2048 characters and the class and attribute mappings.
2. Publish the revision. In Full standard select the publication and schema. Check the inventory. **Standard exchange · 1.0.0** blocks extended records. **Isolated testing · 2.0.0** supports extended records and lists templates that cannot run in the receiver. Review these limitations before transfer.
3. Download Excel or extract the CSV ZIP to an empty folder. Select the workbook or the whole folder in the matching receiver. Version 1.0.0 has 22 tables. Version 2.0.0 has 27 and requires a compatible test installation.
4. Check the active revision, class, discipline and stage again after restart. In the synthetic R1 example, 1140-UP-001 matches the pump rule and 1140-EM-001 belongs to a different class.
5. To convert a file, open the package and choose CSV or Excel. Filters do not change the exported standard. Save copy creates a new editable draft from effective requirements without the original approvals or live library links.

The lab only validates supported expressions. It does not reserve sequence numbers. Keep lab files and projects separate from the installed portal.

## Preview.10 · Composing standards

Open Revisions → Composition. Choose published revisions from the catalogue. Lower rows win for the same record ID. Preview compares the previous base, the new base and the current project. Choose a result for each conflict. Check out the project before applying, then check in to make the result visible. Creators may save a separate copy. The abstract flag marks fragments for reuse. The current exchange schema cannot export these extra definitions.

Use Compare packages for one Excel workbook or 22 CSV files against another package, a publication or the current compatible model. Files stay outside the catalogue. Save differences in the composition panel produces a CSV decision report for review.

## Interface language

Soma starts in English. In the launcher choose **Settings → Русский** or **English**. This choice is saved next to the private browser profile. In the editor use **Settings → Interface language → Save**. Save pending edits first. The browser remembers its own choice on 127.0.0.1 across port changes. The language of the project, including the bundled synthetic station, stays unchanged.

Дважды щёлкните SomaStart.exe. Сервер работает на 127.0.0.1 со случайным портом. В Chrome или Edge первым открывается проект **CFIHOS Extended 2.0.0 · Эталон**. Условная станция с вымышленными требованиями и ранее созданные проекты остаются в верхнем списке. Python и отдельная загрузка справочника не нужны. Эта локальная сборка для данного ПК содержит проверенную базу CFIHOS, использует .local\tmp и не предназначена для распространения.

## Правка и импорт в preview.9

Выберите проект и нажмите «Взять в работу». После сохранения команды её результат попадает в ваш набор. Отмена последней правки относится к одной сохранённой команде. Для завершения примите набор или отбросьте его. Не закрывайте программу во время принятия. В каталоге можно закрепить панель и разместить ярлыки.

«Открыть файл» → «Очередь» принимает листы .xlsx и таблицы .csv с именами разделов ISM. Выберите порядок и назначение, нажмите «Проверить очередь». Для обновления текущего проекта нужен свой набор правок. Сверьте сообщения и ячейки до применения. Обычная пустая ячейка оставляет старое значение, `{null}` очищает свойство. Для примера создайте CSV «ISM Attributes.csv» с заголовком `Id,Name` и строкой `001,Расход`. Данные условные.

В этой версии раздел «Определения» хранит импортированные таблицы. Связь с действующими требованиями Soma ещё разрабатывается. Полная выгрузка таких моделей по прежней схеме 1.0.0 заблокирована, поэтому для испытаний выбирайте новый стандарт или копию.

## Каталог, поиск и проверка

Синяя полоса слева открывает каталог, обзор, поиск, проверку и избранное. Вкладка с названием класса показывает его роль. Нажмите «Где используется» у атрибута, чтобы найти классы, стадии, блоки и профили. Выберите ссылку для перехода. Условия поиска включают регистр, инверсию и регулярные выражения. «Обзор» возвращает дерево.

«Проверить модель» собирает замечания разных уровней. При исправлении проверьте модель снова. Черновой текст в инспекторе сохраняется при переключении вкладок до перезагрузки данных. Перед обновлением или сменой проекта сохраните правки. Для избранного нажмите звезду в строке вкладок. Списки раздельны для каждого пользователя и модели.

«Открыть файл» показывает локальную книгу XLSX или все CSV из одной распакованной выгрузки Soma 1.0.0. Выберите таблицу, найдите код и перейдите по ссылке в строке. Закрытие просмотра оставляет каталог прежним. Для создания нового черновика раскройте «Создать проект из действующих требований». Это самостоятельная копия значений и назначений одного профиля. Историю, исходные уровни и права переносите средствами резервного копирования. Для обмена доступны CSV и XLSX.

## Как применять CFIHOS

Эталон доступен для чтения. Редактор выбирает способ работы в верхней полосе или в карточке.

1. **Весь стандарт.** Нажмите «Использовать весь стандарт». Выберите новый проект и введите имя или выберите имеющийся редактируемый проект. Подтвердите создание или проверьте состав изменений и сохраните с основанием. Добавится вся действующая модель Soma на основе Extended 2.0.0. Исходные условия внешних стандартов смотрите в «Исходных карточках». Обязательность и проектные стадии назначаются отдельно.
2. **Часть стандарта.** Нажмите «Выбрать часть» или «В проект…» у нужного класса. Выберите проект, затем способ добавления. Поиск принимает код или название. Для отдельного свойства переключите список «Все классы» на «Атрибуты». Можно отметить ветвь вместе с потомками. Смена поиска сохраняет отметки. Итоговый счётчик учитывает родителей и связанные свойства. Для связи позиции и оборудования выберите обе роли. В уже открытой модели доступна кнопка «Из CFIHOS».
3. **Наследовать.** Сохраняется версия основы. Исходные коды и иерархия защищены, изменения атрибутов вносятся на уровне заказчика или проекта. В «Все параметры» можно снять переопределение. Проект не переходит на новую версию автоматически. В проект с другой основой можно перенести независимые копии.
4. **Перенести независимую копию.** Создаются собственные идентификаторы, коды с суффиксом -LOCAL и отдельная редактируемая стадия для скопированных назначений. Сохраняются сведения об источнике. Скопированные классы, связи и атрибуты можно править как проектные с учётом проверок зависимостей. Для смены кода числового свойства с размерностью CFIHOS при необходимости укажите проектную величину и единицу. Повторный выбор не перезаписывает правки. Конфликт кодов блокирует операцию целиком.

Пример для проверки — у класса CFIHOS-30000521 отметьте позицию и оборудование. С родителями в состав войдут 8 классов и 317 свойств. Можно сначала перенести независимые копии в новый проект, затем добавить туда же исходный класс наследованием. В «Происхождении» сравните коды и источник.

## Создание модели

В верхней полосе нажмите «Новая модель», задайте название и выберите основу.

- «С нуля» создаёт пустую модель с профилем «Базовый формат». Добавляйте классы, атрибуты, стадии, дисциплины и источники. Проектное требование связывает класс, свойство и стадию.
- «Часть CFIHOS» позволяет перенести или наследовать выбранные элементы, как описано выше.
- «Вся действующая CFIHOS» включает действующие деревья тегов, оборудования и документов, атрибуты, их назначения и связи позиций с оборудованием. Справочники без точной ссылки отфильтруйте через «Атрибуты» → «Уточнить справочники». До задания проверенных списков публикация недоступна.
- «Опубликованная редакция» создаёт независимую модель из снимка текущего проекта. Откройте проект, где вы редактор и есть публикация, чтобы увидеть этот вариант. Последующие изменения исходной редакции автоматически не подмешиваются.

В «Классах» выберите объект слева и нужное свойство в таблице. В «Все параметры» доступны тип, переводы, коды списка, единица, диапазон и уровень изменения. Снимите переопределение для возврата к основе. Идентификатор, роль и исходные связи CFIHOS защищены. Для локального расширения выберите «Дочерний».

В «Справочниках» заведите проектную стадию, дисциплину и источник. На вкладке «Матрица» выберите стадию и нажмите ячейку. «Для группы классов» меняет один атрибут для нескольких классов. По умолчанию локальные исключения сохраняются. В новых моделях с нуля и от CFIHOS действуют унаследованные требования и документы. Для существующих моделей и копий опубликованных редакций сохраняется их прежний режим наследования. Условные требования из внешних стандартов видны в карточках библиотеки. Решение о применимости и обязательности на конкретной стадии задаёт пользователь.

В «Тегировании» создайте блоки, соберите маску, проверьте на выбранном классе и назначьте её. Для блока из атрибута сначала настройте применимость и коды в разделе «Назначения». Изменения стандартов проверяются до записи. Согласование, история и выгрузка открываются в верхней панели.

## Проверка стандарта

Если у класса нет атрибутов, на вкладке «Свойства» видны связанные функциональные позиции или оборудование. У каждого класса указаны роль, код и число разных атрибутов с учётом наследования. «Открыть свойства» переводит к их списку. Если на другой стороне тоже ноль атрибутов, доступна кнопка «Открыть класс». «Назад» возвращает исходный класс и запрос в дереве. В проекте учитываются только его собственные связи и включённые классы.

- «Классы» → «Схема» показывает родителя, дочерние классы, оборудование или позиции и документы. Нажмите на связанный класс, затем «Назад». У кода PUMP в условной станции две роли. В центре схемы указано, какая из них выбрана.
- «Матрица» → «Классы по строкам» группирует столбцы по дисциплине выбранной стадии. Найдите атрибут, ограничьте таблицу ветвью. Под унаследованным значением указан класс-источник. Сохранение в дочерней ячейке создаёт исключение. Для исходной стадии CFIHOS доступен просмотр.
- «Атрибуты» → «Сверить с CFIHOS» показывает пары для всей модели независимо от текущего фильтра. Раскройте список по коду, сверьте значения и отметьте нужные пары. Укажите основание, проверьте и сохраните. При однозначном совпадении без учёта регистра решение всё равно принимает инженер. База CFIHOS остаётся неизменной. Для атрибутов с собственными правками используйте «Все параметры». Снятие переопределения может снова заблокировать публикацию.
- «Редакции» → «Сравнить» показывает изменения полей от публикации до текущего сохранённого состояния или другой публикации этой модели. В примере ниже после сохранения выберите R1 и текущую R2 и найдите UNIT. Поиск работает по коду, названию, полю и значениям. Сравнение не разворачивает последствия по дереву и не обновляет основу.

## Пример и завершение работы

- Автоматически открывается роль редактора. Переключитесь с эталона на «Условную станцию». В исходном примере доступна опубликованная R1. Выберите UNIT, измените длину с 4 до 5 и пример с 1140 до 01140. Укажите основание, проверьте последствия и сохраните черновик R2.
- Отправьте черновик на согласование. В окне Soma Server нажмите «Открыть · Согласующий». До передачи черновика список согласующего пуст. После решения обновите окно редактора.
- Повторно открыть страницу после выхода или обновления можно кнопкой нужной роли в окне сервера. Ссылка для автовхода одноразовая. Роли учебной установки доступны всем, кто может запустить EXE на этом компьютере.
- Папка выгрузок открывается из окна сервера. При закрытии веб-интерфейса сервер продолжает работать. Чтобы остановить его, закройте окно Soma Server или нажмите «Остановить сервер». Оставшиеся страницы можно закрыть.
- При следующем запуске учебные правки сохраняются. Проект находится в .local\SomaStart\demo, профиль браузера в browser, выгрузки в exports рядом с demo. Не добавляйте в demo рабочие проекты.

Для запуска другой подготовленной тестовой установки сначала остановите её сервер. Перетащите на SomaStart.exe папку установки внутри . с access.sqlite и projects. В этом режиме используйте ранее выданный личный ключ. Создание пользователей, импорт и восстановление доступны в отдельной консольной поставке SomaServer.exe. Для возврата к ней достаточно остановить SomaStart. Не передавайте EXE файлы неизвестного происхождения.
