# EDWall Standard

[English](#english) · [Русский](#russian)

## English

[First steps and FAQ](../SUPPORT.md) · [Verify a download](../SECURITY.md#verify-a-download) · [Team access](#team-access)

### First start on Windows

Double-click **EDWall-Standard-Server.exe** to open a private practice workspace in your browser. Choose **Sample model**. Keep the launch window open while you work. Save changes and close the browser tab before pressing **Enter** in the launch window. Back up the entire folder in `%LOCALAPPDATA%\EDWall\Standard\Training` after stopping. Reopen the same executable to continue. Team reviewers need their own accounts on a separate server.

### Team deployment for administrators

**Server for Windows x64 is unsigned.** Follow your organization’s software policy. Check the archive against `SHA256SUMS.txt`, then extract the whole ZIP to a new local folder. Keep the executable and its supporting files together. The computer needs [Microsoft Visual C++ Redistributable v14 for x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/). The download excludes CFIHOS Extended data.

Open PowerShell in the folder containing **EDWall-Standard-Server.exe**. Run the following commands one at a time and stop if any command fails. `DATA` is a new local folder for this server. To use another location, replace `DATA` throughout. The second command displays the personal key for the account `engineer` once. Store it privately before continuing.

```powershell
.\EDWall-Standard-Server.exe DATA init
.\EDWall-Standard-Server.exe DATA issue engineer
.\EDWall-Standard-Server.exe DATA role engineer Creator
.\EDWall-Standard-Server.exe DATA serve
```

Open the address printed by the last command in your browser. Enter the key and choose **Sign in**. Select **Sample model** to try the pump example, or **New model** for your own project. Keep PowerShell open while working.

To stop Server, press **Ctrl+C** in PowerShell and wait for the prompt. Stop it before managing access or making a backup. To restart, run only the last command with the same data folder.

### Portable on one computer

If you downloaded Portable instead, open **EDWall-Standard Portable.html** in Edge or Chrome. Choose **Try a sample without a folder** to explore the example. It resets when closed or reloaded. To save work, use **Open or create a project folder**, grant read and write access and choose **New model** or **Sample model** in an empty folder.

Use a single browser profile for an open project. The same person reviews and approves revisions in Portable. Close the folder before copying it. Keep all files, including `.tectum-portable.sqlite` for local drafts and history and any pending recovery file. To roll back, open a copy of the backup with the matching HTML file. If there is a save conflict, keep both versions and check the original project before resuming work.

### Editor

Choose a light, dark or system theme. In a compact window, use **More** for secondary actions and the lower tabs to switch panels. **Search and commands** (Ctrl+K) shows the actions your role allows. **Import definitions** previews Excel and CSV files.

**Totals** counts the entries in the model. Use **Background jobs → Run totals job** to keep a result in the project history. Portable runs the calculation in your browser, so keep the project open until it finishes.

Use **Attachments** for project notes. Enter text or open a UTF-8 `.txt` file, review it and choose **Add attachment**. Select a note to read or download it. Each note can contain up to 40,000 bytes. A project holds up to 200 notes totalling at most 4 MiB. Notes and calculation history stay with the project and are excluded from standard exports.

### Team access

The plain `serve` command above starts HTTP on the host's loopback address. For team access, stop that instance and start the server with `--lan` as shown below. Keep the data folder on the server computer. Each user needs an individual access key and the appropriate project permissions.

```powershell
.\EDWall-Standard-Server.exe DATA serve --lan 192.168.5.16/24 8743 .\server-cert.pem .\server-key.pem
```

Replace the example with the server's private IPv4 address and subnet prefix, a port from 1024 to 65535, and paths to its TLS certificate chain and private key. Use a certificate trusted by clients and valid for the server address they open. Keep the private key on the server.

In this example, colleagues in the same subnet open `https://192.168.5.16:8743/` in a browser and sign in with their own access keys. The console prints a loopback address with `127.0.0.1` for the host computer. Other computers need the server address instead. The LAN mode accepts clients in the selected subnet on the specified interface and local loopback connections. It is intended for private networks.

**Give a colleague read access.** Once you have a project, stop Server before changing permissions. Use `check` to find the project ID. Replace `PROJECT_ID` with that ID and `alex` with a new username. Run `issue` once per new user and give the printed key only to that person.

```powershell
.\EDWall-Standard-Server.exe DATA check
.\EDWall-Standard-Server.exe DATA issue alex
.\EDWall-Standard-Server.exe DATA grant PROJECT_ID alex reader
```

Run `check` again to verify the grant, then restart Server with the same `--lan` command. If you import an existing model, keep its original `<project-id>.soma.sqlite` filename.

### Reference library and backups

A verified CFIHOS Extended 2.0.0 database requires separate access rights. With Server stopped, place the authorized file named `cfihos-2.0.0.sqlite` in `.local/library` beside EDWall-Standard-Server.exe and restart. Back up the library separately. Standard project files and the guided sample work without it.

Before upgrading, stop Server and [back up your data](../SUPPORT.md#test-backup). Keep the previous version of the program and record the SHA-256 for the backup separately. Restore into a fresh folder and verify the project list and permissions before reopening access.

### Save and export

Before leaving an attribute, choose **Check changes** and **Save changes**. Pending fields are marked with a dot in the attribute list. **Go to unsaved attribute** takes you back to them. **Save now** and **Check in** wait until you confirm all pending edits. Unconfirmed fields only live in the current session. To discard them, choose **Refresh** and confirm.

Use Relationships to explore the selected class. Reference data → Measure units → Convert a value shows an exact preview. This does not change stored values. Only compatible catalogue units can be converted. Use Export → Check inventory for a published revision. Choose **Basic format** and **Standard exchange · 1.0.0** for a workbook or a ZIP of 22 CSV tables. Use 2.0.0 only for isolated testing. The separate 3.0.0 archive includes unit tables for local checks.

<a id="russian"></a>

## Русский

[Частые вопросы](../SUPPORT.md#russian) · [Проверка загрузки](../SECURITY.md#russian) · [Работа в команде](#team-access-ru)

### Первый запуск в Windows

Дважды щёлкните **EDWall-Standard-Server.exe**. В браузере откроется личная учебная среда. Выберите пример модели. Оставьте окно запуска открытым. Сохраните изменения и закройте вкладку. В окне запуска нажмите **Enter**. Скопируйте всю папку `%LOCALAPPDATA%\EDWall\Standard\Training` после остановки. Для продолжения снова откройте программу. Для совместной проверки нужны отдельный сервер и личные учётные записи.

### Развёртывание для администратора

**Server для Windows x64 распространяется без цифровой подписи.** Соблюдайте правила установки ПО вашей организации. Сверьте контрольную сумму архива с `SHA256SUMS.txt`. Распакуйте архив целиком в новую локальную папку. Оставьте программу и все её файлы вместе. На компьютере должен быть установлен [Microsoft Visual C++ Redistributable v14 для x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/). Справочник CFIHOS Extended в комплект не входит.

Откройте PowerShell в папке с **EDWall-Standard-Server.exe**. Выполняйте команды по одной. Если команда завершилась с ошибкой, остановитесь. `DATA` — новая папка для данных. Чтобы разместить её в другом месте, замените `DATA` во всех командах на нужный путь. Вторая команда один раз покажет личный ключ пользователя `engineer`. Сохраните его в защищённом месте.

```powershell
.\EDWall-Standard-Server.exe DATA init
.\EDWall-Standard-Server.exe DATA issue engineer
.\EDWall-Standard-Server.exe DATA role engineer Creator
.\EDWall-Standard-Server.exe DATA serve
```

Откройте в браузере адрес, который покажет последняя команда. Введите ключ и нажмите **Sign in**. В **Settings → Interface language** выберите **Русский** и нажмите **Save**. Для знакомства с программой откройте **«Пример модели»**, для своего проекта выберите **«Новая модель»**. Во время работы оставьте окно PowerShell открытым.

Для остановки нажмите **Ctrl+C** в PowerShell и дождитесь появления командной строки. Остановите сервер перед изменением прав или резервным копированием. Для повторного запуска выполните только последнюю команду с прежней папкой данных.

### Portable на одном компьютере

Если вы скачали Portable, откройте **EDWall-Standard Portable.html** в Edge или Chrome. В списке **Language** выберите **Русский**. Нажмите **«Открыть пример без папки»**, чтобы попробовать программу. При закрытии или обновлении страницы пример сбрасывается. Для постоянной работы нажмите **«Открыть или создать папку проекта»**, разрешите чтение и запись. В пустой папке выберите **«Новая модель»** или **«Пример модели»**.

Работайте с открытой папкой в одном профиле браузера. Проверку и утверждение в Portable выполняет один человек. Перед копированием закройте проект. Скопируйте всю папку, включая `.tectum-portable.sqlite` с черновиками и историей и файл незавершённой записи, если он есть. Для отката откройте копию резервной папки в соответствующей версии HTML. При конфликте сохраните обе версии и проверьте исходный проект.

### Редактор

Выберите светлую, тёмную или системную тему. В узком окне дополнительные команды находятся в разделе **«Ещё»**, а нижняя панель переключает модель, обзор и свойства. **«Поиск и команды»** (Ctrl+K) показывает доступные вам действия. **«Импорт определений»** открывает предварительный просмотр файлов Excel и CSV.

Раздел **«Итоги»** показывает количество записей в модели. Чтобы сохранить результат в истории проекта, выберите **«Фоновые задания» → «Рассчитать итоги в фоне»**. В Portable расчёт выполняется в браузере. Дождитесь его завершения, прежде чем закрывать проект.

Чтобы оставить заметку, откройте **«Вложения»**. Введите текст или откройте файл `.txt` в кодировке UTF-8, проверьте содержимое и нажмите **«Добавить вложение»**. Нажмите на имя заметки, чтобы прочитать или скачать её. В проекте можно хранить до 200 заметок размером до 40 000 байт каждая. Общий объём ограничен 4 МиБ. Заметки и история расчётов остаются в проекте и не попадают в выгрузку стандарта.

<a id="team-access-ru"></a>

### Доступ для команды

Команда `serve` без дополнительных параметров запускает HTTP только на компьютере с Server. Для командной работы остановите этот экземпляр и запустите сервер с параметром `--lan`, как в примере ниже. Папку данных храните на сервере. Выдайте каждому пользователю отдельный ключ доступа и назначьте права на проект.

```powershell
.\EDWall-Standard-Server.exe DATA serve --lan 192.168.5.16/24 8743 .\server-cert.pem .\server-key.pem
```

Замените значения в примере на частный IPv4-адрес сервера с длиной префикса подсети, порт от 1024 до 65535 и пути к файлам цепочки сертификатов TLS и закрытого ключа. Сертификат должен быть действителен для адреса, который открывают пользователи, и пользоваться доверием на их компьютерах. Закрытый ключ остаётся на сервере.

В этом примере коллеги из той же подсети открывают в браузере `https://192.168.5.16:8743/` и вводят личные ключи доступа. Консоль показывает адрес с `127.0.0.1` для самого сервера. На других компьютерах нужен сетевой адрес сервера. В режиме LAN доступны подключения из выбранной подсети через указанный интерфейс и с самого сервера. Режим предназначен для частной сети.

**Как открыть коллеге доступ на чтение.** Когда проект создан, остановите Server перед настройкой прав. Команда `check` покажет идентификатор проекта. Подставьте его вместо `PROJECT_ID`, а вместо `alex` укажите имя нового пользователя. Выполните `issue` один раз для каждого нового пользователя. Передайте выведенный ключ только его владельцу.

```powershell
.\EDWall-Standard-Server.exe DATA check
.\EDWall-Standard-Server.exe DATA issue alex
.\EDWall-Standard-Server.exe DATA grant PROJECT_ID alex reader
```

Ещё раз выполните `check`, чтобы проверить назначенные права, и запустите Server той же командой с `--lan`. При импорте существующей модели сохраняйте исходное имя файла `<идентификатор-проекта>.soma.sqlite`.

### Библиотека и резервные копии

Для подключения проверенной базы CFIHOS Extended 2.0.0 требуются отдельные права. При остановленном Server поместите разрешённый файл `cfihos-2.0.0.sqlite` в папку `.local/library` рядом с EDWall-Standard-Server.exe и перезапустите приложение. Сохраняйте резервную копию библиотеки отдельно. Проекты и пример модели доступны без неё.

Перед обновлением остановите сервер и [создайте резервную копию](../SUPPORT.md#test-backup). Сохраните прежнюю версию программы. Контрольную сумму SHA-256 запишите отдельно от архива. Восстанавливайте данные в новую папку. Перед открытием доступа сверьте список проектов и права.

### Сохранение и выгрузка

Для каждого атрибута нажмите **«Проверить изменения»** и **«Сохранить изменения»**. Точкой в списке отмечены атрибуты с неподтверждёнными полями. К ним можно вернуться по кнопке **«Перейти к несохранённому атрибуту»**. «Сохранить сейчас» и «Принять правки» доступны после подтверждения всех полей. До подтверждения ввод хранится только в текущем сеансе. Чтобы сбросить все неподтверждённые правки, нажмите «Обновить» и подтвердите действие.

Откройте связи выбранного класса. В справочниках единиц выберите «Пересчитать значение». Предпросмотр показывает точный пересчёт совместимых величин без изменения исходных данных. Для опубликованной редакции проверьте состав экспорта. Выберите **«Базовый формат»** и **«Обмен данными · 1.0.0»**, чтобы получить книгу Excel или ZIP с 22 таблицами CSV. Версия 2.0.0 предназначена для изолированных испытаний, а отдельный архив 3.0.0 с таблицами единиц — для локальной сверки.

---

See LICENSE, NOTICE and the third-party notices for licensing terms. In Portable, choose **Licenses and source code**.

Условия использования приведены в LICENSE, NOTICE и уведомлениях о сторонних компонентах. В Portable откройте **«Лицензии и исходный код»**.
