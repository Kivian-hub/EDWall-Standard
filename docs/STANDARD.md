# EDWall-Standard 1.3.0-rc.15 · Release candidate / Кандидат на выпуск

## English

Choose **Atlas** or **EIMS** in the toolbar or **Settings**. Choose **System**, **Light** or **Dark** separately. The editor keeps the current model and edits when you change either choice. In a compact window use **More** for secondary commands. The lower tabs open the model, explorer and properties.

Use **Search and commands** (Ctrl+K) for the actions your project role allows. **Import definitions** opens the preview for Excel and CSV. **Save now** and **Check in** stay in view while editing in a narrow window.

[First steps and FAQ](../SUPPORT.md) · [Verify a download](../SECURITY.md#verify-a-download) · [Team access](#team-access)

**Server RC15 for Windows x64 is unsigned.** Follow your organization’s software policy. The release includes Portable and Server. Desktop instructions apply only to existing local installations.

For Desktop or Server, check SHA256SUMS.txt with Get-FileHash -Algorithm SHA256 and extract the entire ZIP to a new writable directory on Windows x64. VERSION.txt identifies the source commit. The no-rdl builds omit CFIHOS Extended data and class translations.

Desktop and Server require the Microsoft Visual C++ v14 Redistributable for x64. Install the current supported version directly from Microsoft before launching them. On an offline computer, transfer that installer separately from a connected computer. Windows supplies the Universal CRT. [Microsoft Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/)

The original application code is under Apache-2.0. Consult LICENSE, NOTICE and the edition's third-party notices. Portable shows its notices and upstream source information under **Licenses and source code**.

Portable — double-click **EDWall-Standard Portable.html** in Microsoft Edge or Google Chrome. Choose Open or create a project folder, grant write access, then choose New model in an empty folder. Use one browser profile at a time. The same local operator reviews and approves revisions. Close the folder before copying it. Back up the complete folder, including .tectum-portable.sqlite (drafts and history) and any pending recovery file. For rollback open a copy of that backup with the matching HTML. To transfer a committed model to Desktop, copy its ID-named .soma.sqlite file into the closed Desktop projects directory. If a save conflicts, keep both copies and restore the original checkout base before checking in.

Desktop — run Soma.exe. Projects live under .local/projects beside the executable. Close other copies before copying a test project there. Choose **Open full editor…** or **Open read-only view…** on the project card to open the browser workspace. A local Chrome or Edge installation is required. Use Settings for Russian. Restart the native window after changing language.

Server — in PowerShell run the commands below from the extracted directory. Replace DATA with a new local directory. Keep the issued key private. Paste it into the sign-in page at the loopback URL. Stop the server before administration or backup.

    .\EDWall-Standard-Server.exe DATA init
    .\EDWall-Standard-Server.exe DATA issue engineer
    .\EDWall-Standard-Server.exe DATA role engineer Creator
    .\EDWall-Standard-Server.exe DATA serve

### Team access

The plain `serve` command above starts HTTP on the host's loopback address. For team access, stop that instance and run the following **instead of** the plain `serve` command. Keep DATA on the server computer. Each user needs an individual access key and the appropriate project permissions.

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

Before leaving an attribute, choose **Check changes** and **Save changes**. Pending fields are marked with a dot in the attribute list. **Go to unsaved attribute** takes you back to them. **Save now** and **Check in** wait until you confirm all pending edits. Unconfirmed fields only live in the current session. To discard them, choose **Refresh** and confirm.

Use Relationships to explore the selected class. Reference data → Measure units → Convert a value shows an exact preview. This does not change stored values. Only compatible catalogue units can be converted. Use Export → Check inventory for a published revision. For Synapse choose plain CSV or XLSX. The additional Standard 3.0 ZIP includes unit tables for local checks. Do not submit the whole ZIP to Synapse.

Rollback — keep the original binaries and data separate. Before changes run EDWall-Standard-Server.exe DATA backup backup.zip and record the printed SHA-256. Restore with EDWall-Standard-Server.exe NEW restore backup.zip SHA256 into a new directory, then run EDWall-Standard-Server.exe NEW check. For Desktop preserve the closed .local folder with its matching version and reopen that copy.

<a id="russian"></a>

## Русский

Выберите **Atlas** или **EIMS** на верхней панели или в настройках. Системная, светлая и тёмная темы переключаются отдельно. При смене интерфейса и темы сохраняются открытая модель и правки. В узком окне дополнительные команды находятся в разделе **Ещё**, а нижняя панель переключает модель, обзор и свойства.

«Поиск и команды» (Ctrl+K) показывает действия, доступные вашей роли в проекте. «Импорт определений» открывает предпросмотр Excel и CSV. «Сохранить сейчас» и «Принять правки» остаются видимыми при прокрутке в узком окне.

[Частые вопросы](../SUPPORT.md#russian) · [Проверка загрузки](../SECURITY.md#russian) · [Работа в команде](#team-access-ru)

**Server RC15 для Windows x64 распространяется без цифровой подписи.** Соблюдайте правила установки ПО вашей организации. В комплекте есть Portable и Server. Инструкции Desktop относятся к ранее установленным локальным копиям.

Для Desktop или Server сверьте SHA-256 файла с SHA256SUMS.txt командой Get-FileHash -Algorithm SHA256 и распакуйте весь ZIP в новую локальную папку Windows x64 с правом записи. Версия и коммит указаны в VERSION.txt. Варианты no-rdl поставляются без справочника CFIHOS Extended и переводов его классов.

Desktop и Server требуют Microsoft Visual C++ Redistributable v14 для x64. Установите актуальную поддерживаемую версию от Microsoft. Для компьютера без сети перенесите установщик отдельно. Universal CRT входит в Windows. [Microsoft Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/)

Оригинальный код приложения распространяется по Apache-2.0. Условия указаны в LICENSE, NOTICE и уведомлениях для соответствующей редакции. В Portable сведения об исходниках и лицензиях доступны в пункте «Лицензии и исходный код».

Portable — откройте **EDWall-Standard Portable.html** двойным щелчком в Microsoft Edge или Google Chrome. Выберите русский язык, откройте папку проекта и разрешите запись. В пустой папке нажмите «Новая модель». Работайте с папкой в одном профиле браузера. Проверку и утверждение выполняет тот же локальный пользователь. Перед копированием закройте папку. Сохраняйте её целиком, включая .tectum-portable.sqlite с черновиками и историей и файл незавершённой записи, если он есть. Для отката откройте копию резервной папки в соответствующей версии HTML. Для передачи сохранённой модели в Desktop скопируйте файл .soma.sqlite с исходным именем в папку проектов при закрытом Desktop. При конфликте сохраните обе копии и восстановите исходную модель перед сдачей правок.

Desktop — запустите Soma.exe. Проекты находятся в .local/projects рядом с программой. Копируйте тестовый проект при закрытом приложении. Для запуска в Chrome или Edge выберите **«Открыть полный редактор…»** или **«Открыть для чтения…»** на карточке проекта. Выберите русский в Settings и перезапустите окно Desktop.

Server — выполните команды выше в PowerShell из папки программы. Вместо DATA укажите новую локальную папку. Сохраните ключ в тайне и введите его на странице по локальному адресу из консоли. Перед администрированием и резервным копированием остановите сервер.

<a id="team-access-ru"></a>

### Доступ для команды

Команда `serve` без дополнительных параметров запускает HTTP только на компьютере с Server. Для командной работы остановите этот экземпляр и выполните следующую команду вместо обычного запуска. Папку DATA храните на сервере. Выдайте каждому пользователю отдельный ключ доступа и назначьте права на проект.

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

Для каждого атрибута нажмите **«Проверить изменения»** и **«Сохранить изменения»**. Точкой в списке отмечены атрибуты с неподтверждёнными полями. К ним можно вернуться по кнопке **«Перейти к несохранённому атрибуту»**. «Сохранить сейчас» и «Принять правки» доступны после подтверждения всех полей. До подтверждения ввод хранится только в текущем сеансе. Чтобы сбросить все неподтверждённые правки, нажмите «Обновить» и подтвердите действие.

Откройте связи выбранного класса. В справочниках единиц выберите «Пересчитать значение». Предпросмотр показывает точный пересчёт совместимых величин без изменения исходных данных. Для опубликованной редакции проверьте состав экспорта. Выбирайте обычный CSV или XLSX для Synapse. Дополнительный ZIP версии 3.0 с таблицами единиц предназначен для локальной сверки.

Возврат — сохраните прежнюю программу и её данные отдельно. Для Server до изменений выполните EDWall-Standard-Server.exe DATA backup backup.zip и запишите SHA-256. Восстановите в новую папку командой EDWall-Standard-Server.exe NEW restore backup.zip SHA256 и проверьте через EDWall-Standard-Server.exe NEW check. Для Desktop сохраните .local при закрытой программе и откройте эту копию в соответствующей версии.
